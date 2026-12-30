"""
Step 8 Retrieval Test Suite: 20 Sample Farmer Questions
Tests semantic retrieval grounded strictly in the 13 paddy disease documents.
Evaluates accuracy across Symptoms, Fertilizers, Management, Prevention, and Treatment.
"""

import sys
import os
import json
from pathlib import Path

# Add paths
sys.path.insert(0, r"c:\paddy project")
sys.path.insert(0, r"c:\paddy project\backend")

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

from advisory import retrieve_disease_knowledge

TEST_QUESTIONS = [
    # Category 1: Disease Symptoms (4 questions)
    {
        "id": "Q01",
        "category": "Disease Symptoms",
        "disease": "tungro",
        "question": "What leaf color changes and growth symptoms occur on rice plants infected with tungro disease?",
        "expected_keywords": ["yellow", "discoloration", "stunt", "tiller"],
        "min_keyword_matches": 2,
    },
    {
        "id": "Q02",
        "category": "Disease Symptoms",
        "disease": "blast",
        "question": "What do leaf blast lesions look like on paddy leaves and collars?",
        "expected_keywords": ["spindle", "lesion", "collar", "halo", "spot"],
        "min_keyword_matches": 2,
    },
    {
        "id": "Q03",
        "category": "Disease Symptoms",
        "disease": "bacterial_leaf_streak",
        "question": "How do I recognize bacterial leaf streak lesions compared to narrow brown spot?",
        "expected_keywords": ["streak", "translucent", "narrow brown spot", "vein", "ooze"],
        "min_keyword_matches": 2,
    },
    {
        "id": "Q04",
        "category": "Disease Symptoms",
        "disease": "hispa",
        "question": "What visible feeding damage and streaks do rice hispa insects produce on the leaf blades?",
        "expected_keywords": ["scrape", "epidermis", "streak", "blotch", "tissues"],
        "min_keyword_matches": 2,
    },

    # Category 2: Fertilizer Recommendations (4 questions)
    {
        "id": "Q05",
        "category": "Fertilizer Recommendations",
        "disease": "blast",
        "question": "What are the nitrogen fertilizer recommendations for blast disease and should calcium silicate be applied?",
        "expected_keywords": ["nitrogen", "calcium silicate", "fertilizer", "split"],
        "min_keyword_matches": 2,
    },
    {
        "id": "Q06",
        "category": "Fertilizer Recommendations",
        "disease": "bacterial_leaf_blight",
        "question": "How does excessive nitrogen fertilizer affect bacterial leaf blight development in paddy?",
        "expected_keywords": ["nitrogen", "excess", "fertilizer", "susceptib"],
        "min_keyword_matches": 2,
    },
    {
        "id": "Q07",
        "category": "Fertilizer Recommendations",
        "disease": "brown_spot",
        "question": "What fertilizer and soil nutrient management helps reduce brown spot disease incidence?",
        "expected_keywords": ["soil fertility", "fertilizer", "calcium silicate", "nutrient", "potassium"],
        "min_keyword_matches": 2,
    },
    {
        "id": "Q08",
        "category": "Fertilizer Recommendations",
        "disease": "sheath_blight",
        "question": "How should farmers manage fertilizer application to avoid increasing sheath blight severity?",
        "expected_keywords": ["fertilizer", "nitrogen", "reasonable", "canopy"],
        "min_keyword_matches": 2,
    },

    # Category 3: Disease Management (4 questions)
    {
        "id": "Q09",
        "category": "Disease Management",
        "disease": "tungro",
        "question": "What cultural management practices control the spread of tungro disease and its green leafhopper vector?",
        "expected_keywords": ["resistant", "leafhopper", "stubble", "plow", "synchron"],
        "min_keyword_matches": 2,
    },
    {
        "id": "Q10",
        "category": "Disease Management",
        "disease": "bacterial_leaf_streak",
        "question": "What seed treatments and field management practices control bacterial leaf streak?",
        "expected_keywords": ["hot water", "seed", "copper", "resistant", "drain"],
        "min_keyword_matches": 2,
    },
    {
        "id": "Q11",
        "category": "Disease Management",
        "disease": "leaf_smut",
        "question": "What water management practices and seed treatments are recommended for false smut control?",
        "expected_keywords": ["alternate wetting and drying", "52", "seed", "nitrogen", "spray"],
        "min_keyword_matches": 2,
    },
    {
        "id": "Q12",
        "category": "Disease Management",
        "disease": "hispa",
        "question": "How can rice hispa infestation be controlled culturally before transplanting seedlings?",
        "expected_keywords": ["clip", "shoot", "sweep", "leaf", "tips"],
        "min_keyword_matches": 2,
    },

    # Category 4: Prevention (4 questions)
    {
        "id": "Q13",
        "category": "Prevention",
        "disease": "bacterial_leaf_blight",
        "question": "What is the most effective and reliable preventive method against bacterial leaf blight?",
        "expected_keywords": ["resistant", "varieties", "efficient", "reliable"],
        "min_keyword_matches": 2,
    },
    {
        "id": "Q14",
        "category": "Prevention",
        "disease": "normal",
        "question": "What disease-specific treatment, pesticide, or crop care is required for a healthy normal rice leaf?",
        "expected_keywords": ["treatment", "crop care", "agricultural", "pesticide"],
        "min_keyword_matches": 2,
    },
    {
        "id": "Q15",
        "category": "Prevention",
        "disease": "leaf_scald",
        "question": "How can farmers prevent leaf scald infection and what weed hosts should be controlled?",
        "expected_keywords": ["seed", "weed", "fungicide", "clean", "treatment"],
        "min_keyword_matches": 2,
    },
    {
        "id": "Q16",
        "category": "Prevention",
        "disease": "dead_heart",
        "question": "How can stem borer egg masses be removed to prevent dead heart damage prior to transplanting?",
        "expected_keywords": ["clip", "leaf tips", "seedlings", "egg", "transplant"],
        "min_keyword_matches": 2,
    },

    # Category 5: Treatment Information & Biology (4 questions)
    {
        "id": "Q17",
        "category": "Treatment & Thresholds",
        "disease": "dead_heart",
        "question": "What is the economic threshold level ETL for rice yellow stem borer damage?",
        "expected_keywords": ["threshold", "25%", "dead heart", "whitehead", "etl"],
        "min_keyword_matches": 2,
    },
    {
        "id": "Q18",
        "category": "Treatment & Thresholds",
        "disease": "downy_mildew",
        "question": "What pathogen causes rice downy mildew and how does it survive and spread in wet conditions?",
        "expected_keywords": ["sclerophthora", "oospores", "flooding", "downy", "temperature"],
        "min_keyword_matches": 2,
    },
    {
        "id": "Q19",
        "category": "Treatment & Thresholds",
        "disease": "sheath_blight",
        "question": "What fungal structures initiate sheath blight infection and how does Rhizoctonia solani survive?",
        "expected_keywords": ["sclerotia", "rhizoctonia", "soil", "water", "debris"],
        "min_keyword_matches": 2,
    },
    {
        "id": "Q20",
        "category": "Treatment & Thresholds",
        "disease": "brown_spot",
        "question": "What seed treatments and fungicide dips are recommended to treat brown spot infected seeds?",
        "expected_keywords": ["seed", "treatment", "fungicide", "hot water", "soak"],
        "min_keyword_matches": 2,
    },
]


