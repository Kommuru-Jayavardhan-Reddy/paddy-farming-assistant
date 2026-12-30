"""
Unit and API Integration Tests for Multilingual Advisory & Chat Translation
Covers:
1. Authentication enforcement on POST /api/advisory/translate (401/200)
2. Strict target_language validation ('en', 'te', 'ta', 'hi'; rejects unsupported with 422)
3. Protected numeric dosages, ratios, chemical formulas, and scientific names across all 13 diseases
4. Markdown structure preservation (**bold**, bullets, numbered items, \\n\\n) for AI chat messages
5. Backend LRU cache behavior across structured advisory and chat message requests
6. English identity fast-path without calling deep-translator
7. deep-translator GoogleTranslator primary + MyMemoryTranslator + Google GTX fallback
8. Graceful handling of upstream timeouts and rate limits (HTTP 503 JSON, no tracebacks)
"""

import asyncio
import sys
import uuid
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
from deep_translator.exceptions import RequestError, TooManyRequests
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.main import app
from app.core.dependencies import get_optional_user
from app.db.models.farmer import Farmer
from app.services.advisory_service import DISEASE_ADVISORY_DATA
from app.services.translation_service import (
    AdvisoryTranslationService,
    mask_protected_tokens,
    restore_protected_tokens,
)

client = TestClient(app)


def _sample_blb_payload(target_language: str = "te"):
    return {
        "target_language": target_language,
        "prediction_id": str(uuid.uuid4()),
        "disease_name": "Bacterial Leaf Blight",
        "status_label": "Disease Detected",
        "causal_organism": "Xanthomonas oryzae pv. oryzae (Bacterium)",
        "summary": (
            "Bacterial Leaf Blight causes wavy, water-soaked to yellow-orange lesions "
            "progressing down leaf blades with bacterial ooze beads."
        ),
        "fertilizer_items": [
            "Balanced nutrition prevents excessive leaf succulence.",
            "Baseline N-P-K: 40–48 kg N, 20–24 kg P2O5, 16–20 kg K2O per acre (equivalent to 100–120:50–60:40–50 kg/ha) in 3 splits.",
            "Potassium Application: Top-dress additional Potassium as MOP (Muriate of Potash, 60% K2O) @ 15 kg per acre to harden epidermal tissue and reduce disease spread.",
            "Zinc Application: Apply Zinc Sulfate (ZnSO4 21%) @ 10 kg/acre basally in zinc-deficient soils (apply separately from phosphate fertilizers).",
        ],
        "headings": {
            "disease_info": "Disease Information",
            "fertilizer_recommendation": "Fertilizer Recommendation",
            "causal_organism_prefix": "Causal Organism",
        },
    }


def _sample_chat_markdown() -> str:
    return (
        "**Fertilizer and Nutrient Management for Bacterial Leaf Blight (ICAR-IIRR Guidelines):**\n\n"
        "**Agronomic Role**: Balanced nutrition prevents excessive leaf succulence.\n\n"
        "**Recommended Practice & Per-Acre Quantities**:\n"
        "• Baseline N-P-K: 40–48 kg N, 20–24 kg P2O5, 16–20 kg K2O per acre "
        "(equivalent to 100–120:50–60:40–50 kg/ha) in 3 splits.\n"
        "• Potassium Application: Top-dress additional Potassium as MOP (Muriate of Potash, 60% K2O) "
        "@ 15 kg per acre to reduce disease spread.\n"
        "• Zinc Application: Apply Zinc Sulfate (ZnSO4 21%) @ 10 kg/acre basally.\n"
        "  - Dose per Acre: **6 g per acre**\n"
        "1. **Critical Precautions**: Never over-apply urea."
    )


