"""Add session authentication and account profile data.

Revision ID: 20261213_01
Revises:
"""
from datetime import datetime
from uuid import uuid4

import sqlalchemy as sa
from alembic import op
from sqlalchemy import inspect, text


revision = "20261213_01"
down_revision = None
branch_labels = None
depends_on = None


USER_COLUMNS = {
    "public_id": sa.Column("public_id", sa.String(length=36), nullable=True),
    "normalized_email": sa.Column("normalized_email", sa.String(), nullable=True),
    "full_name": sa.Column("full_name", sa.String(), nullable=True),
    "password_hash": sa.Column("password_hash", sa.String(), nullable=True),
    "account_status": sa.Column(
        "account_status", sa.String(), nullable=True, server_default="active"
    ),
    "email_verified": sa.Column(
        "email_verified", sa.Boolean(), nullable=True, server_default=sa.false()
    ),
    "created_at": sa.Column("created_at", sa.DateTime(), nullable=True),
    "updated_at": sa.Column("updated_at", sa.DateTime(), nullable=True),
    "last_login_at": sa.Column("last_login_at", sa.DateTime(), nullable=True),
}


def upgrade():
    from app.models import Base

    bind = op.get_bind()
    Base.metadata.create_all(bind=bind, checkfirst=True)
    inspector = inspect(bind)
    existing_columns = {column["name"] for column in inspector.get_columns("users")}
    for name, column in USER_COLUMNS.items():
        if name not in existing_columns:
            op.add_column("users", column)

    rows = bind.execute(
        text(
            "SELECT id, username, email, hashed_password, public_id "
            "FROM users ORDER BY id"
        )
    ).mappings().all()
    normalized_emails = {}
    for row in rows:
        normalized_email = (row["email"] or "").strip().casefold()
        if not normalized_email:
            raise RuntimeError(
                "A legacy user has no email address; resolve it before applying this migration."
            )
        if normalized_email in normalized_emails:
            raise RuntimeError(
                "Existing user emails collide after normalization; resolve duplicates before applying this migration."
            )
        normalized_emails[normalized_email] = row["id"]
        bind.execute(
            text(
                "UPDATE users SET public_id = :public_id, "
                "normalized_email = :normalized_email, "
                "full_name = COALESCE(NULLIF(full_name, ''), username), "
                "password_hash = COALESCE(password_hash, hashed_password), "
                "account_status = COALESCE(account_status, 'active'), "
                "email_verified = COALESCE(email_verified, :not_verified) "
                "WHERE id = :user_id"
            ),
            {
                "public_id": row["public_id"] or str(uuid4()),
                "normalized_email": normalized_email,
                "not_verified": False,
                "user_id": row["id"],
            },
        )

    inspector = inspect(bind)
    unique_names = {
        constraint.get("name")
        for constraint in inspector.get_unique_constraints("users")
    }
    unique_columns = {
        tuple(index["column_names"])
        for index in inspector.get_indexes("users")
        if index.get("unique")
    }
    for column_name, index_name in (
        ("public_id", "uq_users_public_id"),
        ("normalized_email", "uq_users_normalized_email"),
    ):
        if (column_name,) not in unique_columns and index_name not in unique_names:
            op.create_index(index_name, "users", [column_name], unique=True)

    if bind.dialect.name != "sqlite":
        required_columns = {
            "public_id": sa.String(length=36),
            "normalized_email": sa.String(),
            "full_name": sa.String(),
            "account_status": sa.String(),
            "email_verified": sa.Boolean(),
        }
        for column_name, column_type in required_columns.items():
            op.alter_column(
                "users",
                column_name,
                existing_type=column_type,
                nullable=False,
            )

    profiles = bind.execute(text("SELECT user_id FROM user_profiles")).scalars().all()
    known_profiles = set(profiles)
    for row in bind.execute(
        text("SELECT id, full_name, username FROM users")
    ).mappings():
        if row["id"] not in known_profiles:
            bind.execute(
                text(
                    "INSERT INTO user_profiles "
                    "(user_id, display_name, profile_picture, bio, created_at, updated_at) "
                    "VALUES (:user_id, :display_name, NULL, NULL, :created_at, :updated_at)"
                ),
                {
                    "user_id": row["id"],
                    "display_name": row["full_name"] or row["username"],
                    "created_at": datetime.utcnow(),
                    "updated_at": datetime.utcnow(),
                },
            )


def downgrade():
    bind = op.get_bind()
    for table_name in (
        "account_deletion_requests",
        "auth_login_attempts",
        "email_verification_tokens",
        "password_reset_tokens",
        "auth_sessions",
        "user_profiles",
    ):
        op.drop_table(table_name)
    inspector = inspect(bind)
    for index in inspector.get_indexes("users"):
        if index["name"] in {"uq_users_public_id", "uq_users_normalized_email"}:
            op.drop_index(index["name"], table_name="users")
    if bind.dialect.name == "sqlite":
        with op.batch_alter_table("users") as batch:
            for name in reversed(tuple(USER_COLUMNS)):
                batch.drop_column(name)
    else:
        for name in reversed(tuple(USER_COLUMNS)):
            op.drop_column("users", name)
