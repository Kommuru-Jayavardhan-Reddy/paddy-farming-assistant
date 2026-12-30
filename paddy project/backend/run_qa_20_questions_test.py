"""
Runner script to test the existing Paddy Farming Advisory and Q&A module
using the 20 questions covering 10 paddy diseases.
Executes against the real FastAPI backend using TestClient and records actual responses.
"""

import sys
import json
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

QUESTIONS = [
    # 1. Bacterial Leaf Blight (BLB)
    {
        "id": 1,
        "disease": "Bacterial Leaf Blight (BLB)",
        "question": "How much fertilizer should be applied per acre to paddy affected by Bacterial Leaf Blight?",
    },
    {
        "id": 2,
        "disease": "Bacterial Leaf Blight (BLB)",
        "question": "Is any pesticide recommended for Bacterial Leaf Blight? If so, what is the recommended quantity per acre?",
    },
    # 2. Rice Blast
    {
        "id": 3,
        "disease": "Rice Blast",
        "question": "How much fertilizer should be applied per acre to paddy affected by Rice Blast? Which fertilizer is suitable?",
    },
    {
        "id": 4,
        "disease": "Rice Blast",
        "question": "Which fungicide should be used to control Rice Blast? What is the recommended dosage per acre?",
    },
    # 3. Brown Spot
    {
        "id": 5,
        "disease": "Brown Spot",
        "question": "How much fertilizer should be applied per acre to paddy affected by Brown Spot?",
    },
    {
        "id": 6,
        "disease": "Brown Spot",
        "question": "Which fungicide should be used to control Brown Spot? What is the recommended quantity per acre?",
    },
    # 4. Sheath Blight
    {
        "id": 7,
        "disease": "Sheath Blight",
        "question": "How should fertilizer management be carried out for paddy affected by Sheath Blight? What is the recommended quantity per acre?",
    },
    {
        "id": 8,
        "disease": "Sheath Blight",
        "question": "Which fungicide should be used to control Sheath Blight? What is the recommended dosage per acre?",
    },
    # 5. Stem Borer / Dead Heart
    {
        "id": 9,
        "disease": "Stem Borer / Dead Heart",
        "question": "Which pesticide should be used for paddy showing Dead Heart symptoms? What is the recommended quantity per acre?",
    },
    {
        "id": 10,
        "disease": "Stem Borer / Dead Heart",
        "question": "Does paddy affected by Stem Borer require any fertilizer? If so, what is the recommended quantity per acre?",
    },
    # 6. Leaf Streak
    {
        "id": 11,
        "disease": "Leaf Streak",
        "question": "How much fertilizer should be applied per acre to paddy affected by Leaf Streak?",
    },
    {
        "id": 12,
        "disease": "Leaf Streak",
        "question": "What chemical treatment is recommended for Leaf Streak? What is the recommended dosage per acre?",
    },
    # 7. Leaf Scald
    {
        "id": 13,
        "disease": "Leaf Scald",
        "question": "Which fertilizer is suitable for paddy affected by Leaf Scald? What is the recommended quantity per acre?",
    },
    {
        "id": 14,
        "disease": "Leaf Scald",
        "question": "Which fungicide should be used to control Leaf Scald? What is the recommended dosage per acre?",
    },
    # 8. Downy Mildew
    {
        "id": 15,
        "disease": "Downy Mildew",
        "question": "How should fertilizer management be carried out for paddy affected by Downy Mildew? How much fertilizer should be applied per acre?",
    },
    {
        "id": 16,
        "disease": "Downy Mildew",
        "question": "Which fungicide is recommended for Downy Mildew? What is the recommended dosage per acre?",
    },
    # 9. Hispa
    {
        "id": 17,
        "disease": "Hispa",
        "question": "Which pesticide should be used if paddy is affected by Hispa? What is the recommended quantity per acre for spraying?",
    },
    {
        "id": 18,
        "disease": "Hispa",
        "question": "Does paddy affected by Hispa require any changes in fertilizer management? If so, how much fertilizer should be applied per acre?",
    },
    # 10. Tungro
    {
        "id": 19,
        "disease": "Tungro",
        "question": "How much fertilizer should be applied per acre to paddy affected by Tungro?",
    },
    {
        "id": 20,
        "disease": "Tungro",
        "question": "Which pesticide should be used to control Rice Tungro? What is the recommended dosage per acre?",
    },
]


def run_tests():
    print("==================================================================")
    print("STARTING LIVE Q&A ENDPOINT TESTING (20 QUESTIONS COVERING 10 DISEASES)")
    print("==================================================================")

    results = []

    for item in QUESTIONS:
        qid = item["id"]
        disease = item["disease"]
        question = item["question"]

        print(f"\n--- Testing Q{qid} [{disease}] ---")
        print(f"Question: {question}")

        resp = client.post("/qa", json={"question": question})
        status_code = resp.status_code

        if status_code == 200:
            data = resp.json()
            answer = data.get("answer", "")
            category = data.get("category", "")
            retrieved_sources = data.get("retrieved_sources", [])
            api_status = data.get("status", "success")
            is_grounded = data.get("is_grounded", False)
        else:
            answer = resp.text
            category = "error"
            retrieved_sources = []
            api_status = f"error_{status_code}"
            is_grounded = False

        print(f"HTTP Status: {status_code}")
        print(f"API Category: {category}")
        print(f"Answer snippet: {answer[:160]}...")
        print(f"Sources: {retrieved_sources}")

        results.append({
            "id": qid,
            "disease": disease,
            "question": question,
            "http_status": status_code,
            "api_status": api_status,
            "category": category,
            "answer": answer,
            "retrieved_sources": retrieved_sources,
            "is_grounded": is_grounded,
        })

    # Save raw results to json for detailed analysis
    output_json = BACKEND_DIR / "qa_20_questions_test_results.json"
    with open(output_json, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)

    print(f"\n✓ Successfully tested all 20 questions. Raw results saved to: {output_json}")
    return results


if __name__ == "__main__":
    run_tests()
