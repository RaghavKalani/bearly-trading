import logging
from datetime import timedelta, timezone
from uuid import uuid4

from sqlalchemy import exists, or_, select, update
from sqlalchemy.dialects.postgresql import insert as postgresql_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from market_engine.app import database
from market_engine.app.engine.runner import utc_now


LEASE_NAME = "primary-market-engine"
logger = logging.getLogger(__name__)


def _utc_naive(value):
    if value.tzinfo is not None:
        return value.astimezone(timezone.utc).replace(tzinfo=None)
    return value


def _active_heartbeat():
    lease = database.models.MarketEngineLease
    heartbeat = database.models.MarketEngineLeaseHeartbeat
    return exists(
        select(1).where(
            heartbeat.lease_name == lease.lease_name,
            heartbeat.owner_id == lease.owner_id,
            heartbeat.expires_at > utc_now(),
        )
    )


def _log_lease_state(session, action, owner_id, now):
    lease = database.models.MarketEngineLease
    heartbeat = database.models.MarketEngineLeaseHeartbeat
    state = (
        session.query(
            lease.owner_id,
            lease.expires_at,
            heartbeat.owner_id,
            heartbeat.expires_at,
        )
        .outerjoin(heartbeat, heartbeat.lease_name == lease.lease_name)
        .filter(lease.lease_name == LEASE_NAME)
        .first()
    )
    lease_owner, lease_expiry, heartbeat_owner, heartbeat_expiry = (
        state if state else (None, None, None, None)
    )
    logger.error(
        "Market engine lease %s failed: owner_id=%s current_owner_id=%s "
        "owner_matches=%s expires_at_utc=%s heartbeat_owner_id=%s "
        "heartbeat_owner_matches=%s heartbeat_expires_at_utc=%s now_utc=%s",
        action,
        owner_id,
        lease_owner,
        lease_owner == owner_id,
        lease_expiry.isoformat() if lease_expiry else None,
        heartbeat_owner,
        heartbeat_owner == owner_id,
        heartbeat_expiry.isoformat() if heartbeat_expiry else None,
        now.isoformat(),
    )


class LeaseLostError(RuntimeError):
    pass


class LeaseHandle:
    def __init__(self, owner_id, session_factory, lease_seconds=30):
        self.owner_id = owner_id
        self.session_factory = session_factory
        self.lease_seconds = lease_seconds

    def claim_for_cycle(self, session, now=None):
        now = _utc_naive(now or utc_now())
        expires_at = now + timedelta(seconds=self.lease_seconds)
        # Heartbeat expiry is authoritative while a long transaction locks the lease row.
        result = session.execute(
            update(database.models.MarketEngineLease)
            .where(
                database.models.MarketEngineLease.lease_name == LEASE_NAME,
                database.models.MarketEngineLease.owner_id == self.owner_id,
                database.models.MarketEngineLeaseHeartbeat.owner_id == self.owner_id,
                database.models.MarketEngineLeaseHeartbeat.expires_at > now,
                database.models.MarketEngineLease.lease_name
                == database.models.MarketEngineLeaseHeartbeat.lease_name,
            )
            .values(expires_at=expires_at, updated_at=now)
        )
        if result.rowcount != 1:
            _log_lease_state(session, "validation", self.owner_id, now)
            raise LeaseLostError("Market engine database lease is no longer owned.")
        logger.info(
            "Market engine lease validated: owner_id=%s expires_at_utc=%s",
            self.owner_id,
            expires_at.isoformat(),
        )

    def renew_for_cycle(self, session, now=None):
        # Flush price writes before refreshing the lease expiry.
        session.flush()
        now = _utc_naive(now or utc_now())
        expires_at = now + timedelta(seconds=self.lease_seconds)
        result = session.execute(
            update(database.models.MarketEngineLease)
            .where(
                database.models.MarketEngineLease.lease_name == LEASE_NAME,
                database.models.MarketEngineLease.owner_id == self.owner_id,
                database.models.MarketEngineLeaseHeartbeat.owner_id == self.owner_id,
                database.models.MarketEngineLeaseHeartbeat.expires_at > now,
                database.models.MarketEngineLease.lease_name
                == database.models.MarketEngineLeaseHeartbeat.lease_name,
            )
            .values(expires_at=expires_at, updated_at=now)
        )
        if result.rowcount != 1:
            _log_lease_state(session, "in-cycle renewal", self.owner_id, now)
            raise LeaseLostError("Market engine database lease is no longer owned.")
        logger.info(
            "Market engine lease renewed in cycle: owner_id=%s expires_at_utc=%s",
            self.owner_id,
            expires_at.isoformat(),
        )

    def heartbeat(self):
        session = self.session_factory()
        try:
            now = utc_now()
            expires_at = now + timedelta(seconds=self.lease_seconds)
            result = session.execute(
                update(database.models.MarketEngineLeaseHeartbeat)
                .where(
                    database.models.MarketEngineLeaseHeartbeat.lease_name == LEASE_NAME,
                    database.models.MarketEngineLeaseHeartbeat.owner_id == self.owner_id,
                    database.models.MarketEngineLeaseHeartbeat.expires_at > now,
                )
                .values(expires_at=expires_at, updated_at=now)
            )
            session.commit()
            renewed = result.rowcount == 1
            if renewed:
                logger.info(
                    "Market engine lease heartbeat renewed: owner_id=%s expires_at_utc=%s",
                    self.owner_id,
                    expires_at.isoformat(),
                )
            else:
                _log_lease_state(session, "heartbeat", self.owner_id, now)
            return renewed
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def renew(self):
        return self.heartbeat()

    def release(self):
        session = self.session_factory()
        try:
            now = utc_now()
            released_heartbeat = session.query(
                database.models.MarketEngineLeaseHeartbeat
            ).filter_by(
                lease_name=LEASE_NAME,
                owner_id=self.owner_id,
            ).update(
                {"owner_id": None, "expires_at": now, "updated_at": now},
                synchronize_session=False,
            )
            released_lease = session.query(database.models.MarketEngineLease).filter_by(
                lease_name=LEASE_NAME,
                owner_id=self.owner_id,
            ).update(
                {"owner_id": None, "expires_at": now, "updated_at": now},
                synchronize_session=False,
            )
            session.commit()
            logger.info(
                "Market engine lease released: owner_id=%s released=%s",
                self.owner_id,
                released_heartbeat == 1 and released_lease == 1,
            )
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()


