import os
import time
from datetime import datetime, timedelta, timezone

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from market_engine.app.config import EngineSettings, SimulationSettings
from market_engine.app.database import Base, models
from market_engine.app.engine.runner import MarketEngine
from market_engine.app.persistence.lease import LeaseLostError, acquire_lease


def _database():
    db_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(db_engine)
    factory = sessionmaker(bind=db_engine, expire_on_commit=False)
    session = factory()
    session.add(models.MarketInstrument(
        symbol="TEST",
        name="Test Company",
        sector="Energy",
        base_price=100.0,
        current_price=100.0,
        trading_eligible=True,
        shares_outstanding=1000,
    ))
    session.commit()
    session.close()
    return db_engine, factory


def _settings(**overrides):
    values = {"normal_event_probability": 0, "extreme_event_probability": 0}
    values.update(overrides)
    simulation = SimulationSettings(**values)
    return EngineSettings(simulation=simulation)


def _run_cycle(market_engine, db_engine, factory, now):
    lease = acquire_lease(db_engine, factory, lease_seconds=30)
    if lease is None:
        raise AssertionError("test market engine should acquire its database lease")
    try:
        return market_engine.run_cycle(now, lease=lease)
    finally:
        lease.release()


def test_cycles_are_idempotent_and_minute_candles_are_aggregated():
    db_engine, factory = _database()
    market_engine = MarketEngine(factory, _settings())
    start = datetime(2030, 1, 1, 12, 0, 0)
    session = factory()
    session.add(models.MarketCandle(
        symbol="TEST",
        timeframe="1D",
        timestamp=datetime(2029, 12, 31),
        open=90,
        high=105,
        low=85,
        close=100,
        volume=500,
    ))
    session.commit()
    session.close()

    first = _run_cycle(market_engine, db_engine, factory, start)
    session = factory()
    try:
        first_price = session.get(models.MarketInstrument, "TEST").current_price
    finally:
        session.close()
    repeated = _run_cycle(market_engine, db_engine, factory, start)
    second = _run_cycle(market_engine, db_engine, factory, start + timedelta(seconds=5))
    _run_cycle(market_engine, db_engine, factory, start + timedelta(minutes=1))
    late = _run_cycle(market_engine, db_engine, factory, start + timedelta(seconds=10))

    session = factory()
    try:
        assert first["executed"] is True
        assert repeated["executed"] is False
        assert second["executed"] is True
        assert late["executed"] is False
        assert late["out_of_order"] is True
        assert session.query(models.MarketCycle).count() == 3
        assert session.query(models.MarketCandle).filter_by(
            symbol="TEST", timeframe="1M"
        ).count() == 2
        assert session.query(models.MarketCandle).filter_by(
            symbol="TEST", timeframe="5M"
        ).count() == 1
        current = session.get(models.MarketInstrument, "TEST")
        assert current.current_price > 0
        assert current.current_price != first_price
        assert current.simulated_market_cap == round(current.current_price * 1000, 2)
        historical = session.query(models.MarketCandle).filter_by(
            symbol="TEST", timeframe="1D"
        ).one()
        assert historical.close == 100
    finally:
        session.close()
        db_engine.dispose()


def test_failed_cycle_rolls_back_prices_candles_and_cycle_record(monkeypatch):
    db_engine, factory = _database()
    market_engine = MarketEngine(factory, _settings())

    def fail_candle_write(*_args, **_kwargs):
        raise RuntimeError("forced candle persistence failure")

    monkeypatch.setattr(MarketEngine, "_update_minute_candle", fail_candle_write)
    try:
        try:
            _run_cycle(market_engine, db_engine, factory, datetime(2030, 1, 1, 12, 0, 0))
        except RuntimeError as error:
            assert str(error) == "forced candle persistence failure"
        else:
            raise AssertionError("the simulated failure should propagate")

        session = factory()
        try:
            assert session.get(models.MarketInstrument, "TEST").current_price == 100
            assert session.query(models.MarketCycle).count() == 0
            assert session.query(models.MarketCandle).count() == 0
        finally:
            session.close()
    finally:
        db_engine.dispose()


def test_database_lease_allows_only_one_engine_owner():
    db_engine, factory = _database()
    first = acquire_lease(db_engine, factory, lease_seconds=30)
    competing = acquire_lease(db_engine, factory, lease_seconds=30)
    try:
        assert first is not None
        assert competing is None
    finally:
        if first:
            first.release()

    after_release = acquire_lease(db_engine, factory, lease_seconds=30)
    try:
        assert after_release is not None
    finally:
        if after_release:
            after_release.release()
        db_engine.dispose()


