from sqlalchemy import create_engine, inspect, text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
import os

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./bearly_trading.db")

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def ensure_legacy_columns():
    if engine.dialect.name != "sqlite":
        return

    with engine.begin() as connection:
        tables = set(inspect(connection).get_table_names())
        if "users" in tables:
            columns = {column["name"] for column in inspect(connection).get_columns("users")}
            if "google_id" not in columns:
                connection.execute(text("ALTER TABLE users ADD COLUMN google_id VARCHAR"))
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
            }
            for name, definition in additions.items():
                if name not in columns:
                    connection.execute(
                        text(f"ALTER TABLE market_instruments ADD COLUMN {name} {definition}")
                    )

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