def run_tests():
    print("==========================================================")
    print("STEP 8: RETRIEVAL ACCURACY TEST (20 FARMER QUESTIONS)")
    print("==========================================================")

    test_results = []
    correct_count = 0

    for idx, test in enumerate(TEST_QUESTIONS, 1):
        q_id = test["id"]
        category = test["category"]
        disease = test["disease"]
        question = test["question"]
        expected_kws = test["expected_keywords"]
        min_matches = test["min_keyword_matches"]

        print(f"\n[{q_id}/20] Category: {category} | Disease: {disease}")
        print(f"  Question: {question}")

        result = retrieve_disease_knowledge(question=question, disease_name=disease, top_k=3)

        status = result.get("status")
        chunks = result.get("chunks", [])
        retrieved_texts = [c.get("text", "") for c in chunks]
        combined_text = " ".join(retrieved_texts).lower()

        # Check keyword matches in retrieved chunks
        matched_kws = [kw for kw in expected_kws if kw.lower() in combined_text]
        is_passed = (
            status == "success"
            and len(chunks) > 0
            and len(matched_kws) >= min_matches
            and all(c.get("disease") == disease for c in chunks)
        )

        if is_passed:
            correct_count += 1
            print(f"  Result: PASSED ({len(chunks)} chunks, matched: {matched_kws})")
        else:
            print(f"  Result: FAILED (status={status}, chunks={len(chunks)}, matched={matched_kws})")

        top_chunk = chunks[0] if chunks else {}
        test_results.append({
            "test_id": q_id,
            "category": category,
            "disease": disease,
            "question": question,
            "status": "PASSED" if is_passed else "FAILED",
            "chunks_retrieved": len(chunks),
            "matched_keywords": matched_kws,
            "top_chunk_id": top_chunk.get("chunk_id", "N/A"),
            "top_chunk_source": top_chunk.get("source_file", "N/A"),
            "top_chunk_similarity": top_chunk.get("similarity_score", 0.0),
            "retrieved_snippet": (top_chunk.get("text", "")[:280] + "...") if top_chunk else "None",
        })

    accuracy = (correct_count / len(TEST_QUESTIONS)) * 100
    print("\n==========================================================")
    print(f"TEST SUMMARY: {correct_count}/{len(TEST_QUESTIONS)} Passed")
    print(f"Retrieval Accuracy: {accuracy:.2f}%")
    print("==========================================================")

    # Save JSON report
    report_data = {
        "step": 8,
        "title": "Searchable Knowledge Base Retrieval Accuracy Evaluation",
        "total_questions": len(TEST_QUESTIONS),
        "correctly_retrieved": correct_count,
        "retrieval_accuracy_percentage": accuracy,
        "embedding_model": "sentence-transformers/all-MiniLM-L6-v2",
        "chroma_collection": "paddy_disease_knowledge",
        "device": "cpu",
        "test_results": test_results,
    }

    report_json_path = Path(r"c:\paddy project\advisory\retrieval_test_report.json")
    report_json_path.parent.mkdir(parents=True, exist_ok=True)
    with open(report_json_path, "w", encoding="utf-8") as f:
        json.dump(report_data, f, indent=2)

    # Save Markdown report
    report_md_path = Path(r"c:\paddy project\advisory\retrieval_test_report.md")
    with open(report_md_path, "w", encoding="utf-8") as f:
        f.write("# Step 8: Knowledge Base Retrieval Evaluation Report\n\n")
        f.write(f"- **Embedding Model**: `sentence-transformers/all-MiniLM-L6-v2` (Local CPU)\n")
        f.write(f"- **Storage**: ChromaDB Persistent Store (`advisory/chroma_store/`)\n")
        f.write(f"- **Total Test Questions**: {len(TEST_QUESTIONS)}\n")
        f.write(f"- **Correctly Retrieved**: {correct_count}\n")
        f.write(f"- **Retrieval Accuracy**: **{accuracy:.1f}%**\n\n")
        f.write("## Detailed Test Results\n\n")
        f.write("| ID | Category | Disease | Status | Top Similarity | Source File | Snippet |\n")
        f.write("|---|---|---|---|---|---|---|\n")
        for t in test_results:
            clean_snip = t["retrieved_snippet"].replace("\n", " ").replace("|", "\\|")
            f.write(f"| {t['test_id']} | {t['category']} | `{t['disease']}` | **{t['status']}** | {t['top_chunk_similarity']} | {t['top_chunk_source']} | {clean_snip} |\n")

    print(f"Reports saved to:\n  - {report_json_path}\n  - {report_md_path}")
    return accuracy == 100.0


if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