def test_lease_normalizes_timezone_aware_validation_time():
    db_engine, factory = _database()
    lease = acquire_lease(db_engine, factory, lease_seconds=30)
    session = factory()
    try:
        lease.claim_for_cycle(session, now=datetime.now(timezone.utc))
        session.commit()
        row = session.get(models.MarketEngineLease, "primary-market-engine")
        assert row.expires_at.tzinfo is None
        assert row.owner_id == lease.owner_id
    finally:
        session.close()
        lease.release()
        db_engine.dispose()


def test_one_engine_commits_ten_consecutive_cycles_with_one_lease():
    db_engine, factory = _database()
    lease = acquire_lease(db_engine, factory, lease_seconds=30)
    market_engine = MarketEngine(factory, _settings())
    owner_id = lease.owner_id
    start = datetime(2030, 1, 1, 12, 0, 0)
    try:
        for index in range(10):
            result = market_engine.run_cycle(
                start + timedelta(seconds=index * 5),
                lease=lease,
            )
            assert result["executed"] is True
            session = factory()
            try:
                row = session.get(models.MarketEngineLease, "primary-market-engine")
                assert row.owner_id == owner_id
                assert row.expires_at > datetime.utcnow()
            finally:
                session.close()

        session = factory()
        try:
            assert session.query(models.MarketCycle).count() == 10
        finally:
            session.close()
    finally:
        lease.release()
        db_engine.dispose()


def test_expired_lease_is_reclaimed_without_reviving_old_owner():
    db_engine, factory = _database()
    old_lease = acquire_lease(db_engine, factory, lease_seconds=30)
    session = factory()
    try:
        row = session.get(models.MarketEngineLease, "primary-market-engine")
        row.expires_at = datetime.utcnow() - timedelta(seconds=1)
        heartbeat = session.get(
            models.MarketEngineLeaseHeartbeat,
            "primary-market-engine",
        )
        heartbeat.expires_at = datetime.utcnow() - timedelta(seconds=1)
        session.commit()
    finally:
        session.close()

    new_lease = acquire_lease(db_engine, factory, lease_seconds=30)
    try:
        assert new_lease is not None
        assert new_lease.owner_id != old_lease.owner_id
        old_lease.release()
        session = factory()
        try:
            row = session.get(models.MarketEngineLease, "primary-market-engine")
            assert row.owner_id == new_lease.owner_id
            assert row.expires_at > datetime.utcnow()
        finally:
            session.close()
    finally:
        old_lease.release()
        if new_lease:
            new_lease.release()
        db_engine.dispose()


def test_fresh_heartbeat_prevents_reclaim_when_transactional_lease_expired():
    db_engine, factory = _database()
    lease = acquire_lease(db_engine, factory, lease_seconds=30)
    session = factory()
    try:
        row = session.get(models.MarketEngineLease, "primary-market-engine")
        row.expires_at = datetime.utcnow() - timedelta(seconds=1)
        session.commit()
    finally:
        session.close()

    contender = acquire_lease(db_engine, factory, lease_seconds=30)
    try:
        assert contender is None
        assert lease.heartbeat() is True
        session = factory()
        try:
            row = session.get(models.MarketEngineLease, "primary-market-engine")
            heartbeat = session.get(
                models.MarketEngineLeaseHeartbeat,
                "primary-market-engine",
            )
            assert row.owner_id == lease.owner_id
            assert heartbeat.owner_id == lease.owner_id
            assert heartbeat.expires_at > datetime.utcnow()
        finally:
            session.close()
    finally:
        lease.release()
        db_engine.dispose()


def test_reclaimed_lease_owner_cannot_write_a_market_cycle():
    db_engine, factory = _database()
    old_lease = acquire_lease(db_engine, factory, lease_seconds=30)
    session = factory()
    try:
        row = session.get(models.MarketEngineLease, "primary-market-engine")
        row.expires_at = datetime.utcnow() - timedelta(seconds=1)
        heartbeat = session.get(
            models.MarketEngineLeaseHeartbeat,
            "primary-market-engine",
        )
        heartbeat.expires_at = datetime.utcnow() - timedelta(seconds=1)
        session.commit()
    finally:
        session.close()
    new_lease = acquire_lease(db_engine, factory, lease_seconds=30)
    market_engine = MarketEngine(factory, _settings())
    try:
        assert new_lease is not None
        try:
            market_engine.run_cycle(
                datetime(2030, 1, 1, 12, 0, 0),
                lease=old_lease,
            )
        except LeaseLostError:
            pass
        else:
            raise AssertionError("the reclaimed lease owner must not write a cycle")

        session = factory()
        try:
            assert session.get(models.MarketInstrument, "TEST").current_price == 100
            assert session.query(models.MarketCycle).count() == 0
            assert session.get(
                models.MarketEngineLease,
                "primary-market-engine",
            ).owner_id == new_lease.owner_id
        finally:
            session.close()
    finally:
        old_lease.release()
        if new_lease:
            new_lease.release()
        db_engine.dispose()


