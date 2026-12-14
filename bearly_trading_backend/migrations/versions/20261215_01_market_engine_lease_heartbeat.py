"""Add an independent heartbeat for long market-engine transactions.

Revision ID: 20261215_01
Revises: 20261214_02
"""
from datetime import datetime

import sqlalchemy as sa
from alembic import op
from sqlalchemy import inspect, text


revision = "20261215_01"
down_revision = "20261214_02"
branch_labels = None
depends_on = None


TABLE_NAME = "market_engine_lease_heartbeats"


def upgrade():
    if TABLE_NAME not in set(inspect(op.get_bind()).get_table_names()):
        op.create_table(
            TABLE_NAME,
            sa.Column(
                "lease_name",
                sa.String(length=64),
                sa.ForeignKey("market_engine_leases.lease_name", ondelete="CASCADE"),
                primary_key=True,
                nullable=False,
            ),
            sa.Column("owner_id", sa.String(length=36), nullable=True),
            sa.Column("expires_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False, default=datetime.utcnow),
        )
        op.get_bind().execute(
            text(
                "INSERT INTO market_engine_lease_heartbeats "
                "(lease_name, owner_id, expires_at, updated_at) "
                "SELECT lease_name, owner_id, expires_at, updated_at "
                "FROM market_engine_leases"
            )
        )


def downgrade():
    if TABLE_NAME in set(inspect(op.get_bind()).get_table_names()):
        op.drop_table(TABLE_NAME)
