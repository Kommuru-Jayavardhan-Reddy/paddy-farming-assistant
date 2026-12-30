"""
Paddy Farming Assistant - Field Health Analysis & Crop Health Summary Synchronization
Comprehensive Verification Suite (Tests 1-7)
"""

import asyncio
import uuid
from typing import Dict, Any
from sqlalchemy import select, text
from fastapi import HTTPException

from app.db.session import AsyncSessionLocal, close_db_engine
from app.db.models.farmer import Farmer
from app.db.models.field_health import FieldHealthAnalysis
from app.db.repositories.field_health_repository import FieldHealthRepository
from app.db.repositories.field_repository import FieldRepository
from app.schemas.field_health import FieldAnalysisCreateRequest, FieldHealthSummaryResponse
from app.api.routes import (
    get_fields_health_summary,
    save_field_analysis,
    get_field_analysis_history,
    delete_field_analysis,
    clear_field_analysis_history,
)
from app.core.security import create_access_token, decode_access_token
from app.core.dependencies import get_current_user
from fastapi.security import HTTPAuthorizationCredentials


async def fetch_summary(current_user, db) -> FieldHealthSummaryResponse:
    raw = await get_fields_health_summary(current_user=current_user, db=db)
    if isinstance(raw, dict):
        return FieldHealthSummaryResponse(**raw)
    return raw


