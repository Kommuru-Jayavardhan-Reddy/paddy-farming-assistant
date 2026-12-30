"""
Automated Test Runner for 15 Disease-Specific Fertilizer, Precaution & General Fertilizer Questions
Tests the live FastAPI /qa endpoint against the 15 specific questions.
"""

import sys
import os
import json
import time
import threading
from pathlib import Path

# Add project root and backend to python path
sys.path.insert(0, r"c:\paddy project")
sys.path.insert(0, r"c:\paddy project\backend")

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

import requests
import uvicorn
from app.main import app

PORT = 8027
BASE_URL = f"http://127.0.0.1:{PORT}"
OUTPUT_JSON = Path(r"c:\paddy project\advisory\qa_15_fertilizer_test_results.json")
OUTPUT_JSON.parent.mkdir(parents=True, exist_ok=True)

QUESTIONS = [
    # Disease-specific fertilizer and precautions
    {
        "id": 1,
        "topic": "Rice Blast",
        "question": "What fertilizers and nutrients are recommended for rice blast disease, how much should I apply per acre, and what precautions should I follow?",
    },
    {
        "id": 2,
        "topic": "Bacterial Leaf Blight",
        "question": "What fertilizer management is recommended for bacterial leaf blight, what is the quantity per acre, and what precautions should I take?",
    },
    {
        "id": 3,
        "topic": "Brown Spot",
        "question": "Which fertilizers are recommended for brown spot disease, how much should I apply per acre, and what precautions are necessary?",
    },
    {
        "id": 4,
        "topic": "Stem Borer / Dead Heart",
        "question": "What fertilizer management is suitable for paddy affected by stem borer, what quantity should I use per acre, and what precautions should I follow?",
    },
    {
        "id": 5,
        "topic": "Sheath Blight",
        "question": "What fertilizers and nutrient management practices are recommended for sheath blight, how much should I apply per acre, and what precautions should I take?",
    },
    {
        "id": 6,
        "topic": "Leaf Scald",
        "question": "What fertilizer management is recommended for leaf scald disease, what is the per-acre quantity, and what precautions should I follow?",
    },
    {
        "id": 7,
        "topic": "Bacterial Leaf Streak",
        "question": "Which fertilizers are recommended for bacterial leaf streak, how much should I apply per acre, and what precautions are necessary?",
    },
    {
        "id": 8,
        "topic": "Rice Tungro",
        "question": "What fertilizer management is suitable for rice tungro disease, what quantity should I apply per acre, and what precautions should I follow?",
    },
    {
        "id": 9,
        "topic": "False Smut",
        "question": "Which fertilizers and nutrient management practices are recommended for false smut, how much should I apply per acre, and what precautions should I take?",
    },
    {
        "id": 10,
        "topic": "Leaf Smut",
        "question": "What fertilizer management is recommended for leaf smut, what is the per-acre quantity, and what precautions should I follow?",
    },
    # General fertilizer questions
    {
        "id": 11,
        "topic": "Recommended NPK Schedule per acre",
        "question": "What is the recommended NPK fertilizer schedule for paddy per acre, and what precautions should I follow?",
    },
    {
        "id": 12,
        "topic": "Adjustment by Soil Test, Variety & Growth Stage",
        "question": "How should fertilizer quantities be adjusted according to soil test results, variety, and crop growth stage?",
    },
    {
        "id": 13,
        "topic": "Nitrogen Deficiency & Per-Acre Requirement",
        "question": "What should I do if my paddy plants show nitrogen deficiency, and how much nitrogen fertilizer is required per acre?",
    },
    {
        "id": 14,
        "topic": "Management at Tillering & Panicle Initiation",
        "question": "How can I manage fertilizer application during the tillering and panicle initiation stages of paddy?",
    },
    {
        "id": 15,
        "topic": "Same Schedule for All Diseases & Varieties",
        "question": "Can I use the same fertilizer schedule for all paddy diseases and varieties? Explain with source-supported information.",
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


def wait_for_server(base_url: str, timeout: float = 35.0):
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


def main():
    print("==================================================================")
    print("STARTING TEST SUITE: 15 FERTILIZER & PRECAUTION QUESTIONS (STEP 9 & 10)")
    print(f"Target Endpoint: POST {BASE_URL}/qa")
    print("==================================================================")

    server = ServerThread(port=PORT)
    server.start()

    results = []

    try:
        if not wait_for_server(BASE_URL, timeout=35.0):
            print(f"FATAL: Backend server failed to start at {BASE_URL}")
            sys.exit(1)

        print(f"Server is active and healthy at {BASE_URL}\n")

        for item in QUESTIONS:
            q_id = item["id"]
            topic = item["topic"]
            question_text = item["question"]

            print(f"------------------------------------------------------------------")
            print(f"[{q_id}/15] Topic: {topic}")
            print(f"Question: \"{question_text}\"")

            payload = {"question": question_text}
            headers = {"Content-Type": "application/json"}

            req_time_start = time.time()
            try:
                resp = requests.post(f"{BASE_URL}/qa", json=payload, headers=headers, timeout=20.0)
                elapsed_ms = round((time.time() - req_time_start) * 1000, 1)
                status_code = resp.status_code

                if status_code == 200:
                    resp_json = resp.json()
                else:
                    resp_json = {"error": resp.text}

            except Exception as req_err:
                elapsed_ms = round((time.time() - req_time_start) * 1000, 1)
                status_code = 500
                resp_json = {"error": str(req_err)}

            print(f"HTTP Status: {status_code} ({elapsed_ms} ms)")
            print(f"Response Category: {resp_json.get('category', 'N/A')}")
            print(f"Answer Snippet: {resp_json.get('answer', '')[:200]}...")
            print(f"Sources: {resp_json.get('retrieved_sources', [])}")
            print(f"Grounded: {resp_json.get('is_grounded', False)}")

            results.append({
                "id": q_id,
                "topic": topic,
                "question": question_text,
                "request_payload": payload,
                "http_status": status_code,
                "elapsed_ms": elapsed_ms,
                "response": resp_json,
            })

    finally:
        server.stop()

    with open(OUTPUT_JSON, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)

    print("\n==================================================================")
    print(f"TESTING COMPLETE. Results saved to: {OUTPUT_JSON}")
    print("==================================================================")


if __name__ == "__main__":
    main()
