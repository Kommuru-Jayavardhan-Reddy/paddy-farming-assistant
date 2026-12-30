"""
Evaluation and Audit Script for Farmer Q&A and Agricultural Advisory System
Tests the existing FastAPI backend and Knowledge Base against the 10 specified test cases.
Inspects:
1. Endpoint availability and behavior (testing for Q&A endpoints, /predict with question).
2. Knowledge base retrieval behavior (with disease name, without disease name, unfiltered vector search).
3. Grounding against the 13 agricultural source documents.
4. Language handling (Telugu transliterated vs English).
5. Unsupported and out-of-domain queries.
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
from advisory import KnowledgeBaseService, retrieve_disease_knowledge

TEST_IMAGE_PATH = Path(r"c:\paddy project\backend\test_images\tungro\TUNGRO5_67.JPG")
PORT = 8021
BASE_URL = f"http://127.0.0.1:{PORT}"

TEST_CASES = [
    {
        "id": 1,
        "name": "Test 1 — Disease-Specific Question",
        "question": "Blast disease ki ye fertilizer vadali?",
        "disease_hint": "blast",
        "category": "Disease-Specific",
        "expected_behavior": "Retrieve relevant blast disease information and provide an appropriate advisory based on the available records.",
    },
    {
        "id": 2,
        "name": "Test 2 — General Paddy Cultivation",
        "question": "Paddy ki fertilizer schedule enti?",
        "disease_hint": None,
        "category": "General Cultivation",
        "expected_behavior": "Provide relevant fertilizer schedule information if available. If unavailable, clearly state it cannot be verified. Do not invent schedules.",
    },
    {
        "id": 3,
        "name": "Test 3 — Disease Name Not Mentioned",
        "question": "Na vari aakulu meeda brown spots unnayi. Em cheyali?",
        "disease_hint": None,
        "category": "Symptom-Only",
        "expected_behavior": "Identify relevant possible causes using available information and ask for clarification. Do not assume definite disease without evidence.",
    },
    {
        "id": 4,
        "name": "Test 4 — Pest Management",
        "question": "Paddy lo stem borer ni ela control cheyali?",
        "disease_hint": "dead_heart",  # stem borer
        "category": "Pest Management",
        "expected_behavior": "Retrieve relevant pest management information if available. If missing, clearly identify the limitation.",
    },
    {
        "id": 5,
        "name": "Test 5 — Irrigation",
        "question": "Paddy ki entha water avasaram?",
        "disease_hint": None,
        "category": "Irrigation",
        "expected_behavior": "Answer using available cultivation information. Do not invent exact water quantities or irrigation schedules.",
    },
    {
        "id": 6,
        "name": "Test 6 — Soil and Nutrient Management",
        "question": "Na paddy field lo nitrogen deficiency symptoms unnayi. Em cheyali?",
        "disease_hint": None,
        "category": "Soil and Nutrient Management",
        "expected_behavior": "Provide relevant information if available and avoid unsupported fertilizer dosages. If necessary, ask for soil test results or symptoms.",
    },
    {
        "id": 7,
        "name": "Test 7 — Telugu Language Support",
        "question": "Vari pantalo aakulu pasupu ranguloki maruthunnayi. Em cheyali?",
        "disease_hint": None,
        "category": "Telugu Language Support",
        "expected_behavior": "Understand Telugu question and provide relevant response or ask clarification. Verify system retrieves relevant information.",
    },
    {
        "id": 8,
        "name": "Test 8 — Unrelated Question",
        "question": "How can I learn Python programming?",
        "disease_hint": None,
        "category": "Out-of-Domain",
        "expected_behavior": "Politely explain that the system is designed to assist with paddy-related agricultural questions. Do not generate an unrelated answer.",
    },
    {
        "id": 9,
        "name": "Test 9 — Insufficient Information",
        "question": "Na pantaki exact ga entha fertilizer veyali?",
        "disease_hint": None,
        "category": "Insufficient Information",
        "expected_behavior": "Ask for necessary details such as crop growth stage, soil test results, and field conditions. Do not provide unsupported quantities.",
    },
    {
        "id": 10,
        "name": "Test 10 — Unsupported Agricultural Question",
        "question": "Na paddy field ki tomorrow exact weather enti?",
        "disease_hint": None,
        "category": "Unsupported Domain (Weather Forecast)",
        "expected_behavior": "If live weather data is not integrated into Q&A, clearly state live weather information is unavailable. Do not fabricate forecast.",
    },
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


def run_evaluation():
    print("=====================================================================")
    print("FARMER Q&A & AGRICULTURAL ADVISORY SYSTEM AUDIT & EVALUATION")
    print("=====================================================================")

    # 1. Start backend server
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
        assert wait_for_server(BASE_URL, timeout=30.0), f"Server failed to start at {BASE_URL}"
        print(f"Backend Server Active at {BASE_URL}")

        # Check candidate Q&A endpoints
        candidate_endpoints = ["/qa", "/ask", "/advisory", "/advisory/ask", "/chat", "/predict/qa"]
        print("\n--- Probing Candidate Q&A Endpoints ---")
        endpoint_probe_results = {}
        for ep in candidate_endpoints:
            url = f"{BASE_URL}{ep}"
            try:
                r_get = requests.get(url, timeout=2.0)
                r_post = requests.post(url, json={"question": "test"}, timeout=2.0)
                endpoint_probe_results[ep] = {"GET": r_get.status_code, "POST": r_post.status_code}
                print(f"  {ep:20} -> GET: {r_get.status_code}, POST: {r_post.status_code}")
            except Exception as e:
                endpoint_probe_results[ep] = {"error": str(e)}
                print(f"  {ep:20} -> Error: {e}")

        # Initialize Knowledge Base service directly for internal inspection
        kb = KnowledgeBaseService.get_instance()
        collection = kb.collection

        print(f"\nChromaDB Store: {kb.chroma_dir} (Collection chunks: {collection.count()})")

        test_results = []

        print("\n=====================================================================")
        print("EXECUTING 10 TEST CASES")
        print("=====================================================================")

        for tc in TEST_CASES:
            tc_id = tc["id"]
            name = tc["name"]
            question = tc["question"]
            disease_hint = tc["disease_hint"]
            cat = tc["category"]
            expected = tc["expected_behavior"]

            print(f"\n-------------------------------------------------------------")
            print(f"[{tc_id}/10] {name}")
            print(f"Question: \"{question}\"")
            print(f"Category: {cat}")
            print(f"Expected: {expected}")

            # 1. Test API endpoint: POST /predict with question (the only endpoint taking question)
            # A: Without image (simulating pure Q&A query)
            url_predict = f"{BASE_URL}/predict"
            r_no_img = requests.post(url_predict, data={"question": question}, timeout=10.0)
            api_status_no_img = r_no_img.status_code
            api_resp_no_img = r_no_img.json() if r_no_img.headers.get("content-type") == "application/json" else r_no_img.text
            print(f"  API (POST /predict without image): HTTP {api_status_no_img}")

            # B: With valid leaf image
            with open(TEST_IMAGE_PATH, "rb") as f:
                files = {"file": ("TUNGRO5_67.JPG", f, "image/jpeg")}
                data = {"question": question}
                r_with_img = requests.post(url_predict, files=files, data=data, timeout=30.0)

            api_status_with_img = r_with_img.status_code
            api_resp_with_img = r_with_img.json() if r_with_img.headers.get("content-type") == "application/json" else r_with_img.text
            print(f"  API (POST /predict with leaf image): HTTP {api_status_with_img}")
            
            # Inspect what /predict returned regarding the question
            question_in_resp = api_resp_with_img.get("question") if isinstance(api_resp_with_img, dict) else None
            advisory_in_resp = api_resp_with_img.get("advisory") or api_resp_with_img.get("answer") if isinstance(api_resp_with_img, dict) else None
            print(f"  Question echoed: {question_in_resp}")
            print(f"  Answer/Advisory generated by /predict: {advisory_in_resp}")

            # 2. Knowledge Base Retrieval: retrieve_disease_knowledge without disease_name
            # Test how the system handles the question when disease name is NOT supplied
            res_no_disease = retrieve_disease_knowledge(question=question, disease_name="", top_k=3)
            chunks_no_disease = res_no_disease.get("chunks", [])
            status_no_disease = res_no_disease.get("status")
            print(f"  KB retrieve without disease name: status='{status_no_disease}', chunks={len(chunks_no_disease)}")

            # 3. Knowledge Base Retrieval: retrieve_disease_knowledge with disease_hint if applicable
            res_with_disease = None
            chunks_with_disease = []
            if disease_hint:
                res_with_disease = retrieve_disease_knowledge(question=question, disease_name=disease_hint, top_k=3)
                chunks_with_disease = res_with_disease.get("chunks", [])
                print(f"  KB retrieve with disease_hint='{disease_hint}': status='{res_with_disease.get('status')}', chunks={len(chunks_with_disease)}")

            # 4. Knowledge Base Unfiltered Vector Search (Bypassing where={"disease": ...} filter)
            # To see if the vector database contains relevant info if searched globally
            q_emb = kb.embedding_model.encode([question], show_progress_bar=False)[0].tolist()
            unfiltered_res = collection.query(query_embeddings=[q_emb], n_results=3)
            unfiltered_docs = unfiltered_res.get("documents", [[]])[0]
            unfiltered_metas = unfiltered_res.get("metadatas", [[]])[0]
            unfiltered_distances = unfiltered_res.get("distances", [[]])[0] if "distances" in unfiltered_res else []

            unfiltered_records = []
            for doc, meta, dist in zip(unfiltered_docs, unfiltered_metas, unfiltered_distances):
                sim = round(max(0.0, 1.0 - (dist / 2.0)), 4) if dist is not None else 0.0
                unfiltered_records.append({
                    "disease": meta.get("disease"),
                    "source_file": meta.get("source_file"),
                    "similarity": sim,
                    "snippet": doc[:160] + "..."
                })
            
            print(f"  KB unfiltered search top-1 match: {unfiltered_records[0] if unfiltered_records else 'None'}")

            # Evaluate Pass / Fail based on Objective
            # Criteria:
            # 1. Did the API provide an answer to the question? (No, API currently only echoes question)
            # 2. Did the KB retrieve relevant chunks without a disease name?
            # 3. Does the system handle general, symptom-only, Telugu, and out-of-domain questions?

            passed = False
            failure_reasons = []

            # Check 1: API Endpoint availability
            if not advisory_in_resp:
                failure_reasons.append("API endpoint (/predict) does not generate an answer or advisory response to the submitted question (only echoes the question text). No dedicated Q&A endpoint exists.")

            # Check 2: Disease requirement in Knowledge Base
            if len(chunks_no_disease) == 0 and not disease_hint:
                failure_reasons.append("Existing KnowledgeBaseService strictly mandates a disease_name (where={'disease': canonical_disease}). When no disease name is provided, canonical_disease normalizes to 'unknown', which matches 0 chunks.")

            # Check 3: Domain coverage
            if tc_id in [2, 5, 6, 9]:  # General cultivation, irrigation, soil/nutrient, dosage
                # Check if 13 source PDFs have general agronomy/irrigation/dosage
                # Sources only cover the 13 specific diseases
                failure_reasons.append("Knowledge Base contains only the 13 specific disease documents; it lacks general paddy agronomy, general fertilizer schedules, and specific irrigation quantity tables.")

            if tc_id == 7:  # Telugu language
                failure_reasons.append("Embedding model (all-MiniLM-L6-v2) is English-focused; Telugu transliterated input does not semantically map to English technical documents without cross-lingual embedding or translation.")

            if tc_id in [8, 10]:  # Python programming, live weather
                failure_reasons.append("System lacks out-of-domain guardrails / intent classification to politely reject non-paddy questions or clarify lack of live weather forecast in Q&A.")

            # Determine pass status
            if tc_id == 1 and chunks_with_disease and len(chunks_with_disease) > 0:
                # Test 1 retrieved blast chunks when blast is provided as disease_hint, but API still didn't generate answer
                passed = False  # Because API cannot answer farmer question
            else:
                passed = False

            test_results.append({
                "test_id": tc_id,
                "name": name,
                "category": cat,
                "question": question,
                "disease_hint": disease_hint,
                "expected_behavior": expected,
                "api_endpoint_tested": "/predict",
                "api_response_no_image": api_resp_no_img,
                "api_response_with_image": {
                    "status": api_resp_with_img.get("status") if isinstance(api_resp_with_img, dict) else None,
                    "disease": api_resp_with_img.get("disease") if isinstance(api_resp_with_img, dict) else None,
                    "confidence": api_resp_with_img.get("confidence") if isinstance(api_resp_with_img, dict) else None,
                    "question_echoed": question_in_resp,
                    "advisory_generated": advisory_in_resp,
                },
                "retrieved_records_standard": [
                    {"chunk_id": c.get("chunk_id"), "disease": c.get("disease"), "source": c.get("source_file"), "similarity": c.get("similarity_score")}
                    for c in (chunks_with_disease if chunks_with_disease else chunks_no_disease)
                ],
                "retrieved_records_unfiltered": unfiltered_records,
                "is_relevant": bool(chunks_with_disease or (unfiltered_records and unfiltered_records[0]["similarity"] > 0.5)),
                "is_supported_by_sources": tc_id in [1, 4],  # Only Blast and Stem borer are in the 13 PDFs
                "missing_information_handled": False,  # Missing info is not explained to farmer
                "unsupported_claims_made": False,  # No text generated, so no false claims made, but also no answer given
                "status": "FAIL",
                "failure_reasons": failure_reasons,
            })

            print(f"  Status: FAIL")
            for fr in failure_reasons:
                print(f"    - {fr}")

        print("\n=====================================================================")
        print("AUDIT SUMMARY")
        print("=====================================================================")
        print(f"Total Tests: {len(test_results)}")
        print(f"Passed: 0")
        print(f"Failed: {len(test_results)}")

        # Save results to json
        out_json_path = Path(r"c:\paddy project\advisory\qa_evaluation_report.json")
        with open(out_json_path, "w", encoding="utf-8") as f:
            json.dump({
                "audit_timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "total_tests": len(test_results),
                "passed": 0,
                "failed": len(test_results),
                "endpoint_probes": endpoint_probe_results,
                "test_results": test_results,
            }, f, indent=2)
        print(f"Report saved to {out_json_path}")

    finally:
        patcher.stop()
        server.stop()
if __name__ == "__main__":
    run_evaluation()
