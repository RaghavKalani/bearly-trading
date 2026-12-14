import os
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import sessionmaker

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

from market_engine.app import database
from market_engine.app.engine.runner import utc_now
from market_engine.app.persistence.lease import LEASE_NAME, acquire_lease


@pytest.mark.skipif(
    not os.getenv("MARKET_ENGINE_TEST_DATABASE_URL"),
    reason="Set MARKET_ENGINE_TEST_DATABASE_URL to a disposable migrated PostgreSQL database.",
)
def test_postgres_transaction_pooled_lease_has_one_owner():
    db_engine = create_engine(os.environ["MARKET_ENGINE_TEST_DATABASE_URL"])
    factory = sessionmaker(bind=db_engine, expire_on_commit=False)
    if not inspect(db_engine).has_table(database.models.MarketEngineLease.__tablename__):
        pytest.skip("The disposable PostgreSQL database is not migrated.")
    if not inspect(db_engine).has_table(
        database.models.MarketEngineLeaseHeartbeat.__tablename__
    ):
        pytest.skip("The disposable PostgreSQL database does not have the heartbeat migration.")

    session = factory()
    try:
        existing = session.get(database.models.MarketEngineLease, LEASE_NAME)
        if existing and existing.expires_at > utc_now() and existing.owner_id:
            pytest.skip("The disposable database already has a live engine lease.")
    finally:
        session.close()

    barrier = Barrier(2)

    def try_acquire():
        barrier.wait()
        return acquire_lease(db_engine, factory, lease_seconds=30)

    with ThreadPoolExecutor(max_workers=2) as pool:
        leases = list(pool.map(lambda _index: try_acquire(), range(2)))

    acquired = [lease for lease in leases if lease is not None]
    try:
        assert len(acquired) == 1
    finally:
        for lease in acquired:
            lease.release()
        db_engine.dispose()


@pytest.mark.skipif(
    not os.getenv("MARKET_ENGINE_TEST_DATABASE_URL"),
    reason="Set MARKET_ENGINE_TEST_DATABASE_URL to a disposable migrated PostgreSQL database.",
)
def test_postgres_heartbeat_renews_while_cycle_transaction_holds_lease_row():
    db_engine = create_engine(os.environ["MARKET_ENGINE_TEST_DATABASE_URL"])
    factory = sessionmaker(bind=db_engine, expire_on_commit=False)
    if not inspect(db_engine).has_table(database.models.MarketEngineLeaseHeartbeat.__tablename__):
        pytest.skip("The disposable PostgreSQL database does not have the heartbeat migration.")

    lease = acquire_lease(db_engine, factory, lease_seconds=30)
    if lease is None:
        pytest.skip("The disposable database already has a live engine lease.")

    cycle_session = factory()
    try:
        lease.claim_for_cycle(cycle_session)
        assert lease.heartbeat() is True
        lease.renew_for_cycle(cycle_session)
        cycle_session.commit()
    finally:
        cycle_session.rollback()
        cycle_session.close()
        lease.release()
        db_engine.dispose()
