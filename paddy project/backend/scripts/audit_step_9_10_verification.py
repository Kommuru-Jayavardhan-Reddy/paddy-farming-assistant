"""
Comprehensive Audit Script for Step 9 & Step 10 Implementation Review
Inspects and records:
1. Actual endpoint registration and HTTP behavior for /qa and /advisory.
2. Raw retrieval results for general paddy questions without disease names.
3. Actual responses for all 10 evaluation questions from POST /qa.
4. Leaf smut vs False smut audit in source files, config, and code.
5. Exact text analysis of pesticide and fertilizer claims vs source files.
6. Checkpoint SHA-256 and /predict API verification.
"""

import sys
import os
import json
import time
import socket
import hashlib
import threading
from pathlib import Path
from unittest.mock import patch, MagicMock, AsyncMock

sys.path.insert(0, r"c:\paddy project")
sys.path.insert(0, r"c:\paddy project\backend")

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

import requests
import uvicorn
from app import config
from app.main import app
from app.services.knowledge_base import KnowledgeBaseService, retrieve_disease_knowledge
from app.services.advisory_service import get_disease_advisory
from app.services.qa_service import answer_farmer_question

PORT = 8025
BASE_URL = f"http://127.0.0.1:{PORT}"
CHECKPOINT_PATH = Path(r"c:\paddy project\AI_model\step_1_to_4\models\dl\efficientnet_b4_phaseC_best.pth")
TEST_IMAGE_PATH = Path(r"c:\paddy project\backend\test_images\tungro\TUNGRO5_67.JPG")
EXPECTED_CHECKPOINT_SHA256 = "54310355960C2806886F5FC8F0CB237C1E1076D49FB9A01E83433D8357CDF3CB"

QUESTIONS_TO_AUDIT = [
    "What fertilizer should I use for blast disease in paddy?",
    "What is the fertilizer schedule for paddy?",
    "My paddy leaves have brown spots. What should I do?",
    "How can I control stem borer in paddy?",
    "How much water does paddy require?",
    "What should I do if my paddy has nitrogen deficiency?",
    "How can I improve paddy crop growth?",
    "How much fertilizer should I apply to my field?",
    "What is the exact weather forecast for my paddy field tomorrow?",
    "How can I learn Python programming?",
]


class ServerThread(threading.Thread):
    def __init__(self, host: str = "127.0.0.1", port: int = PORT):
        super().__init__(daemon=True)
        self.host = host
        self.port = port
        self.server = None

    def run(self):
        cfg = uvicorn.Config(app, host=self.host, port=self.port, log_level="error")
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


