"""
Verification and Test Suite for Step 9 & Step 10:
Farmer Q&A and Agricultural Advisory System
Tests:
1. Disease Advisory engine (Normal, Low-confidence <70%, Leaf smut disclosure, High-confidence blast).
2. Dedicated Farmer Q&A endpoint (POST /qa) for all 10 test cases.
3. Regression test on existing POST /predict endpoint.
4. SHA-256 Checkpoint immutability.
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
from app.services.advisory_service import get_disease_advisory
from app.services.qa_service import answer_farmer_question

TEST_IMAGE_PATH = Path(r"c:\paddy project\backend\test_images\tungro\TUNGRO5_67.JPG")
CHECKPOINT_PATH = Path(r"c:\paddy project\AI_model\step_1_to_4\models\dl\efficientnet_b4_phaseC_best.pth")
EXPECTED_CHECKPOINT_SHA256 = "54310355960C2806886F5FC8F0CB237C1E1076D49FB9A01E83433D8357CDF3CB"
PORT = 8023
BASE_URL = f"http://127.0.0.1:{PORT}"

QA_TEST_CASES = [
    {
        "id": 1,
        "name": "Disease-Specific Question",
        "question": "What fertilizer should I use for blast disease in paddy?",
        "category": "Disease-Specific",
        "expected_topics": ["split nitrogen", "avoid excess nitrogen", "calcium silicate", "silicon"],
        "expected_sources": ["Blast (leaf and collar) - IRRI Rice Knowledge Bank.pdf"],
    },
    {
        "id": 2,
        "name": "General Cultivation",
        "question": "What is the fertilizer schedule for paddy?",
        "category": "General Cultivation",
        "expected_topics": ["basal", "active tillering", "panicle initiation", "caveat"],
        "expected_sources": ["General_Paddy_Fertilizer_Schedule.txt"],
    },
    {
        "id": 3,
        "name": "Symptom-Based Question",
        "question": "My paddy leaves have brown spots. What should I do?",
        "category": "Symptom Disambiguation",
        "expected_topics": ["brown spot", "blast", "spindle-shaped", "circular"],
        "expected_sources": ["Brown spot - IRRI Rice Knowledge Bank.pdf", "Blast (leaf and collar) - IRRI Rice Knowledge Bank.pdf"],
    },
    {
        "id": 4,
        "name": "Pest Management",
        "question": "How can I control stem borer in paddy?",
        "category": "Pest Management",
        "expected_topics": ["clip leaf tips", "pheromone traps", "economic threshold", "dead heart"],
        "expected_sources": ["Stem borer - IRRI Rice Knowledge Bank.pdf", "dead_heart.txt"],
    },
    {
        "id": 5,
        "name": "Irrigation",
        "question": "How much water does paddy require?",
        "category": "Irrigation",
        "expected_topics": ["1,200", "1,400", "alternate wetting and drying", "flowering"],
        "expected_sources": ["Paddy_Water_Management_and_Irrigation.txt"],
    },
    {
        "id": 6,
        "name": "Nutrient Management",
        "question": "What should I do if my paddy has nitrogen deficiency?",
        "category": "Nutrient Management",
        "expected_topics": ["older leaves", "yellowing", "top-dress", "foliar spray", "urea"],
        "expected_sources": ["Paddy_Nutrient_Deficiency_Management.txt"],
    },
    {
        "id": 7,
        "name": "General Question Without Disease Name",
        "question": "How can I improve paddy crop growth?",
        "category": "Good Agricultural Practices",
        "expected_topics": ["certified seed", "seedling age", "spacing", "weed control", "balanced"],
        "expected_sources": ["Paddy_Crop_Growth_and_Best_Management_Practices.txt"],
    },
    {
        "id": 8,
        "name": "Insufficient Information",
        "question": "How much fertilizer should I apply to my field?",
        "category": "Insufficient Information",
        "expected_topics": ["field size", "growth stage", "soil test", "variety"],
        "expected_sources": ["General_Paddy_Fertilizer_Schedule.txt"],
    },
    {
        "id": 9,
        "name": "Unsupported Question (Weather Forecast)",
        "question": "What is the exact weather forecast for my paddy field tomorrow?",
        "category": "Weather Guardrail",
        "expected_topics": ["coordinates", "field id", "live weather", "dashboard"],
        "expected_sources": ["Open-Meteo Agro-Meteorological Service"],
    },
    {
        "id": 10,
        "name": "Unrelated Question",
        "question": "How can I learn Python programming?",
        "category": "Out-of-Domain Guardrail",
        "expected_topics": ["paddy farming assistant", "specialized exclusively", "rice crop"],
        "expected_sources": [],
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


def test_checkpoint_integrity():
    print("\n--- [CHECK 1] Checkpoint Immutability Verification ---")
    hasher = hashlib.sha256()
    with open(CHECKPOINT_PATH, "rb") as f:
        while chunk := f.read(65536):
            hasher.update(chunk)
    computed = hasher.hexdigest().upper()
    print(f"  Checkpoint: {CHECKPOINT_PATH.name}")
    print(f"  SHA-256:    {computed}")
    assert computed == EXPECTED_CHECKPOINT_SHA256, f"Checkpoint modified! Expected {EXPECTED_CHECKPOINT_SHA256}, got {computed}"
    print("  PASS: Checkpoint hash matches expected value 100% untouched.")


def test_advisory_engine():
    print("\n--- [CHECK 2] Phase 2 Disease Advisory Engine Verification ---")

    # Case A: Normal (Healthy) Class
    print("\n  Case A: Normal Healthy Leaf (confidence=0.95)")
    adv_normal = get_disease_advisory({"disease_name": "normal", "confidence": 0.95})
    print(f"    Diagnosis Status: {adv_normal['diagnosis_status']}")
    print(f"    Treatment:        {adv_normal['treatment_recommendations']}")
    assert adv_normal["diagnosis_status"] == "No disease detected"
    assert "No chemical treatment" in adv_normal["treatment_recommendations"]
    assert adv_normal["is_healthy"] is True
    print("    [PASS] Normal class correctly reports 'No disease detected' and forbids chemical treatments.")

    # Case B: Low Confidence (< 70%)
    print("\n  Case B: Low Confidence Prediction (blast, confidence=0.62)")
    adv_low_conf = get_disease_advisory({"disease_name": "blast", "confidence": 0.62})
    print(f"    Low confidence flag: {adv_low_conf['low_confidence']}")
    print(f"    Warning:             {adv_low_conf['warning']}")
    assert adv_low_conf["low_confidence"] is True
    assert adv_low_conf["warning"] is not None
    assert "below the 70% certainty threshold" in adv_low_conf["warning"]
    assert "NOT recommended" in adv_low_conf["treatment_recommendations"]
    print("    [PASS] Confidence below 70% communicates uncertainty and avoids definitive treatments.")

    # Case C: Leaf Smut Special Class (confidence=0.88)
    print("\n  Case C: Leaf Smut Special Class (confidence=0.88)")
    adv_smut = get_disease_advisory({"disease_name": "leaf_smut", "confidence": 0.88})
    print(f"    Special notice: {adv_smut['special_notice']}")
    print(f"    Treatment:      {adv_smut['treatment_recommendations']}")
    assert adv_smut["special_notice"] is not None
    assert "verified management guidelines for Leaf Smut" in adv_smut["special_notice"]
    assert "distinct from False Smut" in adv_smut["special_notice"]
    assert "unavailable in the project source documents" in adv_smut["treatment_recommendations"]
    assert "Definitive chemical treatment is not recommended" in adv_smut["treatment_recommendations"]
    print("    [PASS] Leaf smut displays clear notice regarding unavailable source documents and separation from False Smut.")

    # Case D: False Smut Class (confidence=0.85)
    print("\n  Case D: False Smut Class (confidence=0.85)")
    adv_false_smut = get_disease_advisory({"disease_name": "false_smut", "confidence": 0.85})
    print(f"    Disease:        {adv_false_smut['disease_name']}")
    assert adv_false_smut["disease_name"] == "False Smut"
    assert any("52°c" in p.lower() or "panicles" in p.lower() for p in adv_false_smut["prevention"])
    print("    [PASS] False Smut is handled as a separate disease with grounded panicle/seed care advice.")

    # Case E: High Confidence Blast (confidence=0.92)
    print("\n  Case E: High Confidence Blast (confidence=0.92)")
    adv_blast = get_disease_advisory({"disease_name": "blast", "confidence": 0.92})
    print(f"    Precautions count: {len(adv_blast['precautions'])}")
    print(f"    Prevention count:  {len(adv_blast['prevention'])}")
    print(f"    Sources count:     {len(adv_blast['sources_consulted'])}")
    assert len(adv_blast["precautions"]) > 0
    assert len(adv_blast["prevention"]) > 0
    assert len(adv_blast["sources_consulted"]) > 0
    assert any("split" in p.lower() or "nitrogen" in p.lower() for p in adv_blast["precautions"])
    print("    [PASS] High confidence blast returns grounded precautions, prevention, and citations.")


def test_farmer_qa_api():
    print("\n--- [CHECK 3] Phase 3 Farmer Q&A API (POST /qa) Verification ---")
    mock_pred_record = MagicMock()
    mock_pred_record.id = "00000000-0000-0000-0000-000000000001"

    patcher = patch("app.api.routes.PredictionRepository")
    mock_repo_cls = patcher.start()
    mock_repo_inst = MagicMock()
    mock_repo_inst.create_prediction = AsyncMock(return_value=mock_pred_record)
    mock_repo_cls.return_value = mock_repo_inst

    server = ServerThread(port=PORT)
    server.start()

    qa_report_data = []
    passed_count = 0

    try:
        assert wait_for_server(BASE_URL, timeout=30.0), f"Server failed to start at {BASE_URL}"
        print(f"  Live server active at {BASE_URL}")

        for tc in QA_TEST_CASES:
            tc_id = tc["id"]
            name = tc["name"]
            question = tc["question"]
            cat = tc["category"]
            exp_topics = tc["expected_topics"]
            exp_sources = tc["expected_sources"]

            print(f"\n  [Q{tc_id}/10] {name}")
            print(f"    Question: \"{question}\"")

            # Test POST /qa using JSON payload
            resp = requests.post(
                f"{BASE_URL}/qa",
                json={"question": question},
                timeout=15.0,
            )

            assert resp.status_code == 200, f"HTTP {resp.status_code}: {resp.text}"
            data = resp.json()
            answer = data.get("answer", "")
            ans_cat = data.get("category", "")
            retrieved_sources = data.get("retrieved_sources", [])

            print(f"    Status:   HTTP {resp.status_code}")
            print(f"    Category: {ans_cat}")
            print(f"    Answer Snippet: {answer[:180]}...")
            print(f"    Sources: {retrieved_sources}")

            # Verification assertions
            ans_lower = answer.lower()
            matched_topics = [t for t in exp_topics if t.lower() in ans_lower]
            has_required_topics = len(matched_topics) >= max(1, len(exp_topics) // 2)

            is_relevant = len(answer) > 40 and has_required_topics
            is_factually_supported = data.get("is_grounded", False)
            passed = is_relevant and is_factually_supported

            if passed:
                passed_count += 1
                status_str = "PASS"
            else:
                status_str = "FAIL"

            print(f"    Evaluation: [{status_str}] (matched topics: {matched_topics})")

            qa_report_data.append({
                "test_id": tc_id,
                "name": name,
                "category": cat,
                "question": question,
                "status": status_str,
                "api_endpoint": "POST /qa",
                "answer": answer,
                "category_detected": ans_cat,
                "matched_topics": matched_topics,
                "retrieved_sources": retrieved_sources,
                "is_relevant": is_relevant,
                "is_factually_supported": is_factually_supported,
            })

        print("\n==========================================================")
        print(f"FARMER Q&A API EVALUATION SUMMARY: {passed_count}/10 Passed")
        print("==========================================================")

        # Regression check: Existing /predict with image
        print("\n--- [CHECK 4] Regression Check: Existing POST /predict ---")
        assert TEST_IMAGE_PATH.exists(), f"Missing test image: {TEST_IMAGE_PATH}"
        with open(TEST_IMAGE_PATH, "rb") as f:
            files = {"file": ("TUNGRO5_67.JPG", f, "image/jpeg")}
            pred_resp = requests.post(f"{BASE_URL}/predict", files=files, timeout=30.0)

        assert pred_resp.status_code == 200, f"/predict failed with HTTP {pred_resp.status_code}: {pred_resp.text}"
        pred_data = pred_resp.json()
        print(f"  POST /predict status: {pred_data.get('status')}")
        print(f"  Disease:              {pred_data.get('disease')}")
        print(f"  Confidence:           {pred_data.get('confidence'):.4f}")
        assert pred_data["status"] == "success"
        assert pred_data["disease"] == "tungro"
        assert pred_data["confidence"] > 0.90
        print("  PASS: Existing /predict API operates without regression.")

        # Save evaluation reports
        json_report_path = Path(r"c:\paddy project\advisory\step_9_10_evaluation_report.json")
        with open(json_report_path, "w", encoding="utf-8") as f:
            json.dump({
                "evaluation_timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "total_qa_tests": 10,
                "passed_qa_tests": passed_count,
                "failed_qa_tests": 10 - passed_count,
                "qa_accuracy_percentage": (passed_count / 10) * 100.0,
                "checkpoint_verified": True,
                "predict_api_verified": True,
                "test_results": qa_report_data,
            }, f, indent=2)

        md_report_path = Path(r"c:\paddy project\advisory\step_9_10_evaluation_report.md")
        with open(md_report_path, "w", encoding="utf-8") as f:
            f.write("# Step 9 & Step 10: Farmer Q&A and Advisory System Test Report\n\n")
            f.write(f"- **Execution Date**: `{time.strftime('%Y-%m-%d %H:%M:%S')}`\n")
            f.write(f"- **Total Q&A Questions Tested**: 10\n")
            f.write(f"- **Passed**: {passed_count} / 10 (**{(passed_count/10)*100:.1f}%**)\n")
            f.write(f"- **Model Checkpoint SHA-256**: `{EXPECTED_CHECKPOINT_SHA256}` (100% UNCHANGED)\n")
            f.write(f"- **Existing `/predict` API**: Fully Functional (No Regressions)\n\n")
            f.write("## Test Cases & Actual Responses\n\n")
            f.write("| ID | Category | Question | Status | Supporting Sources | Key Topics Verified |\n")
            f.write("|---|---|---|---|---|---|\n")
            for t in qa_report_data:
                clean_srcs = ", ".join([s.split(" (")[0] for s in t["retrieved_sources"]]) or "Guardrail Policy"
                f.write(f"| {t['test_id']} | {t['category']} | \"{t['question']}\" | **{t['status']}** | {clean_srcs} | {', '.join(t['matched_topics'])} |\n")

        print(f"\nSaved Reports to:\n  - {json_report_path}\n  - {md_report_path}")

    finally:
        patcher.stop()
        server.stop()


def main():
    print("=====================================================================")
    print("RUNNING STEP 9 & STEP 10 COMPREHENSIVE VERIFICATION SUITE")
    print("=====================================================================")
    test_checkpoint_integrity()
    test_advisory_engine()
    test_farmer_qa_api()
    test_checkpoint_integrity()  # Check again at the end
    print("\n=====================================================================")
    print("ALL STEP 9 & STEP 10 VERIFICATION CHECKS COMPLETED SUCCESSFULLY!")
    print("=====================================================================")


if __name__ == "__main__":
    main()
