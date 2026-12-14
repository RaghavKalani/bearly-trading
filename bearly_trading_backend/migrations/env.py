import os
from logging.config import fileConfig
from pathlib import Path

from alembic import context
from dotenv import load_dotenv
from sqlalchemy import engine_from_config, pool
from sqlalchemy.exc import OperationalError


config = context.config
fileConfig(config.config_file_name)
load_dotenv(Path(__file__).resolve().parents[1] / ".env")

database_url = os.getenv("DATABASE_URL_UNPOOLED")
if not database_url:
    raise RuntimeError(
        "Set DATABASE_URL_UNPOOLED in bearly_trading_backend/.env before running migrations."
    )
if database_url.startswith("postgres://"):
    database_url = database_url.replace("postgres://", "postgresql://", 1)
config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))

from app.models import Base

target_metadata = Base.metadata


def run_migrations_offline():
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online():
    connect_args = (
        {"check_same_thread": False}
        if config.get_main_option("sqlalchemy.url").startswith("sqlite")
        else {}
    )
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
        connect_args=connect_args,
        pool_pre_ping=True,
    )
    try:
        connection = connectable.connect()
    except OperationalError as error:
        code = getattr(getattr(error, "orig", None), "pgcode", None)
        suffix = f" SQLSTATE {code}." if code else ""
        raise RuntimeError(
            "Unable to connect to DATABASE_URL_UNPOOLED for migrations. "
            f"Check direct-endpoint DNS/network access and credentials.{suffix}"
        ) from None
    with connection:
        context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
