import logging
import signal
import threading
import time
from datetime import timedelta

from market_engine.app.config import load_settings
from market_engine.app.database import SessionLocal, engine, models
from market_engine.app.engine.runner import MarketEngine, utc_now
from market_engine.app.persistence.lease import LeaseLostError, acquire_lease


logger = logging.getLogger(__name__)


def _maintain_lease_heartbeat(lease, stop_event, interval):
    while not stop_event.wait(interval):
        try:
            if not lease.heartbeat():
                logger.error("Market engine lease heartbeat rejected; stopping worker.")
                stop_event.set()
                return
        except Exception:
            logger.exception(
                "Market engine lease heartbeat failed; cycle validation remains fail-closed."
            )


def _sync_if_due(market_engine, now):
    if not market_engine.settings.reference_sync_enabled:
        return
    session = SessionLocal()
    try:
        state = session.get(models.MarketState, 1)
        last_attempt = state.reference_sync_last_attempt_at if state else None
        retry_days = market_engine.settings.reference_sync_retry_days
        if last_attempt and now - last_attempt < timedelta(days=retry_days):
            return
        if not market_engine.due_for_reference_sync(state, now):
            return
        if state is None:
            state = models.MarketState(id=1, regime="neutral", updated_at=now)
            session.add(state)
            session.flush()
        state.reference_sync_last_attempt_at = now
        session.commit()
    finally:
        session.close()

    try:
        from market_engine.app.data_sync.nse import sync_nse_reference_data

        sync_nse_reference_data(SessionLocal, now=now)
    except Exception:
        logger.exception("Weekly NSE reference-data sync failed; simulation will continue.")


def run_forever():
    settings = load_settings()
    market_engine = MarketEngine(settings=settings)
    stop_event = threading.Event()

    def request_stop(_signal, _frame):
        stop_event.set()

    signal.signal(signal.SIGINT, request_stop)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, request_stop)

    lease = acquire_lease(
        engine,
        SessionLocal,
        lease_seconds=settings.simulation.lease_seconds,
    )
    if lease is None:
        logger.error("Market engine startup blocked: another instance owns the database lease.")
        raise RuntimeError("Another market engine instance currently owns the database lease.")

    heartbeat_stop = threading.Event()
    heartbeat_interval = max(0.1, settings.simulation.lease_seconds / 3)
    heartbeat_thread = threading.Thread(
        target=_maintain_lease_heartbeat,
        args=(lease, heartbeat_stop, heartbeat_interval),
        name="market-engine-lease-heartbeat",
        daemon=True,
    )
    heartbeat_thread.start()
    logger.info(
        "Market engine started; updates every %s seconds.",
        settings.simulation.cycle_seconds,
    )
    next_cycle = time.monotonic()
    try:
        while not stop_event.is_set():
            now = utc_now()
            try:
                _sync_if_due(market_engine, now)
            except Exception:
                logger.exception("Reference-data scheduling failed; simulation will continue.")
            if stop_event.is_set():
                break
            try:
                result = market_engine.run_cycle(now, lease=lease)
                if result["executed"]:
                    logger.info(
                        "Committed cycle %s for %s instruments (regime=%s).",
                        result["cycle_id"],
                        result["instrument_count"],
                        result["regime"],
                    )
            except LeaseLostError:
                logger.exception("Market engine lost its database lease; stopping.")
                raise
            except Exception:
                logger.exception("Market cycle failed; the prior committed prices are unchanged.")
            next_cycle += settings.simulation.cycle_seconds
            stop_event.wait(max(0.0, next_cycle - time.monotonic()))
    finally:
        heartbeat_stop.set()
        heartbeat_thread.join(timeout=heartbeat_interval + 1)
        lease.release()
        logger.info("Market engine stopped.")
