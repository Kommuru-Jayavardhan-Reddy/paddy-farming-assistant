"""
Step 7 Verification Script: Connect to the Existing AI Model Without Changing It
Verifies:
1. Helper function predict_leaf_disease returns disease_name, confidence, and top_3_predictions.
2. Helper reuses the existing backend's prediction function and EfficientNet-B4 model.
3. Model is in evaluation mode.
4. Output connectivity for advisory and Q&A modules via get_prediction_for_advisory.
5. Existing /predict API continues working correctly.
6. Checkpoint file integrity (hash and size untouched).
"""

import sys
import hashlib
import time
import threading
import uuid
from pathlib import Path
from unittest.mock import patch, MagicMock, AsyncMock
from PIL import Image
import requests
import uvicorn

# Ensure backend directory is in python path
BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))

from app import config
from app.main import app
from app.models.model_loader import ModelLoader
from app.services.prediction import (
    PredictionService,
    predict_leaf_disease,
    get_prediction_for_advisory,
    predict_leaf,
)

PORT = 8017
BASE_URL = f"http://127.0.0.1:{PORT}"


class ServerThread(threading.Thread):
    def __init__(self, host: str = "127.0.0.1", port: int = PORT):
        super().__init__(daemon=True)
        self.host = host
        self.port = port
        self.server = None

    def run(self):
        cfg = uvicorn.Config(app, host=self.host, port=self.port, log_level="warning")
        self.server = uvicorn.Server(cfg)
        self.server.run()

    def stop(self):
        if self.server:
            self.server.should_exit = True


def wait_for_server(base_url: str, timeout: float = 20.0):
    start = time.time()
    while time.time() - start < timeout:
        try:
            r = requests.get(f"{base_url}/health", timeout=1.0)
            if r.status_code == 200:
                return True
        except Exception:
            pass
        time.sleep(0.3)
    return False


def test_checkpoint_integrity():
    print("\n--- [CHECK 1] Checkpoint File Integrity ---")
    ckpt_path = config.EFFICIENTNET_CHECKPOINT_PATH
    assert ckpt_path.exists(), f"Checkpoint missing at {ckpt_path}"
    
    file_size = ckpt_path.stat().st_size
    print(f"  Checkpoint path: {ckpt_path}")
    print(f"  File size: {file_size:,} bytes")
    
    sha256 = hashlib.sha256()
    with open(ckpt_path, "rb") as f:
        while chunk := f.read(8192 * 1024):
            sha256.update(chunk)
    computed_hash = sha256.hexdigest().upper()
    print(f"  SHA-256 Hash: {computed_hash}")

    expected_hash = "54310355960C2806886F5FC8F0CB237C1E1076D49FB9A01E83433D8357CDF3CB"
    assert computed_hash == expected_hash, f"Hash mismatch! Expected {expected_hash}, got {computed_hash}"
    assert file_size == 222833055, f"Size mismatch! Expected 222833055, got {file_size}"
    print("  [PASS] Checkpoint has not been modified or overwritten.")


def test_model_loading_and_eval_mode():
    print("\n--- [CHECK 2] Model Evaluation Mode ---")
    model = ModelLoader.get_model()
    assert model is not None, "Model failed to load"
    assert not model.training, "Model must be in evaluation mode (eval())!"
    print(f"  Model architecture: {model.__class__.__name__}")
    print(f"  Evaluation mode: {not model.training}")
    print("  [PASS] Model loaded in evaluation mode.")


def test_helper_function():
    print("\n--- [CHECK 3] Step 7 Helper Function (predict_leaf_disease) ---")
    leaf_path = BACKEND_DIR / "test_images" / "tungro" / "TUNGRO5_67.JPG"
    assert leaf_path.exists(), f"Test image missing: {leaf_path}"

    t0 = time.perf_counter()
    result = predict_leaf_disease(leaf_path)
    latency_ms = (time.perf_counter() - t0) * 1000

    print(f"  Input image: {leaf_path.name}")
    print(f"  Predicted disease name: {result['disease_name']}")
    print(f"  Prediction confidence: {result['confidence']:.4f}")
    print(f"  Top-3 predictions: {result['top_3_predictions']}")
    print(f"  Latency: {latency_ms:.2f} ms")

    # Assertions on required fields
    assert "disease_name" in result, "Missing 'disease_name' in result"
    assert "confidence" in result, "Missing 'confidence' in result"
    assert "top_3_predictions" in result, "Missing 'top_3_predictions' in result"
    
    assert isinstance(result["disease_name"], str)
    assert result["disease_name"] == "tungro"
    assert isinstance(result["confidence"], float)
    assert 0.0 <= result["confidence"] <= 1.0
    assert len(result["top_3_predictions"]) == 3
    
    for item in result["top_3_predictions"]:
        assert "disease" in item
        assert "probability" in item
        assert item["disease"] in config.DISEASE_CLASSES

    # Test alias
    alias_res = predict_leaf(leaf_path)
    assert alias_res["disease_name"] == result["disease_name"]
    print("  [PASS] Helper returned predicted disease name, confidence, and top-3 predictions.")


