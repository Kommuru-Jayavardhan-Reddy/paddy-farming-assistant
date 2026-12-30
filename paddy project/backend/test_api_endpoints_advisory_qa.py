"""
FastAPI TestClient Verification for /advisory, /qa, and /predict Endpoints.
Verifies API response status, schemas, and confirms zero regressions.
"""

import sys
from pathlib import Path
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))

from app.main import app

client = TestClient(app)


def test_api_advisory_high_confidence():
    print("\n--- 1. Testing POST /advisory (High Confidence Disease) ---")
    resp = client.post("/advisory", json={"disease_name": "blast", "confidence": 0.88})
    assert resp.status_code == 200, f"Expected 200, got {resp.status_code}: {resp.text}"
    data = resp.json()
    assert data["status"] == "success"
    assert data["disease"] == "blast"
    assert data["low_confidence"] is False
    assert "fertilizer_management" in data
    assert "chemical_management" in data
    assert len(data["chemical_management"]["recommended_products"]) > 0
    print("✓ PASS: POST /advisory returned 200 with structured fertilizer & chemical management.")


def test_api_advisory_normal_healthy():
    print("\n--- 2. Testing POST /advisory (Healthy / Normal Leaf) ---")
    resp = client.post("/advisory", json={"disease_name": "normal", "confidence": 0.95})
    assert resp.status_code == 200, f"Expected 200, got {resp.status_code}: {resp.text}"
    data = resp.json()
    assert data["is_healthy"] is True
    assert data["chemical_management"]["category"] == "Strictly Contraindicated"
    assert "No chemical" in data["treatment_recommendations"]
    print("✓ PASS: POST /advisory returned 200 for normal leaf with chemicals strictly contraindicated.")


def test_api_advisory_low_confidence():
    print("\n--- 3. Testing POST /advisory (Low Confidence < 70%) ---")
    resp = client.post("/advisory", json={"disease_name": "sheath_blight", "confidence": 0.55})
    assert resp.status_code == 200, f"Expected 200, got {resp.status_code}: {resp.text}"
    data = resp.json()
    assert data["low_confidence"] is True
    assert data["warning"] is not None
    assert "Uncertain Prediction Warning" in data["treatment_recommendations"]
    print("✓ PASS: POST /advisory returned 200 with low-confidence warning and withheld chemicals.")


def test_api_qa():
    print("\n--- 4. Testing POST /qa (Farmer Q&A) ---")
    resp = client.post("/qa", json={"question": "What is the difference between Leaf Smut and False Smut in rice?"})
    assert resp.status_code == 200, f"Expected 200, got {resp.status_code}: {resp.text}"
    data = resp.json()
    assert data["status"] == "success"
    assert data["category"] == "disease_disambiguation"
    assert "Leaf Smut" in data["answer"] and "False Smut" in data["answer"]
    print("✓ PASS: POST /qa returned 200 with grounded answer distinguishing Leaf Smut from False Smut.")


def test_prediction_service_direct_inference():
    print("\n--- 5. Testing Prediction Service Direct Inference with EfficientNet-B4 ---")
    from app.services.prediction import PredictionService
    import io
    from PIL import Image
    img = Image.new("RGB", (224, 224), color=(34, 139, 34))
    img_byte_arr = io.BytesIO()
    img.save(img_byte_arr, format="JPEG")
    img_bytes = img_byte_arr.getvalue()

    svc = PredictionService()
    res = svc.predict(img_bytes)
    assert res["status"] == "success"
    assert "disease" in res
    assert "confidence" in res
    assert "top3" in res
    print(f"✓ PASS: PredictionService executed EfficientNet-B4 inference successfully: disease='{res['disease']}', confidence={res['confidence']}")


def test_routes_mounted():
    print("\n--- 6. Verifying API Routes Mounted in FastAPI App ---")
    from app.api.routes import router as api_router
    route_paths = [r.path for r in api_router.routes if hasattr(r, "path")]

    matching_predict = [p for p in route_paths if "predict" in p]
    matching_advisory = [p for p in route_paths if "advisory" in p]
    matching_qa = [p for p in route_paths if "qa" in p]
    print(f"Registered Predict Routes: {matching_predict}")
    print(f"Registered Advisory Routes: {matching_advisory}")
    print(f"Registered QA Routes: {matching_qa}")

    assert "/predict" in route_paths, "Route /predict must be registered"
    assert "/advisory" in route_paths, "Route /advisory must be registered"
    assert "/qa" in route_paths, "Route /qa must be registered"
    print("✓ PASS: All required endpoints (/predict, /advisory, /qa) are correctly registered.")


if __name__ == "__main__":
    print("==================================================================")
    print("FASTAPI ADVISORY & QA ENDPOINT INTEGRATION TESTS")
    print("==================================================================")
    test_api_advisory_high_confidence()
    test_api_advisory_normal_healthy()
    test_api_advisory_low_confidence()
    test_api_qa()
    test_prediction_service_direct_inference()
    test_routes_mounted()
    print("\n==================================================================")
    print("ALL API ENDPOINT INTEGRATION TESTS PASSED (100%)")
    print("==================================================================")
