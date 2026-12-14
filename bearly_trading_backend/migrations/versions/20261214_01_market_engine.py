"""Add persistent simulation engine state without replacing market data.

Revision ID: 20261214_01
Revises: 20261213_01
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy import inspect


revision = "20261214_01"
down_revision = "20261213_01"
branch_labels = None
depends_on = None


INSTRUMENT_COLUMNS = (
    sa.Column("isin", sa.String(length=12), nullable=True),
    sa.Column("reference_close", sa.Float(), nullable=True),
    sa.Column("reference_close_at", sa.DateTime(), nullable=True),
    sa.Column("reference_market_cap", sa.Float(), nullable=True),
    sa.Column("shares_outstanding", sa.Float(), nullable=True),
    sa.Column("reference_status", sa.String(), nullable=True),
    sa.Column("reference_updated_at", sa.DateTime(), nullable=True),
    sa.Column("simulated_market_cap", sa.Float(), nullable=True),
    sa.Column("market_momentum", sa.Float(), nullable=False, server_default="0"),
    sa.Column("last_price_updated_at", sa.DateTime(), nullable=True),
)


def _create_table_if_missing(name, columns, constraints=()):
    if name not in inspect(op.get_bind()).get_table_names():
        op.create_table(name, *columns, *constraints)


def upgrade():
    bind = op.get_bind()
    existing_tables = set(inspect(bind).get_table_names())
    if "market_instruments" in existing_tables:
        existing_columns = {
            column["name"] for column in inspect(bind).get_columns("market_instruments")
        }
        for column in INSTRUMENT_COLUMNS:
            if column.name not in existing_columns:
                op.add_column("market_instruments", column)

    _create_table_if_missing(
        "market_engine_state",
        [
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("regime", sa.String(), nullable=False, server_default="neutral"),
            sa.Column("cycle_interval_seconds", sa.Integer(), nullable=False, server_default="5"),
            sa.Column("market_momentum", sa.Float(), nullable=False, server_default="0"),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.Column("reference_sync_last_at", sa.DateTime(), nullable=True),
            sa.Column("reference_sync_last_attempt_at", sa.DateTime(), nullable=True),
            sa.Column("last_candle_aggregation_at", sa.DateTime(), nullable=True),
        ],
    )
    if "market_engine_state" in set(inspect(bind).get_table_names()):
        state_columns = {
            column["name"] for column in inspect(bind).get_columns("market_engine_state")
        }
        for column_name in (
            "reference_sync_last_attempt_at",
            "last_candle_aggregation_at",
            "cycle_interval_seconds",
        ):
            if column_name not in state_columns:
                column_type = (
                    sa.Integer()
                    if column_name == "cycle_interval_seconds"
                    else sa.DateTime()
                )
                op.add_column(
                    "market_engine_state",
                    sa.Column(
                        column_name,
                        column_type,
                        nullable=column_name != "cycle_interval_seconds",
                        server_default="5" if column_name == "cycle_interval_seconds" else None,
                    ),
                )
    _create_table_if_missing(
        "market_engine_cycles",
        [
            sa.Column("cycle_id", sa.String(length=64), primary_key=True),
            sa.Column("timestamp", sa.DateTime(), nullable=False),
            sa.Column("regime", sa.String(), nullable=False),
            sa.Column("market_return", sa.Float(), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False),
        ],
    )
    _create_table_if_missing(
        "market_engine_events",
        [
            sa.Column("event_id", sa.String(length=36), primary_key=True),
            sa.Column("event_type", sa.String(), nullable=False),
            sa.Column("scope", sa.String(), nullable=False),
            sa.Column("symbol", sa.String(), nullable=True),
            sa.Column("sector", sa.String(), nullable=True),
            sa.Column("direction", sa.Integer(), nullable=False),
            sa.Column("magnitude", sa.Float(), nullable=False),
            sa.Column("sensitivity", sa.Float(), nullable=False, server_default="1"),
            sa.Column("starts_at", sa.DateTime(), nullable=False),
            sa.Column("expires_at", sa.DateTime(), nullable=False),
            sa.Column("status", sa.String(), nullable=False, server_default="active"),
        ],
    )
    _create_table_if_missing(
        "market_engine_event_applications",
        [
            sa.Column(
                "event_id",
                sa.String(length=36),
                sa.ForeignKey("market_engine_events.event_id", ondelete="CASCADE"),
                primary_key=True,
            ),
            sa.Column(
                "cycle_id",
                sa.String(length=64),
                sa.ForeignKey("market_engine_cycles.cycle_id", ondelete="CASCADE"),
                primary_key=True,
            ),
            sa.Column("applied_at", sa.DateTime(), nullable=False),
        ],
    )
    tables = set(inspect(bind).get_table_names())
    if "market_engine_cycles" in tables:
        cycle_indexes = {
            index["name"] for index in inspect(bind).get_indexes("market_engine_cycles")
        }
        if "ix_market_engine_cycles_timestamp" not in cycle_indexes:
            op.create_index(
                "ix_market_engine_cycles_timestamp",
                "market_engine_cycles",
                ["timestamp"],
            )
    if "market_engine_events" in tables:
        event_indexes = {
            index["name"] for index in inspect(bind).get_indexes("market_engine_events")
        }
        if "ix_market_engine_events_expires_at" not in event_indexes:
            op.create_index(
                "ix_market_engine_events_expires_at",
                "market_engine_events",
                ["expires_at"],
            )


def downgrade():
    # This migration is intentionally forward-only: it adds durable market state
    # and preserves existing market history, so a destructive downgrade is unsafe.
    raise RuntimeError("Market engine data is durable; restore from a verified backup to downgrade.")