def test_cycle_renews_lease_after_slow_price_writes(monkeypatch):
    db_engine, factory = _database()
    lease = acquire_lease(db_engine, factory, lease_seconds=30)
    market_engine = MarketEngine(factory, _settings())
    aggregate_minutes = MarketEngine._aggregate_closed_minutes
    renew_for_cycle = lease.renew_for_cycle

    def slow_aggregate(_engine, session, state, current_minute):
        time.sleep(1.1)
        aggregate_minutes(session, state, current_minute)

    def renew_after_flush(session, now=None):
        renew_for_cycle(session, now)
        assert not session.new
        assert not session.dirty
        assert not session.deleted

    monkeypatch.setattr(MarketEngine, "_aggregate_closed_minutes", slow_aggregate)
    monkeypatch.setattr(lease, "renew_for_cycle", renew_after_flush)
    try:
        result = market_engine.run_cycle(
            datetime(2030, 1, 1, 12, 0, 0),
            lease=lease,
        )
        assert result["executed"] is True
        assert lease.renew() is True
    finally:
        lease.release()
        db_engine.dispose()


def test_cycle_aborts_when_database_lease_has_been_lost():
    db_engine, factory = _database()
    lease = acquire_lease(db_engine, factory, lease_seconds=30)
    market_engine = MarketEngine(factory, _settings())
    try:
        assert lease is not None
        lease.release()
        try:
            market_engine.run_cycle(
                datetime(2030, 1, 1, 12, 0, 0),
                lease=lease,
            )
        except LeaseLostError:
            pass
        else:
            raise AssertionError("a cycle without current lease ownership must abort")

        session = factory()
        try:
            assert session.get(models.MarketInstrument, "TEST").current_price == 100
            assert session.query(models.MarketCycle).count() == 0
        finally:
            session.close()
    finally:
        db_engine.dispose()


def test_engine_shutdown_and_restart_reuses_released_lease():
    db_engine, factory = _database()
    market_engine = MarketEngine(factory, _settings())
    first_lease = acquire_lease(db_engine, factory, lease_seconds=30)
    start = datetime(2030, 1, 1, 12, 0, 0)
    try:
        assert market_engine.run_cycle(start, lease=first_lease)["executed"] is True
        first_owner = first_lease.owner_id
        first_lease.release()

        second_lease = acquire_lease(db_engine, factory, lease_seconds=30)
        assert second_lease is not None
        assert second_lease.owner_id != first_owner
        try:
            assert market_engine.run_cycle(
                start + timedelta(seconds=5),
                lease=second_lease,
            )["executed"] is True
        finally:
            second_lease.release()

        session = factory()
        try:
            assert session.query(models.MarketCycle).count() == 2
        finally:
            session.close()
    finally:
        first_lease.release()
        db_engine.dispose()


def test_event_application_is_transactional_and_not_repeated_for_same_cycle():
    db_engine, factory = _database()
    settings = _settings(extreme_event_probability=1)
    market_engine = MarketEngine(factory, settings)
    now = datetime(2030, 1, 1, 12, 0, 0)

    result = _run_cycle(market_engine, db_engine, factory, now)
    repeat = _run_cycle(market_engine, db_engine, factory, now)

    session = factory()
    try:
        assert result["event_ids"]
        assert repeat["executed"] is False
        assert session.query(models.MarketEventApplication).count() == 1
        assert session.query(models.MarketEvent).count() == 1
    finally:
        session.close()
        db_engine.dispose()


def test_restart_does_not_replay_an_already_applied_market_shock():
    db_engine, factory = _database()
    simulation_values = {
        "market_volatility": 0,
        "sector_volatility": 0,
        "stock_volatility": 0,
        "momentum_weight": 0,
        "mean_reversion_weight": 0,
        "normal_event_probability": 0,
    }
    first_engine = MarketEngine(
        factory,
        _settings(extreme_event_probability=1, **simulation_values),
    )
    restart_engine = MarketEngine(
        factory,
        _settings(extreme_event_probability=0, **simulation_values),
    )
    start = datetime(2030, 1, 1, 12, 0, 0)

    try:
        first = _run_cycle(first_engine, db_engine, factory, start)
        restarted = _run_cycle(
            restart_engine,
            db_engine,
            factory,
            start + timedelta(seconds=5),
        )

        session = factory()
        try:
            instrument = session.get(models.MarketInstrument, "TEST")
            assert first["event_ids"]
            assert restarted["executed"] is True
            assert abs(instrument.percent_change) < 1
            assert session.query(models.MarketEventApplication).count() == 2
        finally:
            session.close()
    finally:
        db_engine.dispose()
