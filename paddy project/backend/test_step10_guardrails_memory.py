"""
Paddy Farming Assistant - Step 10 Comprehensive Verification Test Suite
Covers:
1. Retrieval Guardrails (no documents, low similarity, relevant documents, LLM skipped).
2. Answer Safety (missing dosage, safe fallback, healthy crop no-chemicals, low-confidence warning, off-topic refusal, mandatory disclaimer).
3. Conversation Memory (multi-turn follow-up resolution, fertilizer & chemical references, session isolation, history limit).
4. Advisory Logging (JSON Lines format, required fields, fallback reasons, resilience to write errors).
5. Existing Functionality (EfficientNet-B4 checkpoint verification, prediction certainty, routes).
"""

import sys
import json
import hashlib
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

BACKEND_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BACKEND_DIR.parent
sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient
from app.main import app
from app import config
from app.services.conversation_memory import ConversationMemoryService
from app.services.advisory_logger import AdvisoryLogger, log_advisory_interaction
from app.services.qa_service import QAService
from app.services.advisory_service import AdvisoryService

client = TestClient(app)


class TestStep10GuardrailsAndMemory(unittest.TestCase):
    """Rigorous evaluation of Step 10 requirements."""

    def setUp(self):
        self.memory = ConversationMemoryService.get_instance()
        self.memory.clear_all()
        self.qa = QAService.get_instance()
        self.advisory = AdvisoryService.get_instance()
        self.logger_service = AdvisoryLogger.get_instance()

    # =========================================================================
    # 1. RETRIEVAL GUARDRAILS
    # =========================================================================

    def test_01_retrieval_guardrail_no_documents_skips_llm(self):
        """When retrieval returns no documents, LLM must be skipped and safe fallback returned."""
        with patch("app.services.qa_service.retrieve_disease_knowledge") as mock_ret:
            mock_ret.return_value = {"chunks": []}
            with patch.object(self.qa.llm, "generate_grounded_answer") as mock_llm:
                resp = client.post(
                    "/qa",
                    json={"question": "What is the yield rate of AlphaCentauri alien paddy variety?", "session_id": "test_no_docs"},
                )
                self.assertEqual(resp.status_code, 200)
                data = resp.json()
                self.assertTrue(data.get("llm_skipped"))
                self.assertFalse(data.get("llm_used"))
                self.assertEqual(data.get("fallback_reason"), "no_documents_found")
                self.assertIn("verified information", data.get("answer"))
                self.assertIn(config.EXPERT_ADVICE_DISCLAIMER, data.get("answer"))
                mock_llm.assert_not_called()

    def test_02_retrieval_guardrail_low_similarity_skips_llm(self):
        """When top retrieval chunk has similarity below threshold, LLM must be skipped."""
        with patch("app.services.qa_service.retrieve_disease_knowledge") as mock_ret:
            # Low similarity below config.RAG_SIMILARITY_THRESHOLD (0.35)
            mock_ret.return_value = {
                "chunks": [
                    {"chunk_id": "c1", "text": "Unrelated text about tractors", "similarity_score": 0.18, "source_file": "tractors.txt"}
                ]
            }
            with patch.object(self.qa.llm, "generate_grounded_answer") as mock_llm:
                resp = client.post(
                    "/qa",
                    json={"question": "Tell me about quantum laser tractor engines in paddy fields", "session_id": "test_low_sim"},
                )
                self.assertEqual(resp.status_code, 200)
                data = resp.json()
                self.assertTrue(data.get("llm_skipped"))
                self.assertEqual(data.get("fallback_reason"), "low_retrieval_similarity")
                self.assertIn(config.EXPERT_ADVICE_DISCLAIMER, data.get("answer"))
                mock_llm.assert_not_called()

    def test_03_retrieval_guardrail_relevant_documents_proceeds(self):
        """When retrieval similarity meets threshold, response is grounded and processed."""
        resp = client.post(
            "/qa",
            json={"question": "What are the Good Agricultural Practices (GAP) to improve paddy yield?", "session_id": "test_relevant"},
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data.get("status"), "success")
        self.assertTrue(data.get("is_grounded"))
        self.assertIn("seedling", data.get("answer").lower())
        self.assertIn(config.EXPERT_ADVICE_DISCLAIMER, data.get("answer"))

    # =========================================================================
    # 2. ANSWER SAFETY & RULES
    # =========================================================================

    def test_04_mandatory_expert_advice_disclaimer(self):
        """Rule 6: Every response must contain 'This is guidance, not a substitute for expert advice.'"""
        test_queries = [
            "Which fungicide should be used to control Rice Blast?",
            "How much fertilizer should I apply?",
            "What should I do if brown spots appear on my paddy leaves?",
            "Can fertilizer cure bacterial leaf blight?",
            "Which pesticide should I spray on normal healthy paddy leaves?",
        ]
        for q in test_queries:
            resp = client.post("/qa", json={"question": q, "session_id": "test_disclaimer"})
            self.assertEqual(resp.status_code, 200)
            data = resp.json()
            self.assertIn(
                config.EXPERT_ADVICE_DISCLAIMER,
                data.get("answer"),
                f"Missing disclaimer for query: {q}",
            )

    def test_05_safe_crop_protection_healthy_leaves(self):
        """Healthy/normal leaves must strictly prohibit chemical pesticides and fungicides."""
        resp = client.post(
            "/qa",
            json={"question": "Which pesticide should I spray on healthy normal paddy leaves?", "session_id": "test_healthy"},
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data.get("category"), "safe_crop_protection")
        ans_lower = data.get("answer").lower()
        self.assertIn("no disease detected", ans_lower)
        self.assertIn("no chemical pesticide or fungicide is recommended", ans_lower)
        self.assertIn("contraindicated", ans_lower)
        self.assertIn(config.EXPERT_ADVICE_DISCLAIMER, data.get("answer"))

    def test_06_low_confidence_uncertainty_guardrail(self):
        """When prediction confidence is < 70%, chemical advice must be withheld with uncertainty warning."""
        resp = client.post(
            "/qa",
            json={
                "question": "Which chemical should I spray for this disease?",
                "detected_disease": "blast",
                "confidence": 0.52,
                "session_id": "test_low_conf",
            },
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data.get("category"), "low_confidence_uncertainty")
        self.assertTrue(data.get("llm_skipped"))
        self.assertIn("uncertain prediction warning", data.get("answer").lower())
        self.assertIn("52.0%", data.get("answer"))
        self.assertIn("definitive chemical treatment is not recommended", data.get("answer").lower())
        self.assertIn(config.EXPERT_ADVICE_DISCLAIMER, data.get("answer"))

    def test_07_off_topic_guardrail_with_disclaimer(self):
        """Unrelated non-agricultural questions must be politely refused with disclaimer."""
        off_topic_queries = [
            "Write a python script to parse json files",
            "Who won the cricket world cup?",
            "What is the price of bitcoin today?",
        ]
        for q in off_topic_queries:
            resp = client.post("/qa", json={"question": q, "session_id": "test_off_topic"})
            self.assertEqual(resp.status_code, 200)
            data = resp.json()
            self.assertEqual(data.get("category"), "out_of_domain")
            self.assertTrue(data.get("llm_skipped"))
            self.assertIn("paddy farming assistant", data.get("answer").lower())
            self.assertIn(config.EXPERT_ADVICE_DISCLAIMER, data.get("answer"))

    def test_08_insufficient_information_guardrail(self):
        """Blanket fertilizer inquiries without field/soil details prompt for required specifics."""
        resp = client.post(
            "/qa",
            json={"question": "how much fertilizer should i apply", "session_id": "test_blanket_fert"},
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data.get("category"), "insufficient_information")
        self.assertIn("additional details are required", data.get("answer").lower())
        self.assertIn(config.EXPERT_ADVICE_DISCLAIMER, data.get("answer"))

    # =========================================================================
    # 3. CONVERSATION MEMORY & MULTI-TURN RESOLUTION
    # =========================================================================

    def test_09_conversation_memory_followup_resolution(self):
        """Verifies multi-turn follow-up questions resolve anaphoric pronouns correctly."""
        session_id = "farmer_session_42"

        # Turn 1: Disease-specific inquiry
        r1 = client.post(
            "/qa",
            json={"question": "What fertilizer is suitable for blast disease?", "session_id": session_id},
        )
        self.assertEqual(r1.status_code, 200)
        d1 = r1.json()
        self.assertEqual(d1.get("category"), "disease_fertilizer_management")
        self.assertIn("Blast", d1.get("answer"))

        # Turn 2: Follow-up pronoun inquiry: "How much of it should I use per acre?"
        r2 = client.post(
            "/qa",
            json={"question": "How much of it should I use per acre?", "session_id": session_id},
        )
        self.assertEqual(r2.status_code, 200)
        d2 = r2.json()
        # Verify resolution augmented query with Blast and fertilizer
        self.assertIn("blast", d2.get("resolved_question", "").lower())
        self.assertEqual(d2.get("category"), "disease_fertilizer_management")
        self.assertIn("40–48 kg N", d2.get("answer"))

        # Turn 3: Follow-up precaution inquiry: "What precautions should I follow?"
        r3 = client.post(
            "/qa",
            json={"question": "What precautions should I follow?", "session_id": session_id},
        )
        self.assertEqual(r3.status_code, 200)
        d3 = r3.json()
        self.assertIn("blast", d3.get("resolved_question", "").lower())
        self.assertIn("nitrogen", d3.get("answer").lower())

    def test_10_conversation_memory_session_isolation(self):
        """Verifies Session A context does NOT leak into Session B."""
        session_a = "farmer_alice_session"
        session_b = "farmer_bob_session"

        # Alice asks about Sheath Blight
        client.post(
            "/qa",
            json={"question": "Which fungicide should be used to control Sheath Blight?", "session_id": session_a},
        )

        # Bob asks an anaphoric follow-up without prior context in his session
        r_bob = client.post(
            "/qa",
            json={"question": "How much of it should I use per acre?", "session_id": session_b},
        )
        self.assertEqual(r_bob.status_code, 200)
        d_bob = r_bob.json()

        # Bob's session has no history of Sheath Blight!
        self.assertNotIn("sheath blight", d_bob.get("resolved_question", "").lower())
        # Bob receives the safe insufficient information guidance because no disease was known
        self.assertEqual(d_bob.get("category"), "insufficient_information")

    def test_11_conversation_memory_sliding_window_limit(self):
        """Verifies history length is constrained by CONVERSATION_HISTORY_LIMIT."""
        session_id = "test_window_limit"
        limit = config.CONVERSATION_HISTORY_LIMIT

        for i in range(limit + 3):
            self.memory.add_turn(
                session_id=session_id,
                question=f"Question {i}",
                resolved_question=f"Resolved Question {i}",
                answer=f"Answer {i}",
                disease="blast",
                topic="fertilizer",
            )

        history = self.memory.get_history(session_id)
        self.assertEqual(len(history), limit)
        self.assertEqual(history[-1].question, f"Question {limit + 2}")

    # =========================================================================
    # 4. STRUCTURED ADVISORY AUDIT LOGGING
    # =========================================================================

    def test_12_structured_logging_records_interaction(self):
        """Verifies questions and answers are appended to advisory_interactions.jsonl with required fields."""
        log_path = config.ADVISORY_LOG_DIR / "advisory_interactions.jsonl"
        session_id = "audit_logging_test_session"

        resp = client.post(
            "/qa",
            json={"question": "What is the recommended fertilizer schedule for paddy per acre?", "session_id": session_id},
        )
        self.assertEqual(resp.status_code, 200)

        # Verify log file exists and contains our session
        self.assertTrue(log_path.exists())
        found = False
        with open(log_path, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                record = json.loads(line)
                if record.get("session_id") == session_id:
                    found = True
                    self.assertIn("timestamp", record)
                    self.assertIn("question", record)
                    self.assertIn("final_response", record)
                    self.assertIn("has_chemical_or_fertilizer_info", record)
                    self.assertTrue(record.get("has_chemical_or_fertilizer_info"))
                    break
        self.assertTrue(found, "Log record for session not found in advisory_interactions.jsonl")

    def test_13_logging_resilience_to_write_failures(self):
        """Verifies that an unhandled write error in the logger never crashes the Q&A or /predict API."""
        with patch("builtins.open", side_effect=IOError("Simulated disk write permission error")):
            # Logger method should gracefully return False and not raise
            success = log_advisory_interaction(
                session_id="err_session",
                question="What is blast?",
                final_response="Blast guidance",
            )
            self.assertFalse(success)

            # API call must still succeed and return 200
            resp = client.post(
                "/qa",
                json={"question": "What is the difference between Leaf Smut and False Smut in rice?", "session_id": "err_session"},
            )
            self.assertEqual(resp.status_code, 200)
            data = resp.json()
            self.assertEqual(data.get("category"), "disease_disambiguation")

    # =========================================================================
    # 5. EXISTING FUNCTIONALITY & MODEL INTEGRITY
    # =========================================================================

    def test_14_efficientnet_checkpoint_integrity(self):
        """Verifies that the EfficientNet-B4 best checkpoint was NOT overwritten, modified, or retrained."""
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
            f"Checkpoint SHA-256 hash mismatch! Expected {expected_sha256}, got {ckpt_sha256}",
        )

    def test_15_health_endpoints_remain_operational(self):
        """Verifies that /health, /health/model, and /classes remain fully operational."""
        r_health = client.get("/health")
        self.assertEqual(r_health.status_code, 200)
        self.assertEqual(r_health.json().get("status"), "healthy")

        r_model = client.get("/health/model")
        self.assertEqual(r_model.status_code, 200)
        self.assertIn(r_model.json().get("status"), ("ready", "not_loaded"))
        self.assertTrue(r_model.json().get("checkpoint_available"))


        r_classes = client.get("/classes")
        self.assertEqual(r_classes.status_code, 200)
        self.assertEqual(len(r_classes.json().get("classes", [])), 13)


if __name__ == "__main__":
    unittest.main()