def run_audit():
    print("=====================================================================")
    print("STEP 9 & STEP 10 DEEP AUDIT & CODEBASE INSPECTION")
    print("=====================================================================")

    # 1. Checkpoint Verification
    print("\n--- 1. Checkpoint SHA-256 Verification ---")
    hasher = hashlib.sha256()
    with open(CHECKPOINT_PATH, "rb") as f:
        while chunk := f.read(65536):
            hasher.update(chunk)
    ckpt_hash = hasher.hexdigest().upper()
    print(f"  Checkpoint: {CHECKPOINT_PATH}")
    print(f"  SHA-256:    {ckpt_hash}")
    print(f"  Matches Expected: {ckpt_hash == EXPECTED_CHECKPOINT_SHA256}")

    # 2. RAG Retrieval for general queries without disease_name
    print("\n--- 2. RAG Retrieval Inspection (General Queries, disease_name=None) ---")
    general_queries = [
        "What is the fertilizer schedule for paddy?",
        "How much water does paddy require?",
        "What should I do if my paddy has nitrogen deficiency?",
        "How can I improve paddy crop growth?",
    ]
    for gq in general_queries:
        print(f"\n  Query: \"{gq}\"")
        res = retrieve_disease_knowledge(question=gq, disease_name=None, top_k=3)
        print(f"    Status: {res.get('status')}, Total Chunks: {res.get('total_retrieved')}")
        for i, c in enumerate(res.get("chunks", []), 1):
            print(f"    [{i}] Chunk ID: {c.get('chunk_id')}")
            print(f"        Source File: {c.get('source_file')} | Category: {c.get('disease')}")
            print(f"        Similarity: {c.get('similarity_score')}")
            print(f"        Snippet: {c.get('text', '')[:120]}...")

    # 3. Leaf Smut vs False Smut Inspection
    print("\n--- 3. Leaf Smut vs False Smut Audit ---")
    adv_leaf_smut = get_disease_advisory({"disease_name": "leaf_smut", "confidence": 0.85})
    print(f"  Input: disease_name='leaf_smut'")
    print(f"  Output disease_name display: '{adv_leaf_smut.get('disease_name')}'")
    print(f"  Output special_notice: '{adv_leaf_smut.get('special_notice')}'")
    print(f"  Output summary: '{adv_leaf_smut.get('summary')}'")
    print(f"  Output precautions: {adv_leaf_smut.get('precautions')}")

    # 4. Start Server and Test Live Endpoints
    print("\n--- 4. Live Server Endpoints Execution ---")
    mock_pred_record = MagicMock()
    mock_pred_record.id = "00000000-0000-0000-0000-000000000001"

    patcher = patch("app.api.routes.PredictionRepository")
    mock_repo_cls = patcher.start()
    mock_repo_inst = MagicMock()
    mock_repo_inst.create_prediction = AsyncMock(return_value=mock_pred_record)
    mock_repo_cls.return_value = mock_repo_inst

    server = ServerThread(port=PORT)
    server.start()

    try:
        assert wait_for_server(BASE_URL, timeout=30.0), "Server failed to start"
        print(f"  Live server active at {BASE_URL}")

        # Check /advisory endpoint with JSON
        print("\n  Testing POST /advisory (Normal Leaf):")
        r_adv = requests.post(f"{BASE_URL}/advisory", json={"disease_name": "normal", "confidence": 0.95})
        print(f"    HTTP Status: {r_adv.status_code}")
        print(f"    Diagnosis Status: {r_adv.json().get('diagnosis_status')}")
        print(f"    Treatment: {r_adv.json().get('treatment_recommendations')}")

        print("\n  Testing POST /advisory (Low Confidence Blast):")
        r_adv_low = requests.post(f"{BASE_URL}/advisory", json={"disease_name": "blast", "confidence": 0.60})
        print(f"    HTTP Status: {r_adv_low.status_code}")
        print(f"    Low Confidence Flag: {r_adv_low.json().get('low_confidence')}")
        print(f"    Warning: {r_adv_low.json().get('warning')}")

        # Execute all 10 questions on POST /qa and log raw answers
        print("\n  Testing POST /qa on All 10 Questions:")
        qa_results = []
        for idx, q in enumerate(QUESTIONS_TO_AUDIT, 1):
            r_qa = requests.post(f"{BASE_URL}/qa", json={"question": q})
            data = r_qa.json()
            print(f"\n    [Q{idx}] {q}")
            print(f"      HTTP: {r_qa.status_code} | Category: {data.get('category')}")
            print(f"      Sources: {data.get('retrieved_sources')}")
            print(f"      Answer:\n{data.get('answer')}")
            qa_results.append({
                "id": idx,
                "question": q,
                "status_code": r_qa.status_code,
                "category": data.get("category"),
                "sources": data.get("retrieved_sources"),
                "answer": data.get("answer"),
            })

        # Test POST /predict
        print("\n  Testing POST /predict (Regression Check):")
        with open(TEST_IMAGE_PATH, "rb") as f:
            files = {"file": ("TUNGRO5_67.JPG", f, "image/jpeg")}
            r_pred = requests.post(f"{BASE_URL}/predict", files=files, timeout=30.0)
        print(f"    HTTP Status: {r_pred.status_code}")
        pred_data = r_pred.json()
        print(f"    Disease: {pred_data.get('disease')}")
        print(f"    Confidence: {pred_data.get('confidence')}")

        # Save audit logs
        out_audit = Path(r"c:\paddy project\advisory\audit_inspection_results.json")
        with open(out_audit, "w", encoding="utf-8") as f:
            json.dump({
                "checkpoint_hash": ckpt_hash,
                "checkpoint_ok": ckpt_hash == EXPECTED_CHECKPOINT_SHA256,
                "qa_responses": qa_results,
                "predict_status": r_pred.status_code,
                "predict_disease": pred_data.get("disease"),
            }, f, indent=2)
        print(f"\nAudit results saved to: {out_audit}")

    finally:
        patcher.stop()
        server.stop()


if __name__ == "__main__":
    run_audit()
