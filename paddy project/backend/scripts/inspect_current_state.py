import asyncio
from app.db.session import AsyncSessionLocal, close_db_engine
from app.db.models.farmer import Farmer
from app.db.models.field import Field
from app.db.models.field_health import FieldHealthAnalysis
from app.api.routes import get_fields_health_summary
from sqlalchemy import select

async def main():
    async with AsyncSessionLocal() as session:
        # Check Farmer jaya
        res = await session.execute(select(Farmer).where(Farmer.username == "jaya"))
        farmer = res.scalar_one_or_none()
        print(f"Farmer jaya: {farmer.id if farmer else None}")

        # Check analyses
        res_a = await session.execute(select(FieldHealthAnalysis).where(FieldHealthAnalysis.farmer_id == farmer.id))
        analyses = res_a.scalars().all()
        print(f"Field Health Analyses for jaya: count={len(analyses)}")
        for a in analyses:
            print(f"  Analysis: id={a.id}, field_id={a.field_id}, field_name={a.field_name}, ndvi={a.ndvi}, created_at={a.created_at}")

        # Check fields
        res_f = await session.execute(select(Field).where(Field.farmer_id == farmer.id))
        fields = res_f.scalars().all()
        print(f"Fields table for jaya: count={len(fields)}")
        for f in fields:
            print(f"  Field: id={f.id}, ext_id={f.external_field_id}, name={f.field_name}")

        # Check summary
        summary = await get_fields_health_summary(current_user=farmer, db=session)
        print("Summary output for jaya:", summary)

    await close_db_engine()

if __name__ == "__main__":
    asyncio.run(main())
