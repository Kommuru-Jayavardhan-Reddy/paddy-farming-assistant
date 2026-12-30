"""
Paddy Farming Assistant - End-to-End Prediction Route SMS Integration Tests
Verifies /predict behavior:
1. Authenticated farmer with valid E.164 mobile and consent -> BackgroundTask enqueued.
2. Authenticated farmer with consent=False -> BackgroundTask NOT enqueued.
3. Authenticated farmer with invalid mobile -> BackgroundTask NOT enqueued.
4. Unauthenticated request -> BackgroundTask NOT enqueued.
5. BackgroundTask failure does not affect prediction response (HTTP 200 returned).
"""

import sys
import os
import io
import uuid
from pathlib import Path
from unittest.mock import patch, MagicMock, AsyncMock

# Add backend directory to sys.path
BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import asyncio
from PIL import Image
from fastapi import BackgroundTasks, UploadFile

from app.api.routes import predict_disease
from app.db.models.farmer import Farmer
from app.services.sms_service import sms_service


def create_sample_leaf_image() -> bytes:
    """Generates an in-memory 224x224 RGB image for testing prediction routes."""
    img = Image.new("RGB", (224, 224), color=(34, 139, 34))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


async def run_route_tests():
    print("\n" + "=" * 65)
    print("RUNNING PREDICTION ROUTE SMS INTEGRATION TESTS")
    print("=" * 65)

    img_bytes = create_sample_leaf_image()

    mock_db = AsyncMock()
    mock_db.commit = AsyncMock()
    mock_db.rollback = AsyncMock()

    mock_pred_record = MagicMock()
    mock_pred_record.id = uuid.uuid4()

    mock_pred_repo = MagicMock()
    mock_pred_repo.create_prediction = AsyncMock(return_value=mock_pred_record)

    # -------------------------------------------------------------
    # Scenario 1: Authenticated Farmer + Valid Mobile + Consent=True
    # -------------------------------------------------------------
    print("\n[Scenario 1] Authenticated Farmer + Valid E.164 + Consent=True...")
    farmer_authed = Farmer(
        id=uuid.uuid4(),
        username="farmer_ravi",
        normalized_mobile="+919381602129",
        full_name="Ravi Kumar",
        role="farmer",
    )

    bg_tasks = BackgroundTasks()
    file_upload = UploadFile(filename="leaf.jpg", file=io.BytesIO(img_bytes))

    with patch("app.api.routes.PredictionRepository", return_value=mock_pred_repo), \
         patch("app.api.routes.PredictionService.predict", return_value={
             "status": "success",
             "disease": "blast",
             "confidence": 0.945,
             "predicted_index": 3,
             "is_healthy": False,
             "top3": [{"disease": "blast", "probability": 0.945, "index": 3}]
         }):
        res = await predict_disease(
            background_tasks=bg_tasks,
            file=file_upload,
            latitude=None,
            longitude=None,
            field_id=None,
            question=None,
            language="en",
            sms_consent=True,
            current_user=farmer_authed,
            db=mock_db,
        )

        assert res["disease"] == "blast"
        assert res["prediction_id"] == str(mock_pred_record.id)
        # Verify task enqueued in background_tasks
        assert len(bg_tasks.tasks) == 1, f"Expected 1 background task, found {len(bg_tasks.tasks)}"
        task = bg_tasks.tasks[0]
        assert task.func == sms_service.send_prediction_notification
        assert task.args[0] == "+919381602129"
        assert task.args[1] == "blast"
        print("  [PASS] Prediction succeeded (HTTP 200) and SMS notification enqueued in BackgroundTasks.")

    # -------------------------------------------------------------
    # Scenario 2: Authenticated Farmer + Consent=False (Unchecked)
    # -------------------------------------------------------------
    print("\n[Scenario 2] Authenticated Farmer + Consent=False (Unchecked)...")
    bg_tasks_no_consent = BackgroundTasks()
    file_upload2 = UploadFile(filename="leaf.jpg", file=io.BytesIO(img_bytes))

    with patch("app.api.routes.PredictionRepository", return_value=mock_pred_repo), \
         patch("app.api.routes.PredictionService.predict", return_value={
             "status": "success",
             "disease": "brown_spot",
             "confidence": 0.88,
             "predicted_index": 4,
             "is_healthy": False,
             "top3": [{"disease": "brown_spot", "probability": 0.88, "index": 4}]
         }):
        res = await predict_disease(
            background_tasks=bg_tasks_no_consent,
            file=file_upload2,
            latitude=None,
            longitude=None,
            field_id=None,
            question=None,
            language="en",
            sms_consent=False,
            current_user=farmer_authed,
            db=mock_db,
        )

        assert res["disease"] == "brown_spot"
        assert len(bg_tasks_no_consent.tasks) == 0, "SMS task must NOT be enqueued when consent=False"
        print("  [PASS] Prediction succeeded and SMS was safely skipped because consent=False.")

    # -------------------------------------------------------------
    # Scenario 3: Unauthenticated Request (current_user=None)
    # -------------------------------------------------------------
    print("\n[Scenario 3] Unauthenticated Request (current_user=None)...")
    bg_tasks_unauth = BackgroundTasks()
    file_upload3 = UploadFile(filename="leaf.jpg", file=io.BytesIO(img_bytes))

    with patch("app.api.routes.PredictionRepository", return_value=mock_pred_repo), \
         patch("app.api.routes.PredictionService.predict", return_value={
             "status": "success",
             "disease": "normal",
             "confidence": 0.99,
             "predicted_index": 10,
             "is_healthy": True,
             "top3": [{"disease": "normal", "probability": 0.99, "index": 10}]
         }):
        res = await predict_disease(
            background_tasks=bg_tasks_unauth,
            file=file_upload3,
            latitude=None,
            longitude=None,
            field_id=None,
            question=None,
            language="en",
            sms_consent=True,
            current_user=None,
            db=mock_db,
        )

        assert res["disease"] == "normal"
        assert len(bg_tasks_unauth.tasks) == 0, "SMS task must NOT be enqueued for unauthenticated requests"
        print("  [PASS] Unauthenticated prediction succeeded and SMS was safely skipped.")

    # -------------------------------------------------------------
    # Scenario 4: Authenticated Farmer with Invalid/Dummy Mobile
    # -------------------------------------------------------------
    print("\n[Scenario 4] Authenticated Farmer + Invalid/Dummy Mobile Number...")
    farmer_dummy_phone = Farmer(
        id=uuid.uuid4(),
        username="farmer_dummy",
        normalized_mobile="+910000000000",  # Dummy
        role="farmer",
    )
    bg_tasks_dummy = BackgroundTasks()
    file_upload4 = UploadFile(filename="leaf.jpg", file=io.BytesIO(img_bytes))

    with patch("app.api.routes.PredictionRepository", return_value=mock_pred_repo), \
         patch("app.api.routes.PredictionService.predict", return_value={
             "status": "success",
             "disease": "sheath_blight",
             "confidence": 0.85,
             "predicted_index": 11,
             "is_healthy": False,
             "top3": []
         }):
        res = await predict_disease(
            background_tasks=bg_tasks_dummy,
            file=file_upload4,
            latitude=None,
            longitude=None,
            field_id=None,
            question=None,
            language="en",
            sms_consent=True,
            current_user=farmer_dummy_phone,
            db=mock_db,
        )

        assert res["disease"] == "sheath_blight"
        assert len(bg_tasks_dummy.tasks) == 0, "SMS task must NOT be enqueued for dummy phone numbers"
        print("  [PASS] Dummy phone number rejected and prediction succeeded normally.")

    # -------------------------------------------------------------
    # Scenario 5: SMS Failure Isolation (Timeout / 500 in worker)
    # -------------------------------------------------------------
    print("\n[Scenario 5] SMS Failure Isolation during worker execution...")
    # Simulate executing the enqueued background task with a network error
    with patch("requests.post", side_effect=Exception("Gateway Network Flap")):
        try:
            # Must not throw exception
            sms_service.send_prediction_notification("+919381602129", "tungro", 0.91)
            print("  [PASS] Background task trapped network failure cleanly without crashing.")
        except Exception as exc:
            assert False, f"Background task leaked unhandled exception: {exc}"

    print("\n" + "=" * 65)
    print("ALL 5 ROUTE INTEGRATION SCENARIOS PASSED WITH 100% SUCCESS!")
    print("=" * 65)


if __name__ == "__main__":
    asyncio.run(run_route_tests())
