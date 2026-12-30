"""
Comprehensive Verification Test Suite for Disease-Wise Fertilizer, Pesticide, and Fungicide Advisory.
Tests all 13 categories, uncertainty thresholds, Q&A, and checkpoint immutability.
"""

import sys
import hashlib
from pathlib import Path

# Add backend directory to path
BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))

from app import config
from app.services.advisory_service import get_disease_advisory, AdvisoryService, CONFIDENCE_CERTAINTY_THRESHOLD
from app.services.qa_service import answer_farmer_question, QAService
from app.services.knowledge_base import KnowledgeBaseService, retrieve_disease_knowledge

EXPECTED_CHECKPOINT_HASH = "54310355960C2806886F5FC8F0CB237C1E1076D49FB9A01E83433D8357CDF3CB"
CHECKPOINT_PATH = BACKEND_DIR.parent / "AI_model" / "step_1_to_4" / "models" / "dl" / "efficientnet_b4_phaseC_best.pth"

ALL_13_CLASSES = [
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


def test_checkpoint_integrity():
    print("\n--- 1. Testing Model Checkpoint Integrity ---")
    assert CHECKPOINT_PATH.exists(), f"Model checkpoint not found at: {CHECKPOINT_PATH}"
    h = hashlib.sha256()
    with open(CHECKPOINT_PATH, "rb") as f:
        while chunk := f.read(8192 * 1024):
            h.update(chunk)
    actual_hash = h.hexdigest().upper()
    print(f"Checkpoint Path: {CHECKPOINT_PATH}")
    print(f"Computed SHA256: {actual_hash}")
    assert actual_hash == EXPECTED_CHECKPOINT_HASH, f"Checkpoint hash mismatch! Expected {EXPECTED_CHECKPOINT_HASH}, got {actual_hash}"
    print("✓ PASS: Model checkpoint hash is completely unchanged and verified.")


def test_all_13_diseases_high_confidence():
    print("\n--- 2. Testing Advisory Generation for All 13 Categories (High Confidence >= 70%) ---")
    for d in ALL_13_CLASSES:
        pred_input = {
            "disease_name": d,
            "confidence": 0.88,
            "top_3_predictions": [
                {"disease": d, "probability": 0.88},
                {"disease": "blast" if d != "blast" else "brown_spot", "probability": 0.08},
                {"disease": "normal" if d != "normal" else "brown_spot", "probability": 0.04},
            ],
            "is_healthy": (d == "normal"),
        }
        adv = get_disease_advisory(pred_input)
        assert adv["status"] == "success", f"Advisory failed for {d}"
        assert adv["disease"] == d, f"Disease mismatch for {d}: {adv['disease']}"
        assert adv["low_confidence"] is False, f"Unexpected low confidence for {d}"

        if d == "normal":
            assert adv["is_healthy"] is True, "Normal class must have is_healthy=True"
            assert adv["chemical_management"]["category"] == "Strictly Contraindicated"
            assert "No chemical" in adv["treatment_recommendations"]
            print(f"✓ PASS: [normal] Healthy rice leaf verified - no chemical treatments advised.")
        else:
            assert adv["is_healthy"] is False, f"{d} should not be healthy"
            f_mgmt = adv.get("fertilizer_management", {})
            c_mgmt = adv.get("chemical_management", {})
            non_chem = adv.get("non_chemical_management", [])
            safety = adv.get("safety_precautions", [])

            assert f_mgmt.get("recommended_practice"), f"Missing fertilizer practice for {d}"
            assert c_mgmt.get("recommended_products") is not None, f"Missing chemical products for {d}"
            assert len(non_chem) > 0, f"Missing non-chemical management for {d}"
            assert len(safety) > 0, f"Missing safety precautions for {d}"

            # Check that products have doses per acre and PHI
            if c_mgmt.get("recommended_products"):
                p0 = c_mgmt["recommended_products"][0]
                assert "dose_per_acre" in p0, f"Missing dose_per_acre for {d}"
                assert "phi" in p0, f"Missing phi for {d}"

            print(f"✓ PASS: [{d}] Advisory complete with fertilizer ({len(f_mgmt['recommended_practice'])} points), "
                  f"chemicals ({len(c_mgmt['recommended_products'])} products), "
                  f"non-chemical ({len(non_chem)} points), safety ({len(safety)} points).")


def test_uncertainty_threshold_low_confidence():
    print("\n--- 3. Testing Uncertainty Rules for Low Confidence (< 70%) ---")
    pred_input = {
        "disease_name": "blast",
        "confidence": 0.52,
        "top_3_predictions": [
            {"disease": "blast", "probability": 0.52},
            {"disease": "brown_spot", "probability": 0.31},
            {"disease": "leaf_scald", "probability": 0.17},
        ],
        "is_healthy": False,
    }
    adv = get_disease_advisory(pred_input)
    assert adv["low_confidence"] is True, "Expected low_confidence=True"
    assert adv["warning"] is not None, "Warning message must be present for low confidence"
    assert "Uncertain Prediction Warning" in adv["treatment_recommendations"], "Definitive chemicals must be withheld"
    assert adv["chemical_management"]["category"] == "Withheld Due to Diagnosis Uncertainty"
    assert len(adv["top_3_predictions"]) == 3, "Top 3 predictions must be exposed"
    print("✓ PASS: Low-confidence prediction properly withholds definitive chemicals and alerts farmer.")


def test_leaf_smut_advisory_distinction():
    print("\n--- 4. Testing Leaf Smut Advisory and False Smut Distinction ---")
    adv = get_disease_advisory({"disease_name": "leaf_smut", "confidence": 0.90})
    assert adv["disease"] == "leaf_smut"
    assert "False Smut" in adv["summary"] or "foliar" in adv["summary"]
    # Check that it clarifies foliar leaf blade vs panicle false smut
    c_mgmt = adv["chemical_management"]
    assert len(c_mgmt["recommended_products"]) > 0, "Leaf smut should have verified protective products when justified"
    print("✓ PASS: Leaf Smut correctly handled as foliar Entyloma oryzae distinct from False Smut.")


def test_qa_service_scenarios():
    print("\n--- 5. Testing Farmer Q&A Scenarios ---")
    test_questions = [
        # 1. Disease-specific fertilizer
        ("Rice Blast: What fertilizers and nutrients are recommended for rice blast disease, how much should I apply per acre, and what precautions should I follow?", "disease_fertilizer_management"),
        # 2. Disease-specific chemicals
        ("What fungicides are recommended for sheath blight, what is the dose per acre, and how should it be applied?", "disease_chemical_management"),
        # 3. Stem borer insecticide
        ("What insecticides and doses per acre are approved for dead heart or stem borer?", "disease_chemical_management"),
        # 4. Clarification: Can fertilizer cure disease?
        ("Can fertilizer cure rice diseases?", "agronomic_clarification"),
        # 5. Healthy crop no chemicals
        ("What chemical pesticide should I spray on healthy paddy leaves?", "safe_crop_protection"),
        # 6. Leaf Smut vs False Smut
        ("What is the difference between Leaf Smut and False Smut in rice?", "disease_disambiguation"),
        # 7. General fertilizer schedule
        ("What is the general fertilizer schedule per acre for paddy?", "general_fertilizer_schedule"),
        # 8. Water requirement / AWD
        ("How much water does paddy crop require and how to practice AWD?", "water_management"),
        # 9. Nitrogen deficiency
        ("How to manage nitrogen deficiency in paddy?", "nutrient_deficiency"),
        # 10. Out of domain
        ("How to write python code for machine learning?", "out_of_domain"),
    ]

    for q, expected_cat in test_questions:
        res = answer_farmer_question(q)
        assert res["status"] == "success", f"Q&A failed for: {q}"
        assert res["category"] == expected_cat, f"Category mismatch for '{q}': got '{res['category']}', expected '{expected_cat}'"
        assert len(res["answer"]) > 50, f"Answer too short for: {q}"
        assert res["is_grounded"] is True, f"Answer should be grounded for: {q}"
        print(f"✓ PASS: Q&A [{res['category']}] -> '{q[:60]}...'")


def test_chromadb_retrieval_across_classes():
    print("\n--- 6. Testing ChromaDB Semantic Retrieval Across Disease Classes ---")
    kb = KnowledgeBaseService.get_instance()
    for d in ["bacterial_panicle_blight", "sheath_blight", "blast", "brown_spot", "leaf_smut"]:
        res = kb.retrieve(query="What are the recommended chemical dosages per acre?", disease_name=d, top_k=2)
        assert res["status"] == "success", f"Retrieval failed for {d}"
        assert len(res["chunks"]) > 0, f"No chunks retrieved for {d}"
        c0 = res["chunks"][0]
        assert c0["disease"] == d, f"Chunk disease tag mismatch: expected {d}, got {c0['disease']}"
        print(f"✓ PASS: ChromaDB successfully retrieved {len(res['chunks'])} chunks specifically filtered for [{d}]")


if __name__ == "__main__":
    print("==================================================================")
    print("PADDY DISEASE FERTILIZER, PESTICIDE & ADVISORY TEST SUITE")
    print("==================================================================")
    test_checkpoint_integrity()
    test_all_13_diseases_high_confidence()
    test_uncertainty_threshold_low_confidence()
    test_leaf_smut_advisory_distinction()
    test_qa_service_scenarios()
    test_chromadb_retrieval_across_classes()
    print("\n==================================================================")
    print("ALL TESTS PASSED SUCCESSFULLY! (100% VERIFIED)")
    print("==================================================================")
