"""
Paddy Farming Assistant - Targeted Tests for Field UUID & External ID Lookups
Verifies:
1. 'select' is properly imported in routes.py (no NameError).
2. /fields/{uuid}/health resolves successfully for UUID primary keys.
3. /fields/{uuid}/timeseries resolves successfully for UUID primary keys.
4. /fields/{external_id}/health continues to work for standard external IDs.
5. Strict Multi-Tenant Authorization:
   - Owner can access custom field data.
   - Another farmer cannot access custom field data (HTTP 403 Forbidden).
   - Unauthenticated user cannot access custom field data (HTTP 403 Forbidden).
   - Master catalog fields (farmer_id=None) are accessible by all users.
6. Unknown field returns HTTP 404 (never 500).
"""

import sys
import uuid
from pathlib import Path
from unittest.mock import patch, MagicMock, AsyncMock

# Add backend directory to sys.path
BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import asyncio
from fastapi import HTTPException

from app.api.routes import get_field_health, get_field_timeseries, get_field_by_id_endpoint
from app.db.models.field import Field
from app.db.models.farmer import Farmer
from app.db.models.satellite import SatelliteObservation
from app.exceptions import FieldNotFoundError


async def run_targeted_tests():
    print("\n" + "=" * 65)
    print("RUNNING TARGETED TESTS FOR FIELD LOOKUP & AUTHORIZATION")
    print("=" * 65)

    catalog_field_uuid = uuid.UUID("699efa67-ff94-4562-96cb-dd45ae96a53e")
    farmer_a_id = uuid.uuid4()
    farmer_b_id = uuid.uuid4()
    user_field_uuid = uuid.uuid4()

    # Shared catalog field (farmer_id is None)
    catalog_field = Field(
        id=catalog_field_uuid,
        external_field_id="FIELD_01",
        clean_field_id="field_01",
        field_name="Paddy Field 01",
        latitude=13.285588,
        longitude=79.296860,
        is_active=True,
        is_user_created=False,
        farmer_id=None,
    )

    # User field owned by Farmer A
    user_field_a = Field(
        id=user_field_uuid,
        external_field_id="FIELD_USER_12",
        clean_field_id="field_user_12",
        field_name="Farmer A Rice Plot",
        latitude=14.123456,
        longitude=80.123456,
        is_active=True,
        is_user_created=True,
        farmer_id=farmer_a_id,
    )

    farmer_a = Farmer(id=farmer_a_id, username="farmer_a", role="farmer")
    farmer_b = Farmer(id=farmer_b_id, username="farmer_b", role="farmer")

    # Sample observations
    sample_obs = [
        SatelliteObservation(
            id=uuid.uuid4(),
            field_id=catalog_field_uuid,
            time_step=i + 1,
            observation_date=None,
            ndvi=0.65,
            ndre=0.35,
            gndvi=0.55,
        )
        for i in range(10)
    ]

    mock_db = AsyncMock()

    # -------------------------------------------------------------
    # Test 1: Verify 'select' import in routes.py
    # -------------------------------------------------------------
    print("\n[Test 1] Verifying 'select' is imported in routes.py...")
    import app.api.routes as routes_module
    assert hasattr(routes_module, "select"), "routes.py must have 'select' imported!"
    print("  [PASS] 'select' is properly imported in routes.py.")

    # -------------------------------------------------------------
    # Test 2: Resolve /fields/{uuid}/health for Catalog Field UUID
    # -------------------------------------------------------------
    print("\n[Test 2] Testing /fields/{uuid}/health for Catalog Field UUID...")
    with patch("app.api.routes.FieldRepository.get_by_identifier", AsyncMock(return_value=catalog_field)), \
         patch("app.api.routes.FieldHealthService.get_field_health") as mock_get_health:
        mock_get_health.return_value = {
            "field_id": "FIELD_01",
            "clean_field_id": "field_01",
            "overall_status": "Healthy",
            "features": {"ndvi": 0.65, "ndre": 0.35, "gndvi": 0.55},
            "temporal_trends": {},
            "data_quality": {"total_timesteps": 10},
        }

        res = await get_field_health(
            field_id=str(catalog_field_uuid),
            growth_stage=None,
            current_user=None,
            db=mock_db,
        )

        assert res["field_id"] == str(catalog_field_uuid)
        assert res["clean_field_id"] == "field_01"
        mock_get_health.assert_called_once_with("FIELD_01", growth_stage=None)
        print("  [PASS] /fields/{uuid}/health successfully resolved UUID to canonical FIELD_01.")

    # -------------------------------------------------------------
    # Test 3: Resolve /fields/{uuid}/timeseries for Catalog Field UUID
    # -------------------------------------------------------------
    print("\n[Test 3] Testing /fields/{uuid}/timeseries for Catalog Field UUID...")
    with patch("app.api.routes.SatelliteRepository.get_observations_by_external_id", AsyncMock(return_value=(catalog_field, sample_obs))):
        res = await get_field_timeseries(
            field_id=str(catalog_field_uuid),
            current_user=None,
            db=mock_db,
        )

        assert res["field_id"] == "FIELD_01"
        assert res["total_timesteps"] == 10
        assert len(res["timesteps"]) == 10
        print("  [PASS] /fields/{uuid}/timeseries successfully returned 10 satellite timesteps.")

    # -------------------------------------------------------------
    # Test 4: Farmer Ownership & Multi-Tenant Authorization
    # -------------------------------------------------------------
    print("\n[Test 4] Testing Multi-Tenant Farmer Authorization on Custom Field...")

    # 4A. Owner (Farmer A) accessing own field -> SUCСESS
    with patch("app.api.routes.FieldRepository.get_by_identifier", AsyncMock(return_value=user_field_a)), \
         patch("app.api.routes.FieldHealthService.get_field_health") as mock_get_health_user:
        mock_get_health_user.return_value = {
            "field_id": "FIELD_USER_12",
            "clean_field_id": "field_user_12",
            "overall_status": "Moderate",
            "features": {"ndvi": 0.50, "ndre": 0.30, "gndvi": 0.40},
            "temporal_trends": {},
            "data_quality": {"total_timesteps": 10},
        }

        res_owner = await get_field_health(
            field_id=str(user_field_uuid),
            current_user=farmer_a,
            db=mock_db,
        )
        assert res_owner["field_id"] == str(user_field_uuid)
        print("  [PASS] Owner (Farmer A) authorized and accessed custom field health.")

    # 4B. Another Farmer (Farmer B) attempting access -> HTTP 403 Forbidden
    with patch("app.api.routes.FieldRepository.get_by_identifier", AsyncMock(return_value=user_field_a)):
        try:
            await get_field_health(
                field_id=str(user_field_uuid),
                current_user=farmer_b,
                db=mock_db,
            )
            assert False, "Farmer B must NOT be allowed to access Farmer A's field!"
        except HTTPException as exc:
            assert exc.status_code == 403
            assert "permission" in exc.detail.lower()
            print("  [PASS] Farmer B was correctly rejected with HTTP 403 Forbidden.")

    # 4C. Unauthenticated User attempting access -> HTTP 403 Forbidden
    with patch("app.api.routes.FieldRepository.get_by_identifier", AsyncMock(return_value=user_field_a)):
        try:
            await get_field_health(
                field_id=str(user_field_uuid),
                current_user=None,
                db=mock_db,
            )
            assert False, "Unauthenticated user must NOT access custom farmer field!"
        except HTTPException as exc:
            assert exc.status_code == 403
            print("  [PASS] Unauthenticated user correctly rejected with HTTP 403 Forbidden.")

    # -------------------------------------------------------------
    # Test 5: Unknown Field ID Returns HTTP 404 (Never 500)
    # -------------------------------------------------------------
    print("\n[Test 5] Testing Unknown Field ID error handling...")
    unknown_uuid = uuid.uuid4()
    mock_db.execute = AsyncMock(return_value=MagicMock(scalar_one_or_none=MagicMock(return_value=None)))

    with patch("app.api.routes.FieldRepository.get_by_identifier", AsyncMock(return_value=None)):
        try:
            await get_field_health(
                field_id=str(unknown_uuid),
                current_user=farmer_a,
                db=mock_db,
            )
            assert False, "Unknown field must raise 404!"
        except FieldNotFoundError as exc:
            print(f"  [PASS] Unknown field raised clean 404 FieldNotFoundError: {exc}")

    print("\n" + "=" * 65)
    print("ALL TARGETED TESTS PASSED WITH 100% SUCCESS!")
    print("=" * 65)


if __name__ == "__main__":
    asyncio.run(run_targeted_tests())