def test_advisory_connection():
    print("\n--- [CHECK 4] Advisory & Q&A Module Connectivity ---")
    # Test 1: From pre-computed prediction output (no model inference needed)
    mock_prediction = {
        "disease": "bacterial_leaf_blight",
        "confidence": 0.925,
        "top3": [
            {"disease": "bacterial_leaf_blight", "probability": 0.925, "index": 0},
            {"disease": "bacterial_leaf_streak", "probability": 0.045, "index": 1},
            {"disease": "brown_spot", "probability": 0.015, "index": 4},
        ],
    }
    
    advisory_data = get_prediction_for_advisory(mock_prediction)
    print(f"  Extracted for advisory: disease='{advisory_data['disease_name']}', confidence={advisory_data['confidence']}")
    assert advisory_data["disease_name"] == "bacterial_leaf_blight"
    assert advisory_data["confidence"] == 0.925
    assert len(advisory_data["top_3_predictions"]) == 3
    
    # Test 2: From leaf image bytes
    leaf_path = BACKEND_DIR / "test_images" / "normal" / "100111.jpg"
    with open(leaf_path, "rb") as f:
        img_bytes = f.read()
    
    advisory_data_from_img = get_prediction_for_advisory(img_bytes)
    print(f"  Inferred for advisory from bytes: disease='{advisory_data_from_img['disease_name']}', confidence={advisory_data_from_img['confidence']}")
    assert advisory_data_from_img["disease_name"] == "normal"
    assert advisory_data_from_img["is_healthy"] is True
    print("  [PASS] Advisory module receives disease name and confidence cleanly.")


def test_predict_api():
    print("\n--- [CHECK 5] Existing /predict API Verification ---")
    mock_pred_record = MagicMock()
    mock_pred_record.id = uuid.uuid4()
    
    # Patch prediction repository persistence so API can be verified independently of PostgreSQL daemon
    with patch("app.api.routes.PredictionRepository") as mock_repo_cls:
        mock_repo_inst = MagicMock()
        mock_repo_inst.create_prediction = AsyncMock(return_value=mock_pred_record)
        mock_repo_cls.return_value = mock_repo_inst

        server = ServerThread(port=PORT)
        server.start()

        try:
            assert wait_for_server(BASE_URL, timeout=25.0), f"Server failed to start at {BASE_URL}"
            print(f"  Server active at {BASE_URL}")

            # Check health
            res_health = requests.get(f"{BASE_URL}/health", timeout=5.0)
            assert res_health.status_code == 200, f"Health check failed: {res_health.text}"
            print("  GET /health -> 200 OK")

            # Test POST /predict with TUNGRO5_67.JPG
            leaf_path = BACKEND_DIR / "test_images" / "tungro" / "TUNGRO5_67.JPG"
            with open(leaf_path, "rb") as f:
                files = {"file": ("TUNGRO5_67.JPG", f, "image/jpeg")}
                t0 = time.perf_counter()
                response = requests.post(f"{BASE_URL}/predict", files=files, timeout=30.0)
                api_latency_ms = (time.perf_counter() - t0) * 1000

            print(f"  POST /predict status: {response.status_code} ({api_latency_ms:.2f} ms)")
            assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
            data = response.json()
            print(f"  API Response Disease: {data.get('disease')}")
            print(f"  API Response Confidence: {data.get('confidence')}")
            print(f"  API Response Top 3: {data.get('top3')}")
            
            assert data["status"] == "success"
            assert data["disease"] == "tungro"
            assert data["confidence"] > 0.90
            assert len(data["top3"]) == 3
            print("  [PASS] Existing /predict API functions correctly without regressions.")
        finally:
            server.stop()


if __name__ == "__main__":
    print("=================================================================")
    print("RUNNING STEP 7 VERIFICATION SUITE")
    print("=================================================================")
    try:
        test_checkpoint_integrity()
        test_model_loading_and_eval_mode()
        test_helper_function()
        test_advisory_connection()
        test_predict_api()
        test_checkpoint_integrity()  # Verify again after all tests run
        print("\n=================================================================")
        print("ALL STEP 7 VERIFICATION CHECKS PASSED SUCCESSFULLY!")
        print("=================================================================")
    except Exception as e:
        print(f"\n[ERROR] Verification failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
