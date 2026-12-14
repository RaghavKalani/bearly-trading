"""Create the persistent market engine lease table.

Revision ID: 20261214_02
Revises: 20261214_01
"""
from datetime import datetime

import sqlalchemy as sa
from alembic import op
from sqlalchemy import inspect


revision = "20261214_02"
down_revision = "20261214_01"
branch_labels = None
depends_on = None


TABLE_NAME = "market_engine_leases"


def upgrade():
    if TABLE_NAME not in set(inspect(op.get_bind()).get_table_names()):
        op.create_table(
            TABLE_NAME,
            sa.Column("lease_name", sa.String(length=64), primary_key=True, nullable=False),
            sa.Column("owner_id", sa.String(length=36), nullable=True),
            sa.Column("expires_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False, default=datetime.utcnow),
        )


def downgrade():
    if TABLE_NAME in set(inspect(op.get_bind()).get_table_names()):
        op.drop_table(TABLE_NAME)
