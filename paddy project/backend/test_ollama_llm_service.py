"""
Comprehensive Test Suite for Local LLM Service (Step 9 - Ollama Qwen2.5 3B)
Covers all 10 evaluation requirements:
1. Ollama connection check (online and offline handling)
2. Model availability check (installed vs missing)
3. Successful answer generation (with mocked Ollama response)
4. Answer generation with retrieved disease information
5. Missing retrieval information handling
6. Unsupported pesticide dosage questions (safety guardrail)
7. Disease-name routing accuracy (BLB vs Sheath Blight, Leaf Streak vs Brown Spot, Leaf Smut vs False Smut)
8. Low-confidence predictions (< 70% confidence)
9. Normal disease classification (healthy crop safety rule)
10. Ollama timeout and unavailable-service graceful fallback
"""

import sys
import unittest
from unittest.mock import patch, MagicMock
from pathlib import Path
import httpx

BACKEND_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient
from app.main import app
from app.services.llm_service import OllamaLLMService
from app.services.qa_service import QAService
from app.services.advisory_service import AdvisoryService

client = TestClient(app)


class TestOllamaLLMService(unittest.TestCase):
    """Unit and Integration Tests for Step 9 Ollama LLM Service."""

    def setUp(self):
        self.llm = OllamaLLMService.get_instance()
        self.qa = QAService.get_instance()
        self.advisory = AdvisoryService.get_instance()

    # -------------------------------------------------------------
    # 1. Ollama Connection Check
    # -------------------------------------------------------------
    def test_01_ollama_connection_check(self):
        """Test connection status reporting for both offline and online states."""
        # Test real connection (which handles offline safely)
        status = self.llm.check_connection()
        self.assertIn("connected", status)
        self.assertIn("url", status)
        self.assertEqual(status["url"], self.llm.base_url)

        # Mocked online connection
        with patch.object(self.llm.client, "get") as mock_get:
            mock_resp = MagicMock()
            mock_resp.status_code = 200
            mock_resp.json.return_value = {
                "models": [{"name": "qwen2.5:3b"}, {"name": "all-minilm"}]
            }
            mock_get.return_value = mock_resp

            online_status = self.llm.check_connection(force=True)
            self.assertTrue(online_status["connected"])
            self.assertIn("qwen2.5:3b", online_status["installed_models"])

        # Mocked offline connection (ConnectError)
        with patch.object(self.llm.client, "get", side_effect=httpx.ConnectError("Connection refused")):
            offline_status = self.llm.check_connection(force=True)
            self.assertFalse(offline_status["connected"])
            self.assertIn("Connection refused", offline_status["error"])

    # -------------------------------------------------------------
    # 2. Model Availability Check
    # -------------------------------------------------------------
    def test_02_model_availability_check(self):
        """Test model availability detection for installed vs missing models."""
        with patch.object(self.llm, "check_connection") as mock_conn:
            # Case A: qwen2.5:3b is installed
            mock_conn.return_value = {
                "connected": True,
                "url": "http://localhost:11434",
                "installed_models": ["qwen2.5:3b", "llama3:8b"],
                "error": None,
            }
            avail = self.llm.check_model_availability("qwen2.5:3b")
            self.assertTrue(avail["available"])
            self.assertIsNone(avail["error"])

            # Case B: model is missing
            avail_missing = self.llm.check_model_availability("nonexistent_model:latest")
            self.assertFalse(avail_missing["available"])
            self.assertIn("not found", avail_missing["error"])

            # Case C: Ollama daemon is offline
            mock_conn.return_value = {
                "connected": False,
                "url": "http://localhost:11434",
                "installed_models": [],
                "error": "Connection refused",
            }
            avail_offline = self.llm.check_model_availability("qwen2.5:3b")
            self.assertFalse(avail_offline["available"])
            self.assertFalse(avail_offline["connected"])

    # -------------------------------------------------------------
    # 3. Successful Answer Generation (Mocked Ollama)
    # -------------------------------------------------------------
    def test_03_successful_answer_generation(self):
        """Test successful grounded text generation via Ollama chat API."""
        with patch.object(self.llm, "check_connection", return_value={"connected": True, "installed_models": ["qwen2.5:3b"]}):
            with patch.object(self.llm, "check_model_availability", return_value={"available": True}):
                with patch.object(self.llm.client, "post") as mock_post:
                    mock_resp = MagicMock()
                    mock_resp.status_code = 200
                    mock_resp.json.return_value = {
                        "message": {
                            "role": "assistant",
                            "content": (
                                "**Recommendation for Rice Blast**:\n"
                                "Apply Tricyclazole 75% WP @ 120–160 g per acre in 200 liters of water.\n"
                                "**Timing**: Apply at early lesion appearance and repeat at heading stage.\n"
                                "**Precautions**: Pre-harvest interval is 30 days."
                            ),
                        }
                    }
                    mock_post.return_value = mock_resp

                    res = self.llm.generate_grounded_answer(
                        question="Which fungicide should be used to control Rice Blast?",
                        retrieved_context="Tricyclazole 75% WP @ 120–160 g/acre in 200 L water. PHI: 30 days.",
                        disease_name="Rice Blast",
                    )
                    self.assertTrue(res["success"])
                    self.assertTrue(res["llm_used"])
                    self.assertEqual(res["model"], "qwen2.5:3b")
                    self.assertIn("Tricyclazole 75% WP", res["answer"])
                    self.assertIn("120–160 g per acre", res["answer"])

    # -------------------------------------------------------------
    # 4. Answer Generation with Retrieved Disease Information
    # -------------------------------------------------------------
    def test_04_generation_with_retrieved_disease_info(self):
        """Verify prompt contains retrieved agricultural context and strict dosage details."""
        captured_payloads = []

        def mock_post_call(url, **kwargs):
            captured_payloads.append(kwargs.get("json", {}))
            mock_resp = MagicMock()
            mock_resp.status_code = 200
            mock_resp.json.return_value = {
                "message": {
                    "role": "assistant",
                    "content": "Hexaconazole 5% EC @ 400 ml/acre or Validamycin 3% L @ 400–500 ml/acre.",
                }
            }
            return mock_resp

        with patch.object(self.llm, "check_connection", return_value={"connected": True, "installed_models": ["qwen2.5:3b"]}):
            with patch.object(self.llm, "check_model_availability", return_value={"available": True}):
                with patch.object(self.llm.client, "post", side_effect=mock_post_call):
                    res = self.llm.generate_grounded_answer(
                        question="What fungicide for sheath blight?",
                        retrieved_context="Hexaconazole 5% EC @ 400 ml/acre. Validamycin 3% L @ 400-500 ml/acre.",
                        disease_name="Sheath Blight",
                    )
                    self.assertTrue(res["success"])
                    self.assertEqual(len(captured_payloads), 1)
                    user_msg = captured_payloads[0]["messages"][1]["content"]
                    self.assertIn("VERIFIED AGRICULTURAL CONTEXT", user_msg)
                    self.assertIn("Hexaconazole 5% EC @ 400 ml/acre", user_msg)
                    self.assertIn("Sheath Blight", user_msg)

    # -------------------------------------------------------------
    # 5. Missing Retrieval Information Handling
    # -------------------------------------------------------------
    def test_05_missing_retrieval_information(self):
        """Verify that unsupported/missing queries return unverified_knowledge disclaimer."""
        with patch("app.services.qa_service.retrieve_disease_knowledge") as mock_retrieve:
            mock_retrieve.return_value = {"chunks": []}
            resp = client.post("/qa", json={"question": "What is the yield of Martian cosmic rice variety X9?"})
            self.assertEqual(resp.status_code, 200)
            data = resp.json()
            self.assertEqual(data.get("category"), "unverified_knowledge")
            self.assertFalse(data.get("is_grounded"))
            self.assertIn("does not contain verified information", data.get("answer"))

    # -------------------------------------------------------------
    # 6. Unsupported Pesticide Dosage Questions (Safety Guardrail)
    # -------------------------------------------------------------
    def test_06_unsupported_pesticide_dosage_questions(self):
        """Verify system does not invent blanket chemical dosages for vague queries."""
        resp = client.post("/qa", json={"question": "how much fertilizer should i apply"})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data.get("category"), "insufficient_information")
        self.assertIn("additional details are required", data.get("answer").lower())
        self.assertIn("disclaimer", data)

    # -------------------------------------------------------------
    # 7. Disease-Name Routing Accuracy
    # -------------------------------------------------------------
    def test_07_disease_routing_accuracy(self):
        """Verify similar disease names are NOT confused."""
        # Sheath Blight vs BLB
        r_sb = client.post("/qa", json={"question": "Which fungicide should be used to control Sheath Blight?"})
        self.assertEqual(r_sb.status_code, 200)
        d_sb = r_sb.json()
        self.assertEqual(d_sb.get("category"), "disease_chemical_management")
        self.assertIn("Sheath Blight", d_sb.get("answer"))
        self.assertNotIn("Bacterial Leaf Blight", d_sb.get("answer"))

        # Leaf Streak vs Brown Spot
        r_ls = client.post("/qa", json={"question": "What chemical treatment is recommended for Leaf Streak?"})
        self.assertEqual(r_ls.status_code, 200)
        d_ls = r_ls.json()
        self.assertEqual(d_ls.get("category"), "disease_chemical_management")
        self.assertIn("Bacterial Leaf Streak", d_ls.get("answer"))
        self.assertNotIn("Brown Spot", d_ls.get("answer"))

        # Leaf Smut vs False Smut
        r_smut = client.post("/qa", json={"question": "What is the difference between Leaf Smut and False Smut in rice?"})
        self.assertEqual(r_smut.status_code, 200)
        d_smut = r_smut.json()
        self.assertEqual(d_smut.get("category"), "disease_disambiguation")
        self.assertIn("Leaf Smut", d_smut.get("answer"))
        self.assertIn("False Smut", d_smut.get("answer"))
        self.assertIn("foliar leaf blade", d_smut.get("answer").lower())

    # -------------------------------------------------------------
    # 8. Low-Confidence Prediction Handling
    # -------------------------------------------------------------
    def test_08_low_confidence_predictions(self):
        """Verify that predictions below 70% confidence trigger uncertainty warnings."""
        resp = client.post("/advisory", json={"disease_name": "blast", "confidence": 0.45})
        self.assertEqual(resp.status_code, 200)
        adv_res = resp.json()
        self.assertTrue(adv_res.get("low_confidence"))
        self.assertIn("warning", adv_res)
        self.assertIn("45", adv_res["warning"])
        self.assertEqual(len(adv_res["chemical_management"]["recommended_products"]), 0)

    # -------------------------------------------------------------
    # 9. Normal Disease Classification (No Chemicals Rule)
    # -------------------------------------------------------------
    def test_09_normal_disease_classification(self):
        """Verify healthy crop questions strictly prohibit chemical applications."""
        resp = client.post("/qa", json={"question": "Which pesticide should I spray on normal healthy paddy leaves?"})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data.get("category"), "safe_crop_protection")
        ans_lower = data.get("answer").lower()
        self.assertIn("no chemical pesticide or fungicide is recommended", ans_lower)
        self.assertIn("contraindicated", ans_lower)

    # -------------------------------------------------------------
    # 10. Ollama Timeout and Unavailable-Service Fallback Handling
    # -------------------------------------------------------------
    def test_10_ollama_timeout_and_unavailable_fallback(self):
        """Verify system seamlessly falls back to verified deterministic answer when Ollama is offline or times out."""
        # Case A: Ollama offline (connection refused)
        with patch.object(self.llm.client, "get", side_effect=httpx.ConnectError("Connection refused")):
            resp = client.post("/qa", json={"question": "How much fertilizer should be applied per acre to paddy affected by Bacterial Leaf Blight?"})
            self.assertEqual(resp.status_code, 200)
            data = resp.json()
            self.assertEqual(data.get("category"), "disease_fertilizer_management")
            self.assertTrue(data.get("is_grounded"))
            self.assertFalse(data.get("llm_used"))
            self.assertIn(data.get("llm_status"), ("ollama_unavailable", "fallback"))
            # Deterministic answer is fully returned
            self.assertIn("Bacterial Leaf Blight", data.get("answer"))
            self.assertIn("suspend nitrogen", data.get("answer").lower())

        # Case B: Ollama generation timeout
        with patch.object(self.llm, "check_connection", return_value={"connected": True, "installed_models": ["qwen2.5:3b"]}):
            with patch.object(self.llm, "check_model_availability", return_value={"available": True}):
                with patch.object(self.llm.client, "post", side_effect=httpx.TimeoutException("Generation timed out")):
                    resp = client.post("/qa", json={"question": "Which fungicide should be used to control Rice Blast? What is the recommended dosage per acre?"})
                    self.assertEqual(resp.status_code, 200)
                    data = resp.json()
                    self.assertEqual(data.get("category"), "disease_chemical_management")
                    self.assertTrue(data.get("is_grounded"))
                    self.assertFalse(data.get("llm_used"))
                    self.assertEqual(data.get("llm_status"), "timeout")
                    self.assertIn("Tricyclazole 75% WP", data.get("answer"))


if __name__ == "__main__":
    unittest.main()