class TestAdvisoryTranslation(unittest.TestCase):
    """Comprehensive verification for POST /api/advisory/translate and AdvisoryTranslationService."""

    def setUp(self):
        AdvisoryTranslationService.reset_instance()
        self.svc = AdvisoryTranslationService.get_instance()
        self.svc.clear_cache()
        self.mock_farmer = Farmer(
            id=uuid.uuid4(),
            username="test_farmer_tr",
            role="farmer",
            is_active=True,
        )

    def tearDown(self):
        app.dependency_overrides.clear()
        AdvisoryTranslationService.reset_instance()

    # -------------------------------------------------------------------------
    # 1. Optional-Auth Consistency & Invalid Bearer Token Rejection
    # -------------------------------------------------------------------------
    def test_01_optional_auth_consistency_and_rejects_invalid_token(self):
        """Invalid Bearer token is rejected with HTTP 401; missing auth matches /predict & /advisory."""
        app.dependency_overrides.clear()

        resp_bad_token = client.post(
            "/api/advisory/translate",
            json=_sample_blb_payload("te"),
            headers={"Authorization": "Bearer invalid.jwt.token"},
        )
        self.assertEqual(resp_bad_token.status_code, 401)

        def build_mock_translator(*args, **kwargs):
            inst = MagicMock()
            inst.translate.side_effect = lambda q: "\n".join(
                f"తెలుగు: {line}" for line in str(q).split("\n")
            )
            return inst

        with patch("app.services.translation_service.GoogleTranslator", side_effect=build_mock_translator):
            resp_anon = client.post("/api/advisory/translate", json=_sample_blb_payload("te"))
        self.assertEqual(resp_anon.status_code, 200)

    # -------------------------------------------------------------------------
    # 2. Strict Language & Input Validation
    # -------------------------------------------------------------------------
    def test_02_rejects_unsupported_target_language(self):
        """Unsupported language codes (e.g., 'fr', 'es', '') are rejected with HTTP 422."""
        app.dependency_overrides[get_optional_user] = lambda: self.mock_farmer

        for bad_lang in ("fr", "de", "es", "kn", "", "   "):
            resp = client.post("/api/advisory/translate", json=_sample_blb_payload(bad_lang))
            self.assertEqual(resp.status_code, 422, f"Expected 422 for lang={bad_lang!r}")

    def test_03_rejects_empty_translatable_content(self):
        """Requests with no translatable fields or text are rejected with HTTP 422."""
        app.dependency_overrides[get_optional_user] = lambda: self.mock_farmer
        resp = client.post(
            "/api/advisory/translate",
            json={"target_language": "te", "text": "   ", "fertilizer_items": [], "headings": {}},
        )
        self.assertEqual(resp.status_code, 422)

    # -------------------------------------------------------------------------
    # 3. English Identity Fast-Path
    # -------------------------------------------------------------------------
    def test_04_english_identity_skips_upstream_translator(self):
        """target_language='en' returns original advisory and chat text without calling deep-translator."""
        app.dependency_overrides[get_optional_user] = lambda: self.mock_farmer
        payload = _sample_blb_payload("en")
        payload["text"] = _sample_chat_markdown()
        payload["message_id"] = "msg_1"

        with patch("app.services.translation_service.GoogleTranslator") as mock_gt, \
             patch("app.services.translation_service.MyMemoryTranslator") as mock_mm:
            resp = client.post("/api/advisory/translate", json=payload)

        self.assertEqual(resp.status_code, 200)
        mock_gt.assert_not_called()
        mock_mm.assert_not_called()
        data = resp.json()
        self.assertEqual(data["target_language"], "en")
        self.assertEqual(data["provider"], "identity")
        self.assertEqual(data["message_id"], "msg_1")
        self.assertEqual(data["translated_text"], payload["text"])
        self.assertEqual(data["disease_name"], payload["disease_name"])
        self.assertEqual(data["summary"], payload["summary"])
        self.assertEqual(data["fertilizer_items"], payload["fertilizer_items"])

    # -------------------------------------------------------------------------
    # 4. Token Protection Across All 13 Diseases
    # -------------------------------------------------------------------------
    def test_05_token_protection_preserves_dosages_and_scientific_terms_across_all_diseases(self):
        """All chemical terms, dosages, ratios, and scientific names survive mask/restore verbatim."""
        required_tokens_blb = [
            "Xanthomonas oryzae pv. oryzae",
            "N-P-K",
            "40–48 kg N",
            "20–24 kg P2O5",
            "16–20 kg K2O",
            "100–120:50–60:40–50 kg/ha",
            "MOP",
            "60% K2O",
            "15 kg",
            "ZnSO4 21%",
            "10 kg/acre",
        ]

        blb = DISEASE_ADVISORY_DATA["bacterial_leaf_blight"]
        combined_blb = " ".join(
            [
                blb["causal_organism"],
                blb["summary"],
                blb["fertilizer_management"]["role_and_purpose"],
                *blb["fertilizer_management"]["recommended_practice"],
            ]
        )
        masked_blb, tokens_blb = mask_protected_tokens(combined_blb)
        restored_blb, missing_blb = restore_protected_tokens(masked_blb, tokens_blb)
        self.assertEqual(missing_blb, [])
        self.assertEqual(restored_blb, combined_blb)
        for expected_tok in required_tokens_blb:
            self.assertIn(expected_tok, tokens_blb, f"Token '{expected_tok}' must be protected!")

        for disease_key, entry in DISEASE_ADVISORY_DATA.items():
            texts = [
                entry.get("causal_organism", ""),
                entry.get("summary", ""),
                entry.get("fertilizer_management", {}).get("role_and_purpose", ""),
                *entry.get("fertilizer_management", {}).get("recommended_practice", []),
            ]
            for txt in texts:
                if not txt:
                    continue
                masked, toks = mask_protected_tokens(txt)
                restored, missing = restore_protected_tokens(masked, toks)
                self.assertEqual(missing, [], f"Missing tokens in {disease_key}: {missing}")
                self.assertEqual(restored, txt, f"Roundtrip mismatch in {disease_key}")

    # -------------------------------------------------------------------------
    # 5. Structured Cards + Backend Caching with deep-translator GoogleTranslator
    # -------------------------------------------------------------------------
    def test_06_dynamic_translation_and_backend_caching_with_google_translator(self):
        """Successful GoogleTranslator call preserves tokens and caches subsequent requests."""
        app.dependency_overrides[get_optional_user] = lambda: self.mock_farmer
        payload = _sample_blb_payload("te")

        def build_mock_translator(*args, **kwargs):
            inst = MagicMock()
            inst.translate.side_effect = lambda q: "\n".join(
                f"తెలుగు: {line}" for line in str(q).split("\n")
            )
            return inst

        with patch("app.services.translation_service.GoogleTranslator", side_effect=build_mock_translator) as mock_gt:
            resp1 = client.post("/api/advisory/translate", json=payload)
            self.assertEqual(resp1.status_code, 200)
            d1 = resp1.json()
            self.assertEqual(d1["target_language"], "te")
            self.assertEqual(d1["provider"], "google_translate")
            self.assertFalse(d1["cached"])
            self.assertEqual(len(d1["fertilizer_items"]), len(payload["fertilizer_items"]))
            self.assertIn("Xanthomonas oryzae pv. oryzae", d1["causal_organism"])
            self.assertIn("100–120:50–60:40–50 kg/ha", d1["fertilizer_items"][1])
            self.assertIn("60% K2O", d1["fertilizer_items"][2])
            self.assertIn("10 kg/acre", d1["fertilizer_items"][3])
            calls_after_first = mock_gt.call_count
            self.assertGreaterEqual(calls_after_first, 1)

            # Second identical call hits LRU cache cleanly
            resp2 = client.post("/api/advisory/translate", json=payload)
            self.assertEqual(resp2.status_code, 200)
            d2 = resp2.json()
            self.assertTrue(d2["cached"])
            self.assertEqual(d2["summary"], d1["summary"])
            self.assertEqual(mock_gt.call_count, calls_after_first)

    # -------------------------------------------------------------------------
    # 6. Markdown Chat Translation Preservation
    # -------------------------------------------------------------------------
    def test_07_chat_markdown_preserves_bold_bullets_numbering_and_dosages(self):
        """Markdown **bold**, bullets, numbered steps, newlines, and dosages remain intact."""
        app.dependency_overrides[get_optional_user] = lambda: self.mock_farmer
        md_text = _sample_chat_markdown()
        payload = {
            "target_language": "ta",
            "message_id": "chat_msg_42",
            "text": md_text,
        }

        def build_mock_translator(*args, **kwargs):
            inst = MagicMock()
            inst.translate.side_effect = lambda q: "\n".join(
                f"தமிழ்: {line}" for line in str(q).split("\n")
            )
            return inst

        with patch("app.services.translation_service.GoogleTranslator", side_effect=build_mock_translator):
            resp = client.post("/api/advisory/translate", json=payload)

        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["target_language"], "ta")
        self.assertEqual(data["message_id"], "chat_msg_42")
        translated = data["translated_text"]
        self.assertEqual(translated, data["text"])

        lines = translated.split("\n")
        self.assertTrue(lines[0].startswith("**") and lines[0].endswith(":**"))
        self.assertEqual(lines[1], "")  # Blank paragraph separator preserved
        self.assertTrue(lines[2].startswith("**") and ": " in lines[2])
        self.assertTrue(lines[5].startswith("• "))
        self.assertTrue(lines[8].startswith("  - ") and "**" in lines[8])
        self.assertTrue(lines[9].startswith("1. **"))

        for required_tok in (
            "ICAR-IIRR",
            "N-P-K",
            "40–48 kg N",
            "20–24 kg P2O5",
            "16–20 kg K2O",
            "100–120:50–60:40–50 kg/ha",
            "MOP",
            "60% K2O",
            "15 kg",
            "ZnSO4 21%",
            "10 kg/acre",
            "6 g",
        ):
            self.assertIn(required_tok, translated, f"Missing preserved token: {required_tok}")

    # -------------------------------------------------------------------------
    # 7. Auto Provider Fallback & Upstream Timeout/Failure Resilience
    # -------------------------------------------------------------------------
    def test_08_auto_provider_falls_back_to_mymemory_on_google_429(self):
        """When primary GoogleTranslator raises TooManyRequests, 'auto' falls back to MyMemoryTranslator."""
        app.dependency_overrides[get_optional_user] = lambda: self.mock_farmer
        payload = {
            "target_language": "hi",
            "message_id": "chat_msg_hi",
            "text": _sample_chat_markdown(),
        }

        def failing_google(*args, **kwargs):
            inst = MagicMock()
            inst.translate.side_effect = TooManyRequests()
            return inst

        def working_mymemory(*args, **kwargs):
            inst = MagicMock()
            inst.translate.side_effect = lambda q: f"हिन्दी: {q}"
            return inst

        with patch("app.services.translation_service.GoogleTranslator", side_effect=failing_google), \
             patch("app.services.translation_service.MyMemoryTranslator", side_effect=working_mymemory) as mock_mm:
            resp = client.post("/api/advisory/translate", json=payload)

        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["provider"], "mymemory")
        self.assertEqual(data["target_language"], "hi")
        self.assertIn("100–120:50–60:40–50 kg/ha", data["translated_text"])
        self.assertIn("60% K2O", data["translated_text"])
        self.assertGreater(mock_mm.call_count, 0)

    def test_09_upstream_timeout_and_error_return_503_cleanly(self):
        """Timeouts or request failures across all providers return clean HTTP 503 JSON."""
        app.dependency_overrides[get_optional_user] = lambda: self.mock_farmer

        def timeout_translator(*args, **kwargs):
            inst = MagicMock()
            inst.translate.side_effect = asyncio.TimeoutError("Timed out")
            return inst

        with patch("app.services.translation_service.GoogleTranslator", side_effect=timeout_translator), \
             patch("app.services.translation_service.MyMemoryTranslator", side_effect=timeout_translator), \
             patch(
                 "app.services.translation_service.httpx.AsyncClient.post",
                 new=AsyncMock(side_effect=httpx.TimeoutException("Timed out")),
             ):
            resp_timeout = client.post("/api/advisory/translate", json=_sample_blb_payload("ta"))
        self.assertEqual(resp_timeout.status_code, 503)
        self.assertIn("detail", resp_timeout.json())

        self.svc.clear_cache()

        def failing_translator(*args, **kwargs):
            inst = MagicMock()
            inst.translate.side_effect = RequestError()
            return inst

        with patch("app.services.translation_service.GoogleTranslator", side_effect=failing_translator), \
             patch("app.services.translation_service.MyMemoryTranslator", side_effect=failing_translator), \
             patch(
                 "app.services.translation_service.httpx.AsyncClient.post",
                 new=AsyncMock(side_effect=httpx.ConnectError("Network error")),
             ):
            resp_err = client.post(
                "/api/advisory/translate",
                json={"target_language": "hi", "text": "**Agronomic Role**: Keep nitrogen balanced."},
            )
        self.assertEqual(resp_err.status_code, 503)
        self.assertIn("detail", resp_err.json())

    def test_10_sanitizes_stray_foreign_indic_script_in_mymemory(self):
        """Stray non-target Indic words (e.g., Gujarati in Tamil) are dynamically converted."""
        app.dependency_overrides[get_optional_user] = lambda: self.mock_farmer
        payload = {
            "target_language": "ta",
            "disease_name": "Bacterial Leaf Blight",
            "summary": "Lesions progress down leaf blades.",
        }

        def failing_google(*args, **kwargs):
            inst = MagicMock()
            inst.translate.side_effect = TooManyRequests()
            return inst

        def fake_mymemory(source="en-GB", target="ta-IN", **kwargs):
            inst = MagicMock()

            def _tr(q):
                if source == "gu-IN" and target == "ta-IN":
                    return "நோக்கி"
                if "Lesions" in q:
                    return "அடிப்பகுதிய તરફ முன்னேறும்"
                return "பாக்டீரியல் இலைக்கருகல்"

            inst.translate.side_effect = _tr
            return inst

        with patch("app.services.translation_service.GoogleTranslator", side_effect=failing_google), \
             patch("app.services.translation_service.MyMemoryTranslator", side_effect=fake_mymemory):
            resp = client.post("/api/advisory/translate", json=payload)

        self.assertEqual(resp.status_code, 200)
        summary = resp.json()["summary"]
        self.assertIn("நோக்கி", summary)
        self.assertNotIn("તરફ", summary)

    def test_11_auto_provider_falls_back_to_google_gtx_when_both_deep_translators_fail(self):
        """When GoogleTranslator hits 429 and MyMemory hits quota/error, 'auto' uses Google GTX."""
        app.dependency_overrides[get_optional_user] = lambda: self.mock_farmer
        payload = {
            "target_language": "te",
            "message_id": "chat_msg_gtx",
            "text": _sample_chat_markdown(),
        }

        def failing_google(*args, **kwargs):
            inst = MagicMock()
            inst.translate.side_effect = TooManyRequests()
            return inst

        def quota_mymemory(*args, **kwargs):
            inst = MagicMock()
            inst.translate.return_value = "MYMEMORY WARNING: YOU USED ALL AVAILABLE FREE TRANSLATIONS"
            return inst

        async def fake_gtx_post(url, params=None, data=None, **kwargs):
            q = (data or {}).get("q", "")
            lines = [f"తెలుగు: {line}" for line in str(q).split("\n")]
            return httpx.Response(
                status_code=200,
                json=[[[("\n".join(lines)), str(q)]]],
            )

        with patch("app.services.translation_service.GoogleTranslator", side_effect=failing_google), \
             patch("app.services.translation_service.MyMemoryTranslator", side_effect=quota_mymemory), \
             patch("app.services.translation_service.httpx.AsyncClient.post", side_effect=fake_gtx_post):
            resp = client.post("/api/advisory/translate", json=payload)

        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["provider"], "google_gtx")
        self.assertEqual(data["target_language"], "te")
        self.assertIn("100–120:50–60:40–50 kg/ha", data["translated_text"])
        self.assertIn("60% K2O", data["translated_text"])
        self.assertIn("ZnSO4 21%", data["translated_text"])


if __name__ == "__main__":
    unittest.main()