def _insert_row(session, model, values, dialect_name):
    if dialect_name == "postgresql":
        statement = postgresql_insert(model).values(**values)
        statement = statement.on_conflict_do_nothing(
            index_elements=[model.lease_name]
        )
        session.execute(statement)
    elif dialect_name == "sqlite":
        statement = sqlite_insert(model).values(**values)
        statement = statement.on_conflict_do_nothing(
            index_elements=[model.lease_name]
        )
        session.execute(statement)
    else:
        session.add(model(**values))


def _ensure_lease_rows(session, dialect_name):
    lease = session.get(database.models.MarketEngineLease, LEASE_NAME)
    if lease is None:
        now = utc_now()
        _insert_row(
            session,
            database.models.MarketEngineLease,
            {
                "lease_name": LEASE_NAME,
                "owner_id": None,
                "expires_at": now,
                "updated_at": now,
            },
            dialect_name,
        )
        session.flush()
        lease = session.get(database.models.MarketEngineLease, LEASE_NAME)

    if session.get(database.models.MarketEngineLeaseHeartbeat, LEASE_NAME) is None:
        _insert_row(
            session,
            database.models.MarketEngineLeaseHeartbeat,
            {
                "lease_name": LEASE_NAME,
                "owner_id": lease.owner_id,
                "expires_at": lease.expires_at,
                "updated_at": lease.updated_at,
            },
            dialect_name,
        )
        session.flush()


def acquire_lease(db_engine, session_factory, lease_seconds=30):
    owner_id = str(uuid4())
    session = session_factory()
    try:
        _ensure_lease_rows(session, db_engine.dialect.name)
        session.commit()

        now = utc_now()
        expires_at = now + timedelta(seconds=lease_seconds)
        result = session.execute(
            update(database.models.MarketEngineLease)
            .where(
                database.models.MarketEngineLease.lease_name == LEASE_NAME,
                or_(
                    database.models.MarketEngineLease.owner_id == owner_id,
                    ~_active_heartbeat(),
                ),
            )
            .values(owner_id=owner_id, expires_at=expires_at, updated_at=now)
        )
        if result.rowcount != 1:
            session.rollback()
            _log_lease_state(session, "acquisition", owner_id, now)
            return None

        heartbeat_result = session.execute(
            update(database.models.MarketEngineLeaseHeartbeat)
            .where(
                database.models.MarketEngineLeaseHeartbeat.lease_name == LEASE_NAME,
            )
            .values(owner_id=owner_id, expires_at=expires_at, updated_at=now)
        )
        if heartbeat_result.rowcount != 1:
            raise RuntimeError("Market engine heartbeat row is missing.")
        session.commit()
        logger.info(
            "Market engine lease acquired: owner_id=%s expires_at_utc=%s",
            owner_id,
            expires_at.isoformat(),
        )
        return LeaseHandle(
            owner_id,
            session_factory=session_factory,
            lease_seconds=lease_seconds,
        )
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
