"""
Paddy Farming Assistant - Field Health Analysis Repository
Handles asynchronous CRUD operations for persisted field health analysis records.
Enforces strict multi-tenant data isolation at the database query level.
"""

import logging
import uuid
from typing import Optional, List, Tuple, Sequence, Dict, Any
from sqlalchemy import select, func, delete, distinct
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.field_health import FieldHealthAnalysis
from app.db.repositories.base import BaseRepository

logger = logging.getLogger(__name__)


class FieldHealthRepository(BaseRepository[FieldHealthAnalysis]):
    """
    Asynchronous repository for farmer field health analysis history.
    """

    def __init__(self, session: AsyncSession):
        super().__init__(FieldHealthAnalysis, session)

    async def create_analysis(
        self,
        farmer_id: uuid.UUID,
        field_id: str,
        field_name: str,
        latitude: float,
        longitude: float,
        ndvi: Optional[float] = None,
        ndre: Optional[float] = None,
        gndvi: Optional[float] = None,
        overall_status: Optional[str] = None,
        health_data: Optional[Dict[str, Any]] = None,
        time_series: Optional[Dict[str, Any]] = None,
    ) -> FieldHealthAnalysis:
        """
        Creates and persists a new FieldHealthAnalysis record in PostgreSQL.
        Associates strictly with the authenticated farmer_id.
        """
        # Validate and clean NDVI/NDRE/GNDVI
        valid_ndvi = ndvi if (ndvi is not None and -1.0 <= ndvi <= 1.0) else None
        valid_ndre = ndre if (ndre is not None and -1.0 <= ndre <= 1.0) else None
        valid_gndvi = gndvi if (gndvi is not None and -1.0 <= gndvi <= 1.0) else None

        record = FieldHealthAnalysis(
            farmer_id=farmer_id,
            field_id=field_id.strip(),
            field_name=field_name.strip() if field_name else f"Field {field_id.strip()}",
            latitude=latitude,
            longitude=longitude,
            ndvi=valid_ndvi,
            ndre=valid_ndre,
            gndvi=valid_gndvi,
            overall_status=overall_status.strip() if overall_status else None,
            health_data=health_data,
            time_series=time_series,
        )
        self.session.add(record)
        await self.session.flush()
        return record

    async def list_by_farmer(
        self,
        farmer_id: uuid.UUID,
        skip: int = 0,
        limit: int = 100,
    ) -> Tuple[Sequence[FieldHealthAnalysis], int]:
        """
        Lists all historical field health analyses for a specific farmer.
        Orders newest first (created_at DESC).
        Guarantees strict tenant isolation: never returns records belonging to other farmers.
        """
        if not farmer_id:
            return [], 0

        safe_limit = min(max(1, limit), 200)
        safe_skip = max(0, skip)

        count_stmt = select(func.count(FieldHealthAnalysis.id)).where(
            FieldHealthAnalysis.farmer_id == farmer_id
        )
        total_count = (await self.session.execute(count_stmt)).scalar() or 0

        stmt = (
            select(FieldHealthAnalysis)
            .where(FieldHealthAnalysis.farmer_id == farmer_id)
            .order_by(FieldHealthAnalysis.created_at.desc())
            .offset(safe_skip)
            .limit(safe_limit)
        )
        res = await self.session.execute(stmt)
        records = res.scalars().all()
        return records, total_count

    async def get_by_id_and_farmer(
        self,
        analysis_id: uuid.UUID,
        farmer_id: uuid.UUID,
    ) -> Optional[FieldHealthAnalysis]:
        """
        Retrieves a single analysis record by ID with strict farmer ownership verification.
        """
        if not analysis_id or not farmer_id:
            return None
        stmt = select(FieldHealthAnalysis).where(
            FieldHealthAnalysis.id == analysis_id,
            FieldHealthAnalysis.farmer_id == farmer_id,
        )
        res = await self.session.execute(stmt)
        return res.scalar_one_or_none()

    async def get_latest_analyses_per_field(
        self,
        farmer_id: uuid.UUID,
    ) -> Sequence[FieldHealthAnalysis]:
        """
        Retrieves the latest analysis record for each unique field belonging to the farmer.
        Uses PostgreSQL DISTINCT ON (field_id) to avoid duplicate field counts.
        """
        if not farmer_id:
            return []

        # DISTINCT ON (field_id) ordered by field_id, created_at DESC
        stmt = (
            select(FieldHealthAnalysis)
            .where(FieldHealthAnalysis.farmer_id == farmer_id)
            .distinct(FieldHealthAnalysis.field_id)
            .order_by(FieldHealthAnalysis.field_id, FieldHealthAnalysis.created_at.desc())
        )
        res = await self.session.execute(stmt)
        return res.scalars().all()

    async def delete_analysis(
        self,
        analysis_id: uuid.UUID,
        farmer_id: uuid.UUID,
    ) -> bool:
        """
        Deletes a specific analysis record belonging to the farmer.
        Returns True if deleted, False if not found.
        """
        if not analysis_id or not farmer_id:
            return False

        record = await self.get_by_id_and_farmer(analysis_id, farmer_id)
        if not record:
            return False

        await self.session.delete(record)
        await self.session.flush()
        return True

    async def clear_farmer_analyses(
        self,
        farmer_id: uuid.UUID,
    ) -> int:
        """
        Deletes all analysis records for the specified farmer.
        Leaves other farmers' records completely untouched.
        Returns the number of deleted records.
        """
        if not farmer_id:
            return 0

        stmt = delete(FieldHealthAnalysis).where(FieldHealthAnalysis.farmer_id == farmer_id)
        res = await self.session.execute(stmt)
        await self.session.flush()
        return res.rowcount or 0
