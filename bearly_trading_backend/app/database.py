import logging
import os
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from dotenv import load_dotenv
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker


load_dotenv(Path(__file__).resolve().parents[1] / ".env")
logger = logging.getLogger(__name__)
DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise RuntimeError(
        "DATABASE_URL must be configured in bearly_trading_backend/.env or the process environment."
    )
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {},
    pool_pre_ping=True,
    hide_parameters=True,
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def verify_database_connection():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError as error:
        logger.error(
            "Database connection failed (%s).",
            type(getattr(error, "orig", None) or error).__name__,
        )
        raise RuntimeError(
            f"Unable to connect to the configured {engine.dialect.name} database. "
            "Check the database URL, DNS/network access, and credentials."
        ) from None


def ensure_legacy_columns():
    if engine.dialect.name != "sqlite":
        return

    with engine.begin() as connection:
        tables = set(inspect(connection).get_table_names())
        if "users" in tables:
            columns = {column["name"] for column in inspect(connection).get_columns("users")}
            if "google_id" not in columns:
                connection.execute(text("ALTER TABLE users ADD COLUMN google_id VARCHAR"))
                columns.add("google_id")
            additions = {
                "public_id": "VARCHAR(36)",
                "normalized_email": "VARCHAR",
                "full_name": "VARCHAR",
                "password_hash": "VARCHAR",
                "account_status": "VARCHAR NOT NULL DEFAULT 'active'",
                "email_verified": "BOOLEAN NOT NULL DEFAULT 0",
                "created_at": "DATETIME",
                "updated_at": "DATETIME",
                "last_login_at": "DATETIME",
            }
            for name, definition in additions.items():
                if name not in columns:
                    connection.execute(text(f"ALTER TABLE users ADD COLUMN {name} {definition}"))
            users = connection.execute(
                text("SELECT id, username, email, hashed_password, public_id, normalized_email FROM users")
            ).mappings().all()
            emails = {}
            for user in users:
                normalized_email = (user["email"] or "").strip().casefold()
                if not normalized_email:
                    raise RuntimeError(
                        "A legacy user has no email address; authentication migration stopped."
                    )
                if normalized_email in emails:
                    raise RuntimeError(
                        "Existing user emails collide after normalization; resolve duplicates before migration."
                    )
                emails[normalized_email] = user["id"]
                connection.execute(
                    text(
                        "UPDATE users SET public_id = COALESCE(public_id, :public_id), "
                        "normalized_email = :normalized_email, "
                        "full_name = COALESCE(NULLIF(full_name, ''), username), "
                        "password_hash = COALESCE(password_hash, hashed_password) "
                        "WHERE id = :user_id"
                    ),
                    {
                        "public_id": str(uuid4()),
                        "normalized_email": normalized_email,
                        "user_id": user["id"],
                    },
                )
            try:
                connection.execute(
                    text("CREATE UNIQUE INDEX IF NOT EXISTS uq_users_public_id ON users (public_id)")
                )
                connection.execute(
                    text(
                        "CREATE UNIQUE INDEX IF NOT EXISTS uq_users_normalized_email "
                        "ON users (normalized_email)"
                    )
                )
            except IntegrityError as error:
                raise RuntimeError(
                    "Could not enforce unique normalized user emails; resolve duplicates before migration."
                ) from error
        if "trades" in tables:
            columns = {column["name"] for column in inspect(connection).get_columns("trades")}
            if "realized_profit" not in columns:
                connection.execute(
                    text("ALTER TABLE trades ADD COLUMN realized_profit FLOAT NOT NULL DEFAULT 0")
                )
            if "total_value" not in columns:
                connection.execute(text("ALTER TABLE trades ADD COLUMN total_value FLOAT"))
            if "status" not in columns:
                connection.execute(
                    text("ALTER TABLE trades ADD COLUMN status VARCHAR NOT NULL DEFAULT 'completed'")
                )
            if "order_reference" not in columns:
                connection.execute(text("ALTER TABLE trades ADD COLUMN order_reference VARCHAR"))
            if "idempotency_key" not in columns:
                connection.execute(text("ALTER TABLE trades ADD COLUMN idempotency_key VARCHAR"))
            connection.execute(
                text("UPDATE trades SET total_value = quantity * price WHERE total_value IS NULL")
            )
            connection.execute(
                text("UPDATE trades SET order_reference = 'trade-' || id WHERE order_reference IS NULL")
            )
            connection.execute(
                text(
                    "CREATE UNIQUE INDEX IF NOT EXISTS uq_trade_order_reference "
                    "ON trades (order_reference)"
                )
            )
            connection.execute(
                text(
                    "CREATE UNIQUE INDEX IF NOT EXISTS uq_trade_user_idempotency "
                    "ON trades (user_id, idempotency_key)"
                )
            )
        if "market_instruments" in tables:
            columns = {
                column["name"]
                for column in inspect(connection).get_columns("market_instruments")
            }
            additions = {
                "previous_close": "FLOAT",
                "change": "FLOAT",
                "percent_change": "FLOAT",
                "exchange": "VARCHAR NOT NULL DEFAULT 'NSE'",
                "series": "VARCHAR NOT NULL DEFAULT 'EQ'",
                "trading_eligible": "BOOLEAN NOT NULL DEFAULT 1",
                "price_source": "VARCHAR NOT NULL DEFAULT 'SIMULATED'",
                "stock_master_source": "VARCHAR NOT NULL DEFAULT 'legacy_seed'",
                "source_updated_at": "DATETIME",
                "isin": "VARCHAR(12)",
                "reference_close": "FLOAT",
                "reference_close_at": "DATETIME",
                "reference_market_cap": "FLOAT",
                "shares_outstanding": "FLOAT",
                "reference_status": "VARCHAR",
                "reference_updated_at": "DATETIME",
                "simulated_market_cap": "FLOAT",
                "market_momentum": "FLOAT NOT NULL DEFAULT 0",
                "last_price_updated_at": "DATETIME",
            }
            for name, definition in additions.items():
                if name not in columns:
                    connection.execute(
                        text(f"ALTER TABLE market_instruments ADD COLUMN {name} {definition}")
                    )
        if "market_engine_state" in tables:
            columns = {
                column["name"]
                for column in inspect(connection).get_columns("market_engine_state")
            }
            additions = {
                "reference_sync_last_attempt_at": "DATETIME",
                "last_candle_aggregation_at": "DATETIME",
                "cycle_interval_seconds": "INTEGER NOT NULL DEFAULT 5",
            }
            for name, definition in additions.items():
                if name not in columns:
                    connection.execute(
                        text(f"ALTER TABLE market_engine_state ADD COLUMN {name} {definition}")
                    )

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
