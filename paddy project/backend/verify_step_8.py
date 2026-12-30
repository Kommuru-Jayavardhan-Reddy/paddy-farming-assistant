"""
Step 8 Verification Script
Validates:
1. Knowledge base reloads cleanly from disk (persistent storage).
2. Indexing idempotency (re-index produces identical 31 chunks, no duplicates).
3. Metadata filtering: results match requested disease.
4. Comprehensive coverage across all 13 disease categories.
5. Existing PyTorch checkpoint immutability (SHA-256 validation).
6. Existing /predict API verification via in-process FastAPI server thread.
"""

import os
import sys
import time
import socket
import hashlib
import threading
import uuid
from pathlib import Path
from unittest.mock import patch, MagicMock, AsyncMock

sys.path.insert(0, r"c:\paddy project")
sys.path.insert(0, r"c:\paddy project\backend")

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

import requests
import uvicorn
from advisory import KnowledgeBaseService, retrieve_disease_knowledge

EXPECTED_CHECKPOINT_SHA256 = "54310355960C2806886F5FC8F0CB237C1E1076D49FB9A01E83433D8357CDF3CB"
CHECKPOINT_PATH = Path(r"c:\paddy project\AI_model\step_1_to_4\models\dl\efficientnet_b4_phaseC_best.pth")
TEST_IMAGE_PATH = Path(r"c:\paddy project\backend\test_images\tungro\TUNGRO5_67.JPG")

ALL_13_DISEASE_KEYS = [
    "bacterial_leaf_blight",
    "bacterial_leaf_streak",
    "bacterial_panicle_blight",
    "blast",
    "brown_spot",
    "dead_heart",
    "downy_mildew",
    "hispa",
    "leaf_scald",
    "leaf_smut",
    "normal",
    "sheath_blight",
    "tungro",
]


class ServerThread(threading.Thread):
    def __init__(self, host: str = "127.0.0.1", port: int = 8019):
        super().__init__(daemon=True)
        self.host = host
        self.port = port
        self.server = None

    def run(self):
        from app.main import app
        cfg = uvicorn.Config(app, host=self.host, port=self.port, log_level="warning")
        self.server = uvicorn.Server(cfg)
        self.server.run()

    def stop(self):
        if self.server:
            self.server.should_exit = True


def wait_for_server(base_url: str, timeout: float = 30.0):
    start = time.time()
    while time.time() - start < timeout:
        try:
            r = requests.get(f"{base_url}/health", timeout=1.0)
            if r.status_code == 200:
                return True
        except Exception:
            pass
        time.sleep(0.5)
    return False


def test_checkpoint_integrity():
    print("[1/6] Verifying EfficientNet-B4 Checkpoint Immutability...")
    if not CHECKPOINT_PATH.exists():
        raise FileNotFoundError(f"Checkpoint not found at {CHECKPOINT_PATH}")

    hasher = hashlib.sha256()
    with open(CHECKPOINT_PATH, "rb") as f:
        while chunk := f.read(65536):
            hasher.update(chunk)
    computed = hasher.hexdigest().upper()

    print(f"  Expected SHA256: {EXPECTED_CHECKPOINT_SHA256}")
    print(f"  Current SHA256:  {computed}")
    assert computed == EXPECTED_CHECKPOINT_SHA256, "Checkpoint SHA256 mismatch! The model was altered!"
    print("  PASS: Model weights and checkpoint file are 100% UNCHANGED and intact.\n")


def test_persistent_storage_reload():
    print("[2/6] Verifying Persistent Knowledge Base Reload from Disk...")
    # Fresh instance
    kb = KnowledgeBaseService()
    col = kb.collection
    count = col.count()
    print(f"  Chroma store path: {kb.chroma_dir}")
    print(f"  Collection loaded from disk with {count} chunks.")
    assert count == 31, f"Expected 31 chunks in persistent store, found {count}"
    print("  PASS: Persistent storage reloaded accurately.\n")


def test_indexing_idempotency():
    print("[3/6] Verifying Indexing Idempotency...")
    kb = KnowledgeBaseService()
    res = kb.build_and_index_knowledge_base()
    count = kb.collection.count()
    print(f"  Re-indexing result: {res['status']}, total collection count: {count}")
    assert count == 31, f"Idempotency failed: collection count grew to {count} instead of remaining 31!"
    print("  PASS: Re-indexing is strictly idempotent with zero duplicates.\n")


