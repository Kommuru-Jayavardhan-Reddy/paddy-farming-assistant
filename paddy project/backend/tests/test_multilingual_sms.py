"""
Tests for Multilingual TextBee SMS Alerts across English ('en'), Telugu ('te'),
Tamil ('ta'), and Hindi ('hi'):
1. Login & Password-Reset OTP SMS templates in all 4 scripts preserving 6-digit code
2. Prediction SMS translation & safe fallback to English when translator fails
3. Buyer SMS endpoint schema validation & localized dispatch
"""

import asyncio
import os
import sys
import uuid
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from advisory.schemas.advisory_schemas import AdvisoryTranslateResponseSchema
from app.main import app
from app.core.dependencies import get_current_user
from app.db.models.farmer import Farmer, UserRole
from app.db.session import get_db
from app.services.sms_service import format_otp_sms, sms_service


class TestMultilingualSMS(unittest.TestCase):
    def test_01_otp_templates_preserve_digits_and_scripts(self):
        code = "482913"
        expected_ranges = {
            "en": ("Paddy Farming Assistant", 0x0041, 0x007A),
            "te": ("OTP", 0x0C00, 0x0C7F),
            "ta": ("OTP", 0x0B80, 0x0BFF),
            "hi": ("OTP", 0x0900, 0x097F),
        }
        for purpose in ("login", "verification"):
            for lang, (marker, low, high) in expected_ranges.items():
                text = format_otp_sms(code, purpose=purpose, language=lang)
                self.assertIn(code, text)
                if lang == "en":
                    self.assertIn(marker, text)
                else:
                    self.assertTrue(
                        any(low <= ord(ch) <= high for ch in text),
                        f"Expected native script chars for lang={lang}: {text}",
                    )

    def test_02_send_otp_respects_language_in_mock_and_textbee(self):
        async def run():
            sms_service.clear_dev_messages()
            with patch.dict(os.environ, {"SMS_PROVIDER": "mock", "DEV_OTP_ENABLED": "True"}):
                for lang in ("en", "te", "ta", "hi"):
                    res = await sms_service.send_otp("+919381602129", "123456", purpose="login", language=lang)
                    self.assertTrue(res.success)
                self.assertEqual(len(sms_service._sent_messages), 4)
                # Telugu message should contain Telugu script
                self.assertTrue(any(0x0C00 <= ord(c) <= 0x0C7F for c in sms_service._sent_messages[1]["message"]))
                # Tamil message should contain Tamil script
                self.assertTrue(any(0x0B80 <= ord(c) <= 0x0BFF for c in sms_service._sent_messages[2]["message"]))
                # Hindi message should contain Devanagari script
                self.assertTrue(any(0x0900 <= ord(c) <= 0x097F for c in sms_service._sent_messages[3]["message"]))

        asyncio.run(run())

    def test_03_prediction_sms_translates_and_falls_back_to_english(self):
        dispatched = []

        def capture_send(mobile, msg):
            dispatched.append(msg)
            return SimpleNamespace(success=True, provider="textbee", message_id="m1", detail="ok")

        async def fake_translate(req):
            return AdvisoryTranslateResponseSchema(
                target_language=req.target_language,
                language_label="Telugu",
                provider="test",
                translated_text="🌾 వరి వ్యవసాయ సహాయకుడు\n\nవ్యాధి: బ్లాస్ట్\nనమ్మకం: 94.5%",
            )

        # Success translation path
        with patch.object(sms_service, "send_textbee_sms", side_effect=capture_send), \
             patch("app.services.translation_service.AdvisoryTranslationService.translate_advisory", side_effect=fake_translate):
            sms_service.send_prediction_notification("+919381602129", "blast", 0.945, language="te")

        self.assertEqual(len(dispatched), 1)
        self.assertIn("94.5%", dispatched[0])
        self.assertTrue(any(0x0C00 <= ord(c) <= 0x0C7F for c in dispatched[0]))

        # Fallback path when translator fails -> must still dispatch original English SMS
        dispatched.clear()
        with patch.object(sms_service, "send_textbee_sms", side_effect=capture_send), \
             patch("app.services.translation_service.AdvisoryTranslationService.translate_advisory", side_effect=RuntimeError("Upstream down")):
            sms_service.send_prediction_notification("+919381602129", "blast", 0.945, language="ta")

        self.assertEqual(len(dispatched), 1)
        self.assertIn("PADDY FARMING ASSISTANT", dispatched[0])
        self.assertIn("94.5%", dispatched[0])

    def test_04_buyer_sms_route_multilingual_and_validation(self):
        farmer = Farmer(
            id=uuid.uuid4(),
            username="buyer_lang_farmer",
            normalized_mobile="+919381602129",
            role=UserRole.FARMER.value,
            is_active=True,
        )
        fake_db = MagicMock()

        async def _override_user():
            return farmer

        async def _override_db():
            yield fake_db

        app.dependency_overrides[get_current_user] = _override_user
        app.dependency_overrides[get_db] = _override_db
        try:
            client = TestClient(app)

            # Unsupported language -> 422
            bad_res = client.post(
                "/buyers/test-buyer/send-sms",
                json={"business_name": "Sri Sai Mills", "district": "Guntur", "language": "fr"},
            )
            self.assertEqual(bad_res.status_code, 422)

            # Supported Hindi dispatch -> translates and returns 200
            sent_texts = []

            def fake_textbee(mobile, msg):
                sent_texts.append(msg)
                return SimpleNamespace(success=True, provider="textbee", message_id="b-1", detail="ok")

            with patch.dict(os.environ, {"TEXTBEE_API_KEY": "dummy_test_key"}), \
                 patch.object(sms_service, "translate_sms_text", new=AsyncMock(return_value="🌾 हिंदी खरीदार विवरण")), \
                 patch.object(sms_service, "send_textbee_sms", side_effect=fake_textbee):
                ok_res = client.post(
                    "/buyers/test-buyer/send-sms",
                    json={"business_name": "Sri Sai Mills", "district": "Guntur", "language": "hi"},
                )

            self.assertEqual(ok_res.status_code, 200)
            body = ok_res.json()
            self.assertIn("Hindi", body["message"])
            self.assertEqual(len(sent_texts), 1)
            self.assertIn("हिंदी", sent_texts[0])
        finally:
            app.dependency_overrides.pop(get_current_user, None)
            app.dependency_overrides.pop(get_db, None)


if __name__ == "__main__":
    unittest.main(verbosity=2)
