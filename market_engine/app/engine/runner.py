import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy.exc import IntegrityError

from market_engine.app.config import load_settings
from market_engine.app.database import SessionLocal, engine, models
from market_engine.app.events.generator import create_event
from market_engine.app.simulation.pricing import seeded_random, simulate_prices


logger = logging.getLogger(__name__)


def utc_now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def cycle_identity(now, cycle_seconds):
    if now.tzinfo is not None:
        now = now.astimezone(timezone.utc).replace(tzinfo=None)
    slot = int(now.replace(tzinfo=timezone.utc).timestamp() // cycle_seconds)
    timestamp = datetime.fromtimestamp(slot * cycle_seconds, timezone.utc).replace(tzinfo=None)
    return str(slot), timestamp


class MarketEngine:
    def __init__(self, session_factory=SessionLocal, settings=None):
        self.session_factory = session_factory
        self.settings = settings or load_settings()

    def run_cycle(self, now=None, *, lease):
        now = now or utc_now()
        cycle_id, cycle_time = cycle_identity(
            now,
            self.settings.simulation.cycle_seconds,
        )
        session = self.session_factory()
        try:
            lease.claim_for_cycle(session)

            if session.get(models.MarketCycle, cycle_id):
                session.commit()
                return {"executed": False, "cycle_id": cycle_id}

            latest_cycle = (
                session.query(models.MarketCycle.timestamp)
                .order_by(models.MarketCycle.timestamp.desc())
                .first()
            )
            if latest_cycle and latest_cycle[0] >= cycle_time:
                session.commit()
                return {"executed": False, "cycle_id": cycle_id, "out_of_order": True}

            state = session.get(models.MarketState, 1)
            if state is None:
                state = models.MarketState(
                    id=1,
                    regime="neutral",
                    market_momentum=0.0,
                    updated_at=cycle_time,
                )
                session.add(state)
                session.flush()

            instruments = (
                session.query(models.MarketInstrument)
                .filter(models.MarketInstrument.trading_eligible.is_(True))
                .order_by(models.MarketInstrument.symbol)
                .with_for_update()
                .all()
            )
            if not instruments:
                raise RuntimeError("No eligible instruments are available to simulate.")

            session.query(models.MarketEvent).filter(
                models.MarketEvent.status == "active",
                models.MarketEvent.expires_at <= cycle_time,
            ).update({"status": "expired"}, synchronize_session=False)
            active_events = (
                session.query(models.MarketEvent)
                .filter(
                    models.MarketEvent.status == "active",
                    models.MarketEvent.starts_at <= cycle_time,
                    models.MarketEvent.expires_at > cycle_time,
                )
                .order_by(models.MarketEvent.starts_at)
                .all()
            )

            rng = seeded_random(cycle_id)
            event_draft = create_event(
                instruments,
                cycle_time,
                rng,
                self.settings.simulation,
                len(active_events),
            )
            if event_draft:
                event = models.MarketEvent(**event_draft.__dict__)
                session.add(event)
                session.flush()
                active_events.append(event)

            applied_event_ids = {
                row.event_id
                for row in session.query(models.MarketEventApplication.event_id)
                .filter(
                    models.MarketEventApplication.event_id.in_(
                        [event.event_id for event in active_events]
                    )
                )
                .distinct()
                .all()
            } if active_events else set()

            regime, market_return, updates = simulate_prices(
                instruments,
                state.regime,
                active_events,
                applied_event_ids,
                rng,
                self.settings.simulation,
            )
            session.add(models.MarketCycle(
                cycle_id=cycle_id,
                timestamp=cycle_time,
                regime=regime,
                market_return=market_return,
                created_at=cycle_time,
            ))
            session.flush()

            for instrument in instruments:
                update = updates[instrument.symbol]
                previous_price = float(instrument.current_price)
                instrument.previous_close = previous_price
                instrument.current_price = update.price
                instrument.change = update.change
                instrument.percent_change = update.percent_change
                instrument.volume = update.volume
                instrument.market_momentum = update.momentum
                instrument.simulated_market_cap = update.simulated_market_cap
                instrument.last_price_updated_at = cycle_time
                instrument.price_source = "SIMULATED"
                self._update_minute_candle(
                    session,
                    instrument.symbol,
                    cycle_time,
                    previous_price,
                    update,
                )

            self._aggregate_closed_minutes(session, state, cycle_time)
            for event in active_events:
                session.add(models.MarketEventApplication(
                    event_id=event.event_id,
                    cycle_id=cycle_id,
                    applied_at=cycle_time,
                ))
            state.regime = regime
            state.cycle_interval_seconds = self.settings.simulation.cycle_seconds
            state.market_momentum = (
                0.8 * float(state.market_momentum or 0.0) + 0.2 * market_return
            )
            state.updated_at = cycle_time
            # The lease row lock is held for this transaction; refresh its expiry before releasing it.
            lease.renew_for_cycle(session)
            session.commit()
            return {
                "executed": True,
                "cycle_id": cycle_id,
                "instrument_count": len(instruments),
                "regime": regime,
                "market_return": market_return,
                "event_ids": [event.event_id for event in active_events],
            }
        except IntegrityError:
            session.rollback()
            if session.get(models.MarketCycle, cycle_id):
                return {"executed": False, "cycle_id": cycle_id}
            raise
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    @staticmethod
    def _update_minute_candle(session, symbol, timestamp, old_price, update):
        minute = timestamp.replace(second=0, microsecond=0)
        candle = session.query(models.MarketCandle).filter_by(
            symbol=symbol,
            timeframe="1M",
            timestamp=minute,
        ).first()
        if candle is None:
            session.add(models.MarketCandle(
                symbol=symbol,
                timeframe="1M",
                timestamp=minute,
                open=old_price,
                high=max(old_price, update.price),
                low=min(old_price, update.price),
                close=update.price,
                volume=update.volume,
            ))
            return
        candle.high = max(candle.high, update.price)
        candle.low = min(candle.low, update.price)
        candle.close = update.price
        candle.volume += update.volume

    @staticmethod
    def _aggregate_closed_minutes(session, state, current_minute):
        query = session.query(models.MarketCandle).filter(
            models.MarketCandle.timeframe == "1M",
            models.MarketCandle.timestamp < current_minute,
        )
        if state.last_candle_aggregation_at:
            query = query.filter(
                models.MarketCandle.timestamp > state.last_candle_aggregation_at
            )
        closed_minutes = query.order_by(
            models.MarketCandle.timestamp,
            models.MarketCandle.symbol,
        ).all()
        if not closed_minutes:
            return

        intervals = {"5M": 5, "1H": 60, "4H": 240, "1D_SIM": 1440}
        for minute in closed_minutes:
            for timeframe, interval_minutes in intervals.items():
                MarketEngine._update_aggregate_candle(
                    session,
                    minute,
                    timeframe,
                    interval_minutes,
                )
            if (
                state.last_candle_aggregation_at is None
                or minute.timestamp > state.last_candle_aggregation_at
            ):
                state.last_candle_aggregation_at = minute.timestamp

    @staticmethod
    def _update_aggregate_candle(session, source, timeframe, interval_minutes):
        epoch = int(source.timestamp.replace(tzinfo=timezone.utc).timestamp())
        bucket_epoch = epoch // (interval_minutes * 60) * interval_minutes * 60
        bucket = datetime.fromtimestamp(bucket_epoch, timezone.utc).replace(tzinfo=None)
        candle = session.query(models.MarketCandle).filter_by(
            symbol=source.symbol,
            timeframe=timeframe,
            timestamp=bucket,
        ).first()
        if candle is None:
            session.add(models.MarketCandle(
                symbol=source.symbol,
                timeframe=timeframe,
                timestamp=bucket,
                open=source.open,
                high=source.high,
                low=source.low,
                close=source.close,
                volume=source.volume,
            ))
            return
        candle.high = max(candle.high, source.high)
        candle.low = min(candle.low, source.low)
        candle.close = source.close
        candle.volume += source.volume

    def due_for_reference_sync(self, state, now):
        if not self.settings.reference_sync_enabled:
            return False
        if not state or not state.reference_sync_last_at:
            return True
        return now - state.reference_sync_last_at >= timedelta(
            days=self.settings.reference_sync_interval_days
        )
