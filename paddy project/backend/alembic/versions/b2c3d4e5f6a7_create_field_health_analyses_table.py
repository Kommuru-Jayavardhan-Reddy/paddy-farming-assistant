"""create_field_health_analyses_table

Revision ID: b2c3d4e5f6a7
Revises: a1b2c3d4e5f6
Create Date: 2026-11-20 13:45:00.000000

Creates the 'field_health_analyses' table for authentic, farmer-specific
persisted field health analysis history and Crop Health Summary synchronization.
Includes foreign key to 'farmers.id' with CASCADE delete, indexes on farmer_id,
field_id, and created_at for fast, isolated queries.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = 'b2c3d4e5f6a7'
down_revision: Union[str, Sequence[str], None] = 'a1b2c3d4e5f6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def table_exists(table_name: str) -> bool:
    """Checks if a table exists in the public schema."""
    bind = op.get_bind()
    res = bind.execute(sa.text("""
        SELECT 1 FROM information_schema.tables 
        WHERE table_schema = 'public' AND table_name = :t;
    """), {"t": table_name}).scalar()
    return bool(res)


def upgrade() -> None:
    """Creates the field_health_analyses table."""
    if not table_exists('field_health_analyses'):
        op.create_table(
            'field_health_analyses',
            sa.Column(
                'id',
                postgresql.UUID(as_uuid=True),
                primary_key=True,
                server_default=sa.text('gen_random_uuid()'),
                nullable=False,
                comment='Surrogate UUID primary key for analysis record',
            ),
            sa.Column(
                'farmer_id',
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey('farmers.id', ondelete='CASCADE'),
                nullable=False,
                index=True,
                comment='Authenticated farmer UUID owner',
            ),
            sa.Column(
                'field_id',
                sa.String(length=50),
                nullable=False,
                index=True,
                comment='External field identifier (e.g. FIELD_02 or custom field ID)',
            ),
            sa.Column(
                'field_name',
                sa.String(length=150),
                nullable=False,
                comment='Human-readable field name or location',
            ),
            sa.Column(
                'latitude',
                sa.Numeric(precision=9, scale=6),
                nullable=False,
                comment='WGS84 centroid latitude coordinate',
            ),
            sa.Column(
                'longitude',
                sa.Numeric(precision=9, scale=6),
                nullable=False,
                comment='WGS84 centroid longitude coordinate',
            ),
            sa.Column(
                'ndvi',
                sa.Numeric(precision=7, scale=4),
                nullable=True,
                comment='Normalized Difference Vegetation Index [-1.0 to 1.0]',
            ),
            sa.Column(
                'ndre',
                sa.Numeric(precision=7, scale=4),
                nullable=True,
                comment='Normalized Difference Red Edge Index [-1.0 to 1.0]',
            ),
            sa.Column(
                'gndvi',
                sa.Numeric(precision=7, scale=4),
                nullable=True,
                comment='Green Normalized Difference Vegetation Index [-1.0 to 1.0]',
            ),
            sa.Column(
                'overall_status',
                sa.String(length=50),
                nullable=True,
                comment="Synthesized health status: 'Healthy', 'Moderate Stress', etc.",
            ),
            sa.Column(
                'health_data',
                postgresql.JSONB(astext_type=sa.Text()),
                nullable=True,
                comment='Full structured health analysis snapshot payload',
            ),
            sa.Column(
                'time_series',
                postgresql.JSONB(astext_type=sa.Text()),
                nullable=True,
                comment='Satellite observation time-series data',
            ),
            sa.Column(
                'created_at',
                sa.DateTime(timezone=True),
                server_default=sa.text('now()'),
                nullable=False,
                index=True,
                comment='Analysis timestamp in UTC',
            ),
        )
        op.create_index(
            'ix_fha_farmer_created',
            'field_health_analyses',
            ['farmer_id', 'created_at'],
            unique=False,
        )
        op.create_index(
            'ix_fha_farmer_field_created',
            'field_health_analyses',
            ['farmer_id', 'field_id', 'created_at'],
            unique=False,
        )


def downgrade() -> None:
    """Drops the field_health_analyses table."""
    if table_exists('field_health_analyses'):
        op.drop_index('ix_fha_farmer_field_created', table_name='field_health_analyses')
        op.drop_index('ix_fha_farmer_created', table_name='field_health_analyses')
        op.drop_table('field_health_analyses')
