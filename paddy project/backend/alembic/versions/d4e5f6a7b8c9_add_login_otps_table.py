"""add_login_otps_table

Revision ID: d4e5f6a7b8c9
Revises: c8d4e5f6a7b8
Create Date: 2026-12-29 11:10:00.000000

Creates 'public.login_otps' table for passwordless farmer SMS OTP sign-in.
Idempotent across repeated upgrade/downgrade invocations.
"""
from typing import Sequence, Union
import logging

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

logger = logging.getLogger("alembic.runtime.migration")

revision: str = "d4e5f6a7b8c9"
down_revision: Union[str, Sequence[str], None] = "c8d4e5f6a7b8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _table_exists(table_name: str) -> bool:
    bind = op.get_bind()
    res = bind.execute(
        sa.text(
            "SELECT 1 FROM information_schema.tables "
            "WHERE table_schema = 'public' AND table_name = :t;"
        ),
        {"t": table_name},
    ).scalar()
    return bool(res)


def _index_exists(index_name: str) -> bool:
    bind = op.get_bind()
    res = bind.execute(
        sa.text(
            "SELECT 1 FROM pg_indexes "
            "WHERE schemaname = 'public' AND indexname = :idx;"
        ),
        {"idx": index_name},
    ).scalar()
    return bool(res)


def upgrade() -> None:
    if not _table_exists("login_otps"):
        op.create_table(
            "login_otps",
            sa.Column(
                "id",
                postgresql.UUID(as_uuid=True),
                primary_key=True,
                server_default=sa.text("gen_random_uuid()"),
                comment="Primary UUID key for login OTP session",
            ),
            sa.Column(
                "farmer_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("farmers.id", ondelete="CASCADE"),
                nullable=False,
                comment="Associated registered farmer ID",
            ),
            sa.Column(
                "mobile_number",
                sa.String(25),
                nullable=False,
                comment="Raw mobile number entered during login OTP request",
            ),
            sa.Column(
                "normalized_mobile",
                sa.String(25),
                nullable=False,
                comment="E.164 normalized phone identity (+91XXXXXXXXXX)",
            ),
            sa.Column(
                "otp_hash",
                sa.String(255),
                nullable=False,
                comment="Cryptographically hashed 6-digit OTP (Argon2id)",
            ),
            sa.Column(
                "attempts",
                sa.Integer(),
                server_default=sa.text("0"),
                nullable=False,
                comment="Number of incorrect OTP verification attempts",
            ),
            sa.Column(
                "max_attempts",
                sa.Integer(),
                server_default=sa.text("5"),
                nullable=False,
                comment="Maximum allowed incorrect attempts before session lockout",
            ),
            sa.Column(
                "is_used",
                sa.Boolean(),
                server_default=sa.text("false"),
                nullable=False,
                comment="Flag indicating login OTP was consumed or invalidated",
            ),
            sa.Column(
                "expires_at",
                sa.DateTime(timezone=True),
                nullable=False,
                comment="OTP expiration timestamp in UTC (5 minutes from dispatch)",
            ),
            sa.Column(
                "last_resend_at",
                sa.DateTime(timezone=True),
                nullable=False,
                comment="Timestamp of latest OTP dispatch for 60s resend cooldown",
            ),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.func.now(),
                nullable=False,
                comment="Record creation timestamp in UTC",
            ),
        )
        logger.info("Successfully created 'login_otps' table.")

    if not _index_exists("ix_login_otps_farmer_id"):
        op.create_index("ix_login_otps_farmer_id", "login_otps", ["farmer_id"])
    if not _index_exists("ix_login_otps_normalized_mobile"):
        op.create_index("ix_login_otps_normalized_mobile", "login_otps", ["normalized_mobile"])


def downgrade() -> None:
    if _index_exists("ix_login_otps_normalized_mobile"):
        op.drop_index("ix_login_otps_normalized_mobile", table_name="login_otps")
    if _index_exists("ix_login_otps_farmer_id"):
        op.drop_index("ix_login_otps_farmer_id", table_name="login_otps")
    if _table_exists("login_otps"):
        op.drop_table("login_otps")
        logger.info("Successfully dropped 'login_otps' table.")
