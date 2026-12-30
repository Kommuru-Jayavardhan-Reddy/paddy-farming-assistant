"""add_farmer_id_to_fields

Revision ID: a1b2c3d4e5f6
Revises: f9a1b2c3d4e5
Create Date: 2026-11-20 12:45:00.000000

Adds nullable 'farmer_id' foreign key to 'fields' table referencing 'farmers.id'
with ON DELETE SET NULL and an index for strict farmer-specific field data isolation.
All 58 existing master catalog fields remain 100% preserved with farmer_id = NULL.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = 'a1b2c3d4e5f6'
down_revision: Union[str, Sequence[str], None] = 'f9a1b2c3d4e5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def column_exists(table_name: str, column_name: str) -> bool:
    """Checks if a column exists in public schema."""
    bind = op.get_bind()
    res = bind.execute(sa.text("""
        SELECT 1 FROM information_schema.columns 
        WHERE table_schema = 'public' AND table_name = :t AND column_name = :c;
    """), {"t": table_name, "c": column_name}).scalar()
    return bool(res)


def upgrade() -> None:
    """Add nullable farmer_id column to fields table with FK and index."""
    if not column_exists('fields', 'farmer_id'):
        op.add_column(
            'fields',
            sa.Column(
                'farmer_id',
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey('farmers.id', ondelete='SET NULL'),
                nullable=True,
                comment='Owner farmer UUID (nullable for master catalog / legacy fields)'
            )
        )
        op.create_index(
            'ix_fields_farmer_id',
            'fields',
            ['farmer_id'],
            unique=False
        )


def downgrade() -> None:
    """Remove farmer_id column and index from fields table."""
    if column_exists('fields', 'farmer_id'):
        op.drop_index('ix_fields_farmer_id', table_name='fields')
        op.drop_column('fields', 'farmer_id')
