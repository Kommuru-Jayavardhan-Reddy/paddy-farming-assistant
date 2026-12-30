"""add_ix_fields_is_user_created

Revision ID: c8d4e5f6a7b8
Revises: b2c3d4e5f6a7
Create Date: 2026-12-02 17:12:00.000000

Adds the missing btree index 'ix_fields_is_user_created' on 'public.fields(is_user_created)'
so database schema matches app.db.models.field.Field(is_user_created index=True)
and public_catalog_only queries stay indexed. Idempotent across repeated runs.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "c8d4e5f6a7b8"
down_revision: Union[str, Sequence[str], None] = "b2c3d4e5f6a7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def index_exists(index_name: str) -> bool:
    """Checks if an index exists in public schema."""
    bind = op.get_bind()
    res = bind.execute(
        sa.text("SELECT 1 FROM pg_indexes WHERE schemaname = 'public' AND indexname = :idx;"),
        {"idx": index_name},
    ).scalar()
    return bool(res)


def upgrade() -> None:
    """Create missing ix_fields_is_user_created index on public.fields."""
    if not index_exists("ix_fields_is_user_created"):
        op.create_index("ix_fields_is_user_created", "fields", ["is_user_created"], unique=False)


def downgrade() -> None:
    """Drop ix_fields_is_user_created index from public.fields."""
    if index_exists("ix_fields_is_user_created"):
        op.drop_index("ix_fields_is_user_created", table_name="fields")
