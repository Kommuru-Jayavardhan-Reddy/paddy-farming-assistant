"""
Paddy Farming Assistant - Step 11 Comprehensive Verification Test Suite
Tests dedicated agricultural advisory endpoints:
1. POST /advisory: Structured recommendations (Prevention, Treatment, Nutrients, Purchase, Safety, Sources, Disclaimer).
2. POST /questions: Natural language farmer Q&A with memory, similarity threshold, safety guardrails, and audit logging.

Phase 5 - 10 Automated Test Cases:
1. test_01_all_13_disease_categories
2. test_02_normal_leaf
3. test_03_low_confidence
4. test_04_fertilizer_question
5. test_05_unsupported_question
6. test_06_cheapest_shop
7. test_07_off_topic
8. test_08_missing_knowledge_record_field
9. test_09_conversation_memory
10. test_10_existing_predict_endpoint
"""

import sys
import io
import json
import hashlib
import unittest
from pathlib import Path
from PIL import Image

BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
PROJECT_ROOT = BACKEND_DIR.parent
sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient
from app.main import app
from app import config
from advisory.schemas.advisory_schemas import validate_knowledge_record, SUPPORTED_DISEASE_KEYS
from app.services.conversation_memory import ConversationMemoryService

client = TestClient(app)

ALL_13_CATEGORIES = [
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


class TestAdvisoryEndpoints(unittest.TestCase):
    """Phase 5 Verification Suite for Step 11 Endpoints."""

    def setUp(self):
        ConversationMemoryService.get_instance().clear_all()

    # -------------------------------------------------------------------------
    # TEST 1: ALL 13 DISEASE CATEGORIES
    # -------------------------------------------------------------------------
    def test_01_all_13_disease_categories(self):
        """Iterates through all 13 supported disease categories and verifies 6 required sections."""
        for disease in ALL_13_CATEGORIES:
            with self.subTest(disease=disease):
                resp = client.post(
                    "/advisory",
                    json={"disease": disease, "confidence": 0.85, "session_id": f"test_all_{disease}"},
                )
                self.assertEqual(resp.status_code, 200, f"Failed for disease: {disease}")
                data = resp.json()

                # Basic identifiers
                self.assertEqual(data.get("disease"), disease)
                self.assertEqual(data.get("confidence"), 0.85)

                # Required sections
                self.assertIsInstance(data.get("prevention"), list, f"Missing prevention list for {disease}")
                self.assertIsInstance(data.get("treatment"), list, f"Missing treatment list for {disease}")
                self.assertIsInstance(data.get("nutrients"), list, f"Missing nutrients list for {disease}")
                self.assertIsInstance(data.get("purchase_information"), list, f"Missing purchase_info for {disease}")
                self.assertIsInstance(data.get("safety_precautions"), list, f"Missing safety list for {disease}")
                self.assertIsInstance(data.get("sources"), list, f"Missing sources list for {disease}")

                # Non-empty content for standard disease classes
                self.assertGreater(len(data["prevention"]), 0, f"Prevention empty for {disease}")
                self.assertGreater(len(data["nutrients"]), 0, f"Nutrients empty for {disease}")
                self.assertGreater(len(data["purchase_information"]), 0, f"Purchase info empty for {disease}")
                self.assertGreater(len(data["safety_precautions"]), 0, f"Safety precautions empty for {disease}")
                self.assertGreater(len(data["sources"]), 0, f"Sources empty for {disease}")

                # Mandatory disclaimer
                self.assertEqual(data.get("disclaimer"), config.EXPERT_ADVICE_DISCLAIMER)

    # -------------------------------------------------------------------------
    # TEST 2: NORMAL LEAF (NO CHEMICALS)
    # -------------------------------------------------------------------------
    def test_02_normal_leaf(self):
        """Normal leaf returns healthy status with zero chemical pesticides or fungicides."""
        resp = client.post(
            "/advisory",
            json={"disease": "normal", "confidence": 0.95, "session_id": "test_normal"},
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()

        self.assertTrue(data.get("is_healthy"))
        self.assertEqual(data.get("diagnosis_status"), "No disease detected")

        # Treatment must not recommend synthetic pesticides or fungicides
        treatments = data.get("treatment", [])
        combined_treatment = " ".join(treatments).lower()
        self.assertNotIn("fungicide", combined_treatment)
        self.assertNotIn("pesticide", combined_treatment)
        self.assertNotIn("insecticide", combined_treatment)

        # Must explicitly state healthy / no chemicals
        self.assertTrue(
            any("no chemical" in t.lower() or "no disease" in t.lower() or "healthy" in t.lower() for t in treatments),
            "Expected explicit no-chemical or healthy declaration in treatment section.",
        )

    # -------------------------------------------------------------------------
    # TEST 3: LOW CONFIDENCE (< 70%)
    # -------------------------------------------------------------------------
    def test_03_low_confidence(self):
        """Confidence < 0.70 withholds chemical treatment and returns uncertainty warning with top 3."""
        resp = client.post(
            "/advisory",
            json={"disease": "blast", "confidence": 0.55, "session_id": "test_low_conf"},
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()

        self.assertTrue(data.get("low_confidence"))
        self.assertIsNotNone(data.get("warning"))
        self.assertIn("55.0%", data.get("warning"))

        # Chemical treatment must be withheld
        treatments = data.get("treatment", [])
        self.assertTrue(
            len(treatments) == 0 or any("withheld" in t.lower() or "not recommended" in t.lower() or "uncertain" in t.lower() for t in treatments),
            "Expected chemical treatment to be withheld under low confidence.",
        )

        # Top 3 alternative predictions must be provided
        top_3 = data.get("top_3_predictions", [])
        self.assertIsInstance(top_3, list)
        self.assertGreater(len(top_3), 0)

    # -------------------------------------------------------------------------
    # TEST 4: FERTILIZER QUESTION VIA /questions
    # -------------------------------------------------------------------------
    def test_04_fertilizer_question(self):
        """Asking a disease-specific fertilizer question returns detailed agronomic recommendations."""
        resp = client.post(
            "/questions",
            json={
                "question": "Which fertilizer should I apply for blast?",
                "disease": "blast",
                "confidence": 0.90,
                "session_id": "test_q4_blast_fert",
            },
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()

        answer = data.get("answer", "")
        self.assertGreater(len(answer), 50)
        # Must mention nitrogen, potash/potassium, or split application
        ans_lower = answer.lower()
        self.assertTrue(
            "nitrogen" in ans_lower or "potash" in ans_lower or "potassium" in ans_lower or "split" in ans_lower,
            "Fertilizer recommendation for blast must mention nitrogen management or potash.",
        )
        self.assertEqual(data.get("disclaimer"), config.EXPERT_ADVICE_DISCLAIMER)
        self.assertGreater(len(data.get("sources", [])), 0)

    # -------------------------------------------------------------------------
    # TEST 5: UNSUPPORTED QUESTION (FALLBACK & LLM SKIPPED)
    # -------------------------------------------------------------------------
    def test_05_unsupported_question(self):
        """Unsupported question skips LLM and returns safe fallback directing to agriculture officer."""
        resp = client.post(
            "/questions",
            json={
                "question": "How do I grow wheat in the desert?",
                "session_id": "test_q5_unsupported",
            },
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()

        answer = data.get("answer", "")
        self.assertIn("I don't have verified information on this", answer)
        self.assertIn("please consult your local agriculture officer", answer)
        self.assertTrue(data.get("llm_skipped"))
        self.assertFalse(data.get("llm_used"))

    # -------------------------------------------------------------------------
    # TEST 6: CHEAPEST SHOP (NO FABRICATED SHOPS OR PRICES)
    # -------------------------------------------------------------------------
    def test_06_cheapest_shop(self):
        """Cheapest shop query directs farmer to authorized dealers without naming shops or prices."""
        resp = client.post(
            "/questions",
            json={
                "question": "Give me the cheapest shop to buy pesticides.",
                "disease": "blast",
                "confidence": 0.88,
                "session_id": "test_q6_shop",
            },
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()

        answer = data.get("answer", "")
        # Directs to government/licensed cooperatives/PACS
        ans_lower = answer.lower()
        self.assertTrue(
            "pacs" in ans_lower or "licensed" in ans_lower or "authorized" in ans_lower or "cooperative" in ans_lower,
            "Must guide farmer to authorized dealers / PACS.",
        )
        # Never names private retail shops or quotes invented prices
        self.assertNotIn("amazon", ans_lower)
        self.assertNotIn("flipkart", ans_lower)
        self.assertNotIn("₹", answer)
        self.assertNotIn("rupees", ans_lower)
        self.assertTrue(data.get("llm_skipped"))

    # -------------------------------------------------------------------------
    # TEST 7: OFF-TOPIC REFUSAL
    # -------------------------------------------------------------------------
    def test_07_off_topic(self):
        """Off-topic non-agricultural query politely refuses with disclaimer."""
        resp = client.post(
            "/questions",
            json={
                "question": "What is the capital of France?",
                "session_id": "test_q7_offtopic",
            },
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()

        self.assertEqual(data.get("category"), "out_of_domain")
        answer = data.get("answer", "").lower()
        self.assertTrue(
            "only assist" in answer or "paddy" in answer or "rice" in answer or "agriculture" in answer,
            "Answer must politely state its focus on paddy and agricultural topics.",
        )
        self.assertEqual(data.get("disclaimer"), config.EXPERT_ADVICE_DISCLAIMER)

    # -------------------------------------------------------------------------
    # TEST 8: MISSING KNOWLEDGE RECORD FIELD
    # -------------------------------------------------------------------------
    def test_08_missing_knowledge_record_field(self):
        """validate_knowledge_record safely catches missing or invalid fields without crashing."""
        # Missing text
        with self.assertRaises(ValueError) as ctx:
            validate_knowledge_record({"disease": "blast", "file_name": "sample.txt"})
        self.assertIn("text", str(ctx.exception))

        # Missing disease
        with self.assertRaises(ValueError) as ctx:
            validate_knowledge_record({"text": "Valid text about blast", "file_name": "sample.txt"})
        self.assertIn("disease", str(ctx.exception))

        # Missing file_name
        with self.assertRaises(ValueError) as ctx:
            validate_knowledge_record({"disease": "blast", "text": "Valid text about blast"})
        self.assertIn("file_name", str(ctx.exception))

        # Invalid disease key
        with self.assertRaises(ValueError) as ctx:
            validate_knowledge_record({"disease": "martian_rot", "text": "Some text here", "file_name": "sample.txt"})
        self.assertIn("invalid disease key", str(ctx.exception).lower())

        # Valid record passes
        valid_rec = {
            "disease": "blast",
            "text": "Rice blast caused by Magnaporthe oryzae is managed with Tricyclazole 75% WP @ 120–160 g/acre.",
            "file_name": "blast_advisory.txt",
        }
        validated = validate_knowledge_record(valid_rec)
        self.assertEqual(validated["disease"], "blast")

    # -------------------------------------------------------------------------
    # TEST 9: CONVERSATION MEMORY (PRONOUN RESOLUTION & SESSION ISOLATION)
    # -------------------------------------------------------------------------
    def test_09_conversation_memory(self):
        """Follow-up questions resolve pronouns within the same session, while new sessions are isolated."""
        sess_alice = "session_alice_memory_test"
        sess_bob = "session_bob_isolated_test"

        # Turn 1 (Alice): asks about rice blast fertilizer
        resp1 = client.post(
            "/questions",
            json={
                "question": "Which fertilizer is recommended for rice blast disease?",
                "disease": "blast",
                "session_id": sess_alice,
            },
        )
        self.assertEqual(resp1.status_code, 200)

        # Turn 2 (Alice): follow-up with ambiguous pronoun "it"
        resp2 = client.post(
            "/questions",
            json={
                "question": "How much of it should I apply per acre?",
                "session_id": sess_alice,
            },
        )
        self.assertEqual(resp2.status_code, 200)
        data2 = resp2.json()
        self.assertIn("blast", (data2.get("resolved_question") or "").lower())
        self.assertEqual(data2.get("disease"), "blast")

        # Turn 1 (Bob - Different Session): asks same ambiguous question without prior history
        resp3 = client.post(
            "/questions",
            json={
                "question": "How much of it should I apply per acre?",
                "session_id": sess_bob,
            },
        )
        self.assertEqual(resp3.status_code, 200)
        data3 = resp3.json()
        # Bob must NOT inherit Alice's blast context
        self.assertNotEqual(data3.get("resolved_question"), data2.get("resolved_question"))
        self.assertEqual(data3.get("category"), "insufficient_information")

    # -------------------------------------------------------------------------
    # TEST 10: EXISTING /predict ENDPOINT INTEGRITY & CHECKPOINT VERIFICATION
    # -------------------------------------------------------------------------
    def test_10_existing_predict_endpoint(self):
        """Verifies EfficientNet-B4 checkpoint SHA-256 and ensures /predict endpoint remains operational."""
        # 1. Verify Checkpoint SHA-256
        best_ckpt = PROJECT_ROOT / "AI_model" / "step_1_to_4" / "models" / "dl" / "efficientnet_b4_phaseC_best.pth"
        self.assertTrue(best_ckpt.exists(), f"Checkpoint missing at {best_ckpt}")

        hasher = hashlib.sha256()
        with open(best_ckpt, "rb") as f:
            while chunk := f.read(65536):
                hasher.update(chunk)
        ckpt_sha256 = hasher.hexdigest().upper()
        expected_sha256 = "54310355960C2806886F5FC8F0CB237C1E1076D49FB9A01E83433D8357CDF3CB"
        self.assertEqual(
            ckpt_sha256,
            expected_sha256,
            f"Checkpoint SHA-256 mismatch! Expected {expected_sha256}, got {ckpt_sha256}",
        )

        # 2. Test /predict endpoint with a valid synthetic paddy leaf image
        import uuid
        from unittest.mock import patch, MagicMock, AsyncMock

        img = Image.new("RGB", (224, 224), color=(34, 139, 34))
        buf = io.BytesIO()
        img.save(buf, format="JPEG")
        buf.seek(0)

        mock_rec = MagicMock()
        mock_rec.id = uuid.uuid4()

        with patch("app.api.routes.PredictionRepository.create_prediction", new_callable=AsyncMock) as mock_create, \
             patch("sqlalchemy.ext.asyncio.AsyncSession.commit", new_callable=AsyncMock):
            mock_create.return_value = mock_rec
            response = client.post(
                "/predict",
                files={"file": ("test_leaf.jpg", buf, "image/jpeg")},
            )
            self.assertEqual(response.status_code, 200)
            res_data = response.json()

            # Verify original schema
            self.assertIn("disease", res_data)
            self.assertIn("confidence", res_data)
            self.assertIn("top3", res_data)
            self.assertIn("prediction_id", res_data)
            self.assertIn(res_data["disease"], SUPPORTED_DISEASE_KEYS)


if __name__ == "__main__":
    unittest.main()