def test_metadata_filtering():
    print("[4/6] Verifying Disease-Specific Metadata Filtering...")
    res = retrieve_disease_knowledge(
        question="What are the symptoms and causes of leaf blast?",
        disease_name="blast",
        top_k=2,
    )
    assert res["status"] == "success", f"Retrieval failed: {res}"
    assert len(res["chunks"]) > 0, "No chunks returned!"
    for chunk in res["chunks"]:
        assert chunk["disease"] == "blast", f"Metadata leakage: expected 'blast', got '{chunk['disease']}'"
    print(f"  Retrieved {len(res['chunks'])} chunks, all strictly filtered to 'blast'.")
    print(f"  Top chunk ID: {res['chunks'][0]['chunk_id']}")
    print(f"  Top chunk similarity: {res['chunks'][0]['similarity_score']}")
    print("  PASS: Metadata filtering prevents cross-disease data leakage.\n")


def test_coverage_across_all_diseases():
    print("[5/6] Verifying Retrieval Coverage Across All 13 Categories...")
    success_count = 0
    for dis in ALL_13_DISEASE_KEYS:
        res = retrieve_disease_knowledge(
            question="What are the primary symptoms and recommended control methods?",
            disease_name=dis,
            top_k=1,
        )
        status = res["status"]
        chunks = res.get("chunks", [])
        if status == "success" and len(chunks) > 0:
            print(f"  [OK] Disease '{dis}': retrieved {len(chunks)} chunk(s) from '{chunks[0]['source_file']}'")
            success_count += 1
        else:
            print(f"  [FAIL] Disease '{dis}': status={status}")

    assert success_count == 13, f"Expected coverage for all 13 diseases, but only {success_count} succeeded."
    print("  PASS: All 13 disease categories return relevant knowledge.\n")


def test_predict_api():
    print("[6/6] Verifying Existing FastAPI /predict Endpoint Functionality...")
    mock_pred_record = MagicMock()
    mock_pred_record.id = uuid.uuid4()

    with patch("app.api.routes.PredictionRepository") as mock_repo_cls:
        mock_repo_inst = MagicMock()
        mock_repo_inst.create_prediction = AsyncMock(return_value=mock_pred_record)
        mock_repo_cls.return_value = mock_repo_inst

        port = 8019
        base_url = f"http://127.0.0.1:{port}"
        server_thread = ServerThread(host="127.0.0.1", port=port)
        server_thread.start()

        try:
            assert wait_for_server(base_url, timeout=30.0), f"Server failed to start at {base_url}"
            url = f"{base_url}/predict"
            assert TEST_IMAGE_PATH.exists(), f"Test image missing at {TEST_IMAGE_PATH}"

            with open(TEST_IMAGE_PATH, "rb") as f:
                files = {"file": ("TUNGRO5_67.JPG", f, "image/jpeg")}
                resp = requests.post(url, files=files, timeout=30)

            assert resp.status_code == 200, f"/predict failed with status {resp.status_code}: {resp.text}"
            data = resp.json()
            print(f"  /predict response: status={data.get('status')}, disease={data.get('disease')}, confidence={data.get('confidence'):.4f}")
            assert data["status"] == "success"
            assert data["disease"] == "tungro"
            assert data["confidence"] > 0.90
            assert len(data["top3"]) == 3
            print("  PASS: Existing /predict API functions perfectly without regressions.\n")
        finally:
            server_thread.stop()


def main():
    print("==========================================================")
    print("STEP 8 COMPREHENSIVE VERIFICATION SUITE")
    print("==========================================================")

    test_checkpoint_integrity()
    test_persistent_storage_reload()
    test_indexing_idempotency()
    test_metadata_filtering()
    test_coverage_across_all_diseases()
    test_predict_api()
    test_checkpoint_integrity()

    print("==========================================================")
    print("ALL STEP 8 VERIFICATION CHECKS PASSED SUCCESSFULLY!")
    print("==========================================================")


if __name__ == "__main__":
    main()
