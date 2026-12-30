"""
Paddy Farming Assistant - FieldHealthAnalysis ORM Model
Stores authenticated farmer-specific field health analysis snapshots and vegetation indices.
Enforces multi-tenant data isolation and powers Crop Health Summary synchronization.
"""

import uuid
from decimal import Decimal
from datetime import datetime, timezone
from typing import Optional, Dict, Any, TYPE_CHECKING

from sqlalchemy import (
    String,
    Numeric,
    DateTime,
    ForeignKey,
    Index,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.db.models.farmer import Farmer


class FieldHealthAnalysis(Base):
    """
    Persisted field health analysis record for an authenticated farmer.
    Stores factual spectral indices (NDVI, NDRE, GNDVI), overall condition assessment,
    and complete structured snapshot data.
    """
    __tablename__ = "field_health_analyses"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
        comment="Surrogate UUID primary key for analysis record",
    )
    farmer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("farmers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
        comment="Owner farmer UUID (strictly non-null for tenant isolation)",
    )
    field_id: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        index=True,
        comment="External field identifier (e.g. FIELD_02 or custom field ID)",
    )
    field_name: Mapped[str] = mapped_column(
        String(150),
        nullable=False,
        comment="Human-readable field or plot name",
    )
    latitude: Mapped[Decimal] = mapped_column(
        Numeric(9, 6),
        nullable=False,
        comment="Centroid latitude coordinate",
    )
    longitude: Mapped[Decimal] = mapped_column(
        Numeric(9, 6),
        nullable=False,
        comment="Centroid longitude coordinate",
    )
    ndvi: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(7, 4),
        nullable=True,
        comment="Normalized Difference Vegetation Index [-1.0 to 1.0]",
    )
    ndre: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(7, 4),
        nullable=True,
        comment="Normalized Difference Red Edge Index [-1.0 to 1.0]",
    )
    gndvi: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(7, 4),
        nullable=True,
        comment="Green Normalized Difference Vegetation Index [-1.0 to 1.0]",
    )
    overall_status: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
        comment="Synthesized health category: Healthy, Moderate Stress, High Vegetation Stress, etc.",
    )
    health_data: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSONB,
        nullable=True,
        comment="Complete structured health analysis snapshot payload",
    )
    time_series: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSONB,
        nullable=True,
        comment="Satellite observation time-series records",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
        comment="Analysis record creation timestamp in UTC",
    )

    # Relationship to owning farmer
    farmer: Mapped["Farmer"] = relationship(
        "Farmer",
        back_populates="field_health_analyses",
    )

    __table_args__ = (
        Index("ix_fha_farmer_created", "farmer_id", "created_at"),
        Index("ix_fha_farmer_field_created", "farmer_id", "field_id", "created_at"),
    )

    def __repr__(self) -> str:
        return f"<FieldHealthAnalysis(id={self.id}, farmer_id={self.farmer_id}, field_id='{self.field_id}', ndvi={self.ndvi})>"