async def run_all_tests():
    print("=" * 80)
    print("STARTING COMPREHENSIVE FIELD HEALTH SYNCHRONIZATION TEST SUITE")
    print("=" * 80)

    results: Dict[str, Dict[str, Any]] = {}

    async with AsyncSessionLocal() as db:
        # ----------------------------------------------------------------------
        # SETUP: Resolve Farmer A (jaya) and Farmer B
        # ----------------------------------------------------------------------
        stmt_a = select(Farmer).where(Farmer.username == "jaya")
        res_a = await db.execute(stmt_a)
        farmer_a = res_a.scalar_one_or_none()
        assert farmer_a is not None, "Farmer A (jaya) must exist in database"
        print(f"[SETUP] Farmer A: id={farmer_a.id}, username={farmer_a.username}")

        stmt_b = select(Farmer).where(Farmer.username == "farmer_b_sync_test")
        res_b = await db.execute(stmt_b)
        farmer_b = res_b.scalar_one_or_none()
        if not farmer_b:
            farmer_b = Farmer(
                username="farmer_b_sync_test",
                full_name="Farmer B Sync Test",
                mobile_number="9876543999",
                password_hash="$argon2id$v=19$m=65536,t=3,p=4$dummyhashdummyhashdummyhash$dummyhashdummyhash",
                role="farmer",
                is_active=True,
            )
            db.add(farmer_b)
            await db.commit()
            await db.refresh(farmer_b)
        print(f"[SETUP] Farmer B: id={farmer_b.id}, username={farmer_b.username}")

        # Tokens
        token_a = create_access_token({"sub": str(farmer_a.id), "username": farmer_a.username, "role": farmer_a.role})
        token_b = create_access_token({"sub": str(farmer_b.id), "username": farmer_b.username, "role": farmer_b.role})
        assert decode_access_token(token_a)["sub"] == str(farmer_a.id)
        assert decode_access_token(token_b)["sub"] == str(farmer_b.id)
        print("[SETUP] JWT Access Tokens generated and verified successfully.")

        # Clean slate for test setup
        repo = FieldHealthRepository(db)
        await repo.clear_farmer_analyses(farmer_a.id)
        await repo.clear_farmer_analyses(farmer_b.id)
        await db.commit()

        # ======================================================================
        # TEST 1: Moderate Stress (NDVI = 0.44)
        # ======================================================================
        print("\n--- TEST 1: Moderate Stress (NDVI = 0.44) ---")
        try:
            req1 = FieldAnalysisCreateRequest(
                field_id="FIELD_02",
                field_name="Paddy Field 02",
                latitude=13.4296,
                longitude=79.5814,
                ndvi=0.44,
                ndre=0.23,
                gndvi=0.34,
                overall_status="Moderate Stress",
                health_data={
                    "field_id": "FIELD_02",
                    "latest_indices": {"ndvi": 0.44, "ndre": 0.23, "gndvi": 0.34},
                    "overall_health": {"condition": "Moderate Stress", "canopy_vigor": "Moderate"},
                },
            )
            saved1 = await save_field_analysis(payload=req1, current_user=farmer_a, db=db)
            assert saved1.ndvi == 0.44
            assert saved1.field_id == "FIELD_02"

            summary1 = await fetch_summary(current_user=farmer_a, db=db)
            print(f"Summary: total={summary1.total_fields}, healthy={summary1.healthy_count}, attention={summary1.needs_attention_count}, risk={summary1.high_risk_count}, mean_ndvi={summary1.mean_ndvi}")

            assert summary1.total_fields == 1, f"Expected 1 field, got {summary1.total_fields}"
            assert summary1.healthy_count == 0, f"Expected 0 healthy, got {summary1.healthy_count}"
            assert summary1.needs_attention_count == 1, f"Expected 1 attention, got {summary1.needs_attention_count}"
            assert summary1.high_risk_count == 0, f"Expected 0 high risk, got {summary1.high_risk_count}"
            assert summary1.needs_attention_pct == 100.0
            assert summary1.mean_ndvi == 0.44

            results["Test 1: Moderate Stress"] = {
                "status": "PASS",
                "details": f"Field 02 (NDVI 0.44) classified correctly: Healthy=0, Needs Attention=1, High Risk=0 (100% Attention, Mean NDVI=0.44)",
            }
            print(">>> TEST 1: PASS")
        except Exception as e:
            results["Test 1: Moderate Stress"] = {"status": "FAIL", "error": str(e)}
            print(f">>> TEST 1: FAIL - {e}")

        # ======================================================================
        # TEST 2: Healthy Field (NDVI = 0.70)
        # ======================================================================
        print("\n--- TEST 2: Healthy Field (NDVI = 0.70) ---")
        try:
            req2 = FieldAnalysisCreateRequest(
                field_id="FIELD_HEALTHY_01",
                field_name="Paddy Field Green",
                latitude=13.4300,
                longitude=79.5800,
                ndvi=0.70,
                ndre=0.45,
                gndvi=0.60,
                overall_status="Healthy",
                health_data={
                    "field_id": "FIELD_HEALTHY_01",
                    "latest_indices": {"ndvi": 0.70, "ndre": 0.45, "gndvi": 0.60},
                    "overall_health": {"condition": "Healthy", "canopy_vigor": "High"},
                },
            )
            saved2 = await save_field_analysis(payload=req2, current_user=farmer_a, db=db)
            assert saved2.ndvi == 0.70

            summary2 = await fetch_summary(current_user=farmer_a, db=db)
            print(f"Summary: total={summary2.total_fields}, healthy={summary2.healthy_count}, attention={summary2.needs_attention_count}, risk={summary2.high_risk_count}, mean_ndvi={summary2.mean_ndvi}")

            assert summary2.total_fields == 2, f"Expected 2 fields, got {summary2.total_fields}"
            assert summary2.healthy_count == 1, f"Expected 1 healthy, got {summary2.healthy_count}"
            assert summary2.needs_attention_count == 1, f"Expected 1 attention, got {summary2.needs_attention_count}"
            assert summary2.high_risk_count == 0, f"Expected 0 high risk, got {summary2.high_risk_count}"
            assert summary2.healthy_pct == 50.0
            assert summary2.needs_attention_pct == 50.0
            assert summary2.mean_ndvi == 0.57

            results["Test 2: Healthy Field"] = {
                "status": "PASS",
                "details": f"Added Field Green (NDVI 0.70): Healthy=1, Needs Attention=1, High Risk=0 (50% Healthy, 50% Attention, Mean NDVI=0.57)",
            }
            print(">>> TEST 2: PASS")
        except Exception as e:
            results["Test 2: Healthy Field"] = {"status": "FAIL", "error": str(e)}
            print(f">>> TEST 2: FAIL - {e}")

        # ======================================================================
        # TEST 3: High-Risk Field (NDVI = 0.20)
        # ======================================================================
        print("\n--- TEST 3: High-Risk Field (NDVI = 0.20) ---")
        try:
            req3 = FieldAnalysisCreateRequest(
                field_id="FIELD_RISK_01",
                field_name="Paddy Field Stressed",
                latitude=13.4400,
                longitude=79.5900,
                ndvi=0.20,
                ndre=0.15,
                gndvi=0.18,
                overall_status="Vegetative Stress",
                health_data={
                    "field_id": "FIELD_RISK_01",
                    "latest_indices": {"ndvi": 0.20, "ndre": 0.15, "gndvi": 0.18},
                    "overall_health": {"condition": "Severe Stress", "canopy_vigor": "Low"},
                },
            )
            saved3 = await save_field_analysis(payload=req3, current_user=farmer_a, db=db)
            assert saved3.ndvi == 0.20

            summary3 = await fetch_summary(current_user=farmer_a, db=db)
            print(f"Summary: total={summary3.total_fields}, healthy={summary3.healthy_count}, attention={summary3.needs_attention_count}, risk={summary3.high_risk_count}, mean_ndvi={summary3.mean_ndvi}")

            assert summary3.total_fields == 3, f"Expected 3 fields, got {summary3.total_fields}"
            assert summary3.healthy_count == 1, f"Expected 1 healthy, got {summary3.healthy_count}"
            assert summary3.needs_attention_count == 1, f"Expected 1 attention, got {summary3.needs_attention_count}"
            assert summary3.high_risk_count == 1, f"Expected 1 high risk, got {summary3.high_risk_count}"
            assert summary3.healthy_pct == 33.3
            assert summary3.needs_attention_pct == 33.3
            assert summary3.high_risk_pct == 33.3
            assert summary3.mean_ndvi == round((0.44 + 0.70 + 0.20) / 3, 4)

            results["Test 3: High-Risk Field"] = {
                "status": "PASS",
                "details": f"Added Field Stressed (NDVI 0.20): Healthy=1, Needs Attention=1, High Risk=1 (33.3% across each category, Mean NDVI=0.4467)",
            }
            print(">>> TEST 3: PASS")
        except Exception as e:
            results["Test 3: High-Risk Field"] = {"status": "FAIL", "error": str(e)}
            print(f">>> TEST 3: FAIL - {e}")

        # ======================================================================
        # TEST 4: Duplicate Analysis (Deduplication & Latest Precedence)
        # ======================================================================
        print("\n--- TEST 4: Duplicate Analysis (Deduplication) ---")
        try:
            # Re-analyze FIELD_02 with a newer timestamp and new NDVI 0.65
            req4 = FieldAnalysisCreateRequest(
                field_id="FIELD_02",
                field_name="Paddy Field 02",
                latitude=13.4296,
                longitude=79.5814,
                ndvi=0.65,
                ndre=0.38,
                gndvi=0.52,
                overall_status="Healthy",
                health_data={
                    "field_id": "FIELD_02",
                    "latest_indices": {"ndvi": 0.65, "ndre": 0.38, "gndvi": 0.52},
                    "overall_health": {"condition": "Healthy", "canopy_vigor": "High"},
                },
            )
            saved4 = await save_field_analysis(payload=req4, current_user=farmer_a, db=db)
            assert saved4.ndvi == 0.65

            # Total analyses in history should be 4
            hist = await get_field_analysis_history(skip=0, limit=50, current_user=farmer_a, db=db)
            assert hist.total_analyses == 4, f"Expected 4 history records, got {hist.total_analyses}"

            # But health summary must deduplicate by field_id! Total unique fields = 3
            summary4 = await fetch_summary(current_user=farmer_a, db=db)
            print(f"Summary: total={summary4.total_fields}, healthy={summary4.healthy_count}, attention={summary4.needs_attention_count}, risk={summary4.high_risk_count}, mean_ndvi={summary4.mean_ndvi}")

            assert summary4.total_fields == 3, f"Expected 3 unique fields, got {summary4.total_fields}"
            assert summary4.healthy_count == 2, f"Expected 2 healthy (FIELD_HEALTHY_01 + updated FIELD_02), got {summary4.healthy_count}"
            assert summary4.needs_attention_count == 0, f"Expected 0 attention, got {summary4.needs_attention_count}"
            assert summary4.high_risk_count == 1, f"Expected 1 high risk, got {summary4.high_risk_count}"

            # Now delete this latest temporary test analysis to restore FIELD_02 back to 0.44
            await delete_field_analysis(analysis_id=saved4.id, current_user=farmer_a, db=db)

            summary4_restored = await fetch_summary(current_user=farmer_a, db=db)
            assert summary4_restored.total_fields == 3
            assert summary4_restored.healthy_count == 1
            assert summary4_restored.needs_attention_count == 1
            assert summary4_restored.high_risk_count == 1

            results["Test 4: Duplicate Analysis"] = {
                "status": "PASS",
                "details": "Re-analyzing FIELD_02 (4 history records) correctly preserved exactly 3 unique fields. Latest NDVI (0.65) superseded previous NDVI (0.44) without double counting.",
            }
            print(">>> TEST 4: PASS")
        except Exception as e:
            results["Test 4: Duplicate Analysis"] = {"status": "FAIL", "error": str(e)}
            print(f">>> TEST 4: FAIL - {e}")

        # ======================================================================
        # TEST 5: Farmer Isolation & Security Enforcement
        # ======================================================================
        print("\n--- TEST 5: Farmer Isolation & Security Enforcement ---")
        try:
            # 1. Farmer B queries summary: should have 0 fields
            summary_b = await fetch_summary(current_user=farmer_b, db=db)
            print(f"Farmer B Summary: total={summary_b.total_fields}, healthy={summary_b.healthy_count}, attention={summary_b.needs_attention_count}, risk={summary_b.high_risk_count}")
            assert summary_b.total_fields == 0
            assert summary_b.healthy_count == 0
            assert summary_b.needs_attention_count == 0
            assert summary_b.high_risk_count == 0

            # 2. Farmer B queries analysis history: should have 0 records
            hist_b = await get_field_analysis_history(skip=0, limit=50, current_user=farmer_b, db=db)
            assert hist_b.total_analyses == 0
            assert len(hist_b.analyses) == 0

            # 3. Farmer B attempts to delete Farmer A's analysis record
            del_blocked = False
            try:
                await delete_field_analysis(analysis_id=saved1.id, current_user=farmer_b, db=db)
            except HTTPException as http_exc:
                if http_exc.status_code == 404:
                    del_blocked = True
            assert del_blocked, "Farmer B MUST be forbidden from deleting Farmer A's records (HTTP 404)"

            # 4. Verify Farmer A's record was NOT deleted
            repo = FieldHealthRepository(db)
            rec_check = await repo.get_by_id_and_farmer(uuid.UUID(saved1.id), farmer_a.id)
            assert rec_check is not None, "Farmer A's record must still exist"

            # 5. Unauthenticated call returns empty summary
            summary_unauth = await fetch_summary(current_user=None, db=db)
            assert summary_unauth.total_fields == 0

            results["Test 5: Farmer Isolation"] = {
                "status": "PASS",
                "details": "Strict isolation verified: Farmer B summary is 0, history is 0. Cross-tenant deletion attempt rejected with HTTP 404. Unauthenticated calls return 0 fields.",
            }
            print(">>> TEST 5: PASS")
        except Exception as e:
            results["Test 5: Farmer Isolation"] = {"status": "FAIL", "error": str(e)}
            print(f">>> TEST 5: FAIL - {e}")

        # ======================================================================
        # TEST 6: Persistence Across Sessions & Refreshes
        # ======================================================================
        print("\n--- TEST 6: Persistence Across Sessions & Refreshes ---")
        try:
            # Commit and close current session to simulate logout / disconnect
            await db.commit()

            # Open a completely fresh database session to simulate browser reload / re-login
            async with AsyncSessionLocal() as fresh_db:
                # Re-fetch Farmer A by ID
                farmer_a_fresh = await fresh_db.get(Farmer, farmer_a.id)
                summary_fresh = await fetch_summary(current_user=farmer_a_fresh, db=fresh_db)
                hist_fresh = await get_field_analysis_history(skip=0, limit=50, current_user=farmer_a_fresh, db=fresh_db)

                print(f"Fresh Session Summary: total={summary_fresh.total_fields}, healthy={summary_fresh.healthy_count}, attention={summary_fresh.needs_attention_count}, risk={summary_fresh.high_risk_count}")
                print(f"Fresh Session History Records: {hist_fresh.total_analyses}")

                assert summary_fresh.total_fields == 3
                assert summary_fresh.healthy_count == 1
                assert summary_fresh.needs_attention_count == 1
                assert summary_fresh.high_risk_count == 1
                assert hist_fresh.total_analyses == 3

            results["Test 6: Persistence"] = {
                "status": "PASS",
                "details": "Full persistence verified: After closing session and opening a fresh connection, all 3 field records and aggregate summary counts (Healthy=1, Attention=1, Risk=1) remained intact in PostgreSQL.",
            }
            print(">>> TEST 6: PASS")
        except Exception as e:
            results["Test 6: Persistence"] = {"status": "FAIL", "error": str(e)}
            print(f">>> TEST 6: FAIL - {e}")

        # ======================================================================
        # TEST 7: Legacy Data Exclusion & Data Validation Rules
        # ======================================================================
        print("\n--- TEST 7: Legacy Data Exclusion & Data Validation ---")
        try:
            # 1. Count master catalog fields where farmer_id is NULL
            raw_res = await db.execute(text("SELECT count(*) FROM fields WHERE farmer_id IS NULL"))
            unassigned_count = raw_res.scalar() or 0
            print(f"Database unassigned / master catalog fields: {unassigned_count}")
            assert unassigned_count > 0, "Expected master catalog fields in database"

            # 2. Check Farmer B summary again: still 0 despite 58 master catalog fields in DB!
            summary_b_check = await fetch_summary(current_user=farmer_b, db=db)
            assert summary_b_check.total_fields == 0, f"Expected 0 for Farmer B, got {summary_b_check.total_fields}"

            # 3. Test Invalid NDVI Validation:
            # Out of bounds (> 1.0 or < -1.0)
            req_invalid = FieldAnalysisCreateRequest(
                field_id="FIELD_INVALID_NDVI",
                field_name="Paddy Field Sensor Glitch",
                latitude=13.4500,
                longitude=79.5900,
                ndvi=2.5,  # Invalid out of bounds!
                ndre=0.2,
                gndvi=0.3,
                overall_status="Glitch",
            )
            saved_invalid = await save_field_analysis(payload=req_invalid, current_user=farmer_b, db=db)
            # The repository sanitizes out-of-range NDVI to None
            assert saved_invalid.ndvi is None, f"Expected invalid NDVI to be sanitized to None, got {saved_invalid.ndvi}"

            # And Farmer B summary must NOT classify the field because NDVI is None!
            summary_b_invalid = await fetch_summary(current_user=farmer_b, db=db)
            assert summary_b_invalid.total_fields == 0, "Fields with invalid/null NDVI must be excluded from health counts"

            # Clean up test invalid record
            await delete_field_analysis(analysis_id=saved_invalid.id, current_user=farmer_b, db=db)

            results["Test 7: Legacy Data Exclusion"] = {
                "status": "PASS",
                "details": f"Zero leakage of {unassigned_count} unassigned catalog fields. Invalid/out-of-range NDVI (2.5) correctly rejected and excluded from field health counts.",
            }
            print(">>> TEST 7: PASS")
        except Exception as e:
            results["Test 7: Legacy Data Exclusion"] = {"status": "FAIL", "error": str(e)}
            print(f">>> TEST 7: FAIL - {e}")

        # ----------------------------------------------------------------------
        # FINAL STATE RECONCILIATION FOR JAYA (User Request baseline)
        # Ensure jaya has exactly Paddy Field 02 (NDVI 0.44) so the live app matches:
        # Healthy: 0, Needs Attention: 1, High Risk: 0
        # ----------------------------------------------------------------------
        print("\n--- Final State Reconciliation for Farmer jaya ---")
        await repo.clear_farmer_analyses(farmer_a.id)
        final_req = FieldAnalysisCreateRequest(
            field_id="FIELD_02",
            field_name="Paddy Field 02",
            latitude=13.4296,
            longitude=79.5814,
            ndvi=0.44,
            ndre=0.23,
            gndvi=0.34,
            overall_status="Moderate Stress",
            health_data={
                "field_id": "FIELD_02",
                "clean_field_id": "FIELD_02",
                "coordinates": {"latitude": 13.4296, "longitude": 79.5814},
                "latest_indices": {"ndvi": 0.44, "ndre": 0.23, "gndvi": 0.34},
                "overall_health": {
                    "status": "Moderate Stress",
                    "condition": "Moderate Stress",
                    "canopy_vigor": "Moderate",
                },
            },
        )
        final_record = await save_field_analysis(payload=final_req, current_user=farmer_a, db=db)
        await db.commit()

        final_summary = await fetch_summary(current_user=farmer_a, db=db)
        print("Final Active State for jaya:")
        print(f"Total Fields: {final_summary.total_fields}")
        print(f"Healthy: {final_summary.healthy_count} Fields ({final_summary.healthy_pct}%)")
        print(f"Needs Attention: {final_summary.needs_attention_count} Fields ({final_summary.needs_attention_pct}%)")
        print(f"High Risk: {final_summary.high_risk_count} Fields ({final_summary.high_risk_pct}%)")
        print(f"Mean NDVI: {final_summary.mean_ndvi}")

        assert final_summary.healthy_count == 0
        assert final_summary.needs_attention_count == 1
        assert final_summary.high_risk_count == 0

    await close_db_engine()

    print("\n" + "=" * 80)
    print("TEST SUITE SUMMARY:")
    for test_name, res in results.items():
        print(f"[{res['status']}] {test_name}: {res.get('details') or res.get('error')}")
    print("=" * 80)

    all_passed = all(r["status"] == "PASS" for r in results.values())
    return all_passed


if __name__ == "__main__":
    success = asyncio.run(run_all_tests())
    if not success:
        exit(1)
