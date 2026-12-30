"""
Test Script for 17 Farmer Q&A Questions across 5 Agronomic Categories
Testing Step 9-10 Implementation against the live FastAPI /qa endpoint.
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

PORT = 8025
BASE_URL = f"http://127.0.0.1:{PORT}"
OUTPUT_JSON = Path(r"c:\paddy project\advisory\qa_17_questions_test_results.json")
OUTPUT_JSON.parent.mkdir(parents=True, exist_ok=True)

QUESTIONS = [
    # 1. General Paddy Cultivation
    {
        "id": 1,
        "category_id": 1,
        "category_name": "General Paddy Cultivation",
        "question": "What are the important GAP practices for paddy cultivation?",
    },
    {
        "id": 2,
        "category_id": 1,
        "category_name": "General Paddy Cultivation",
        "question": "How can I improve paddy yield during the growing season?",
    },
    {
        "id": 3,
        "category_id": 1,
        "category_name": "General Paddy Cultivation",
        "question": "What are the common problems farmers face during paddy cultivation?",
    },
    # 2. Disease Management
    {
        "id": 4,
        "category_id": 2,
        "category_name": "Disease Management",
        "question": "What are the symptoms and management practices for rice blast disease?",
    },
    {
        "id": 5,
        "category_id": 2,
        "category_name": "Disease Management",
        "question": "How can I identify bacterial leaf blight in paddy?",
    },
    {
        "id": 6,
        "category_id": 2,
        "category_name": "Disease Management",
        "question": "What should I do if brown spots appear on my paddy leaves?",
    },
    {
        "id": 7,
        "category_id": 2,
        "category_name": "Disease Management",
        "question": "What is the difference between Leaf Smut and False Smut in rice?",
    },
    # 3. Fertilizer and Nutrient Management
    {
        "id": 8,
        "category_id": 3,
        "category_name": "Fertilizer and Nutrient Management",
        "question": "What is the general fertilizer schedule for paddy per hectare?",
    },
    {
        "id": 9,
        "category_id": 3,
        "category_name": "Fertilizer and Nutrient Management",
        "question": "Which nutrients are important for healthy paddy growth?",
    },
    {
        "id": 10,
        "category_id": 3,
        "category_name": "Fertilizer and Nutrient Management",
        "question": "What should I do if my paddy plants show nitrogen deficiency?",
    },
    {
        "id": 11,
        "category_id": 3,
        "category_name": "Fertilizer and Nutrient Management",
        "question": "How much fertilizer should I apply per acre for paddy cultivation?",
    },
    # 4. Irrigation and Water Management
    {
        "id": 12,
        "category_id": 4,
        "category_name": "Irrigation and Water Management",
        "question": "How much water is required for paddy cultivation?",
    },
    {
        "id": 13,
        "category_id": 4,
        "category_name": "Irrigation and Water Management",
        "question": "What is Alternate Wetting and Drying (AWD) irrigation?",
    },
    {
        "id": 14,
        "category_id": 4,
        "category_name": "Irrigation and Water Management",
        "question": "How can I manage water efficiently during the paddy growing season?",
    },
    # 5. Pest Management
    {
        "id": 15,
        "category_id": 5,
        "category_name": "Pest Management",
        "question": "How can I control stem borer in paddy?",
    },
    {
        "id": 16,
        "category_id": 5,
        "category_name": "Pest Management",
        "question": "What are the symptoms of rice hispa infestation?",
    },
    {
        "id": 17,
        "category_id": 5,
        "category_name": "Pest Management",
        "question": "What are the common pests that affect paddy crops?",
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
    print("==========================================================")
    print("STARTING TEST SUITE: 17 FARMER Q&A QUESTIONS (STEP 9 & 10)")
    print(f"Target Endpoint: POST {BASE_URL}/qa")
    print("==========================================================")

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
            cat_name = item["category_name"]
            question_text = item["question"]

            print(f"----------------------------------------------------------")
            print(f"[{q_id}/17] Category: {cat_name}")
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
            print(f"Answer:\n{resp_json.get('answer', '')}")
            print(f"Sources: {resp_json.get('retrieved_sources', [])}")
            print(f"Grounded: {resp_json.get('is_grounded', False)}")

            results.append({
                "id": q_id,
                "category_id": item["category_id"],
                "category_name": cat_name,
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

    print("\n==========================================================")
    print(f"TESTING COMPLETE. Results saved to: {OUTPUT_JSON}")
    print("==========================================================")


if __name__ == "__main__":
    main()
