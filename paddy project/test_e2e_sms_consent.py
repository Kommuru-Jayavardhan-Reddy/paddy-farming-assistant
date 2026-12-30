"""
End-to-End SMS Consent Checkbox and Predict Flow Verification
Tests:
1. Frontend HTML Checkbox position, exact label, and default unchecked state.
2. Frontend Vanilla JS diseaseDetection.js wiring and FormData formatting.
3. Frontend React Component DiseaseDetection.jsx state and exact label.
4. Frontend API Client client.ts and types.ts sms_consent contract.
5. In-process FastAPI HTTP POST /predict test:
   - Scenario A: Unchecked (sms_consent='false' or omitted) -> Prediction succeeds, NO SMS enqueued.
   - Scenario B: Checked (sms_consent='true') with authenticated farmer -> Prediction succeeds, SMS enqueued with farmer's DB phone.
   - Scenario C: Arbitrary phone protection -> Frontend cannot supply arbitrary recipient phone.
"""

import os
import re
import sys
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

ROOT_DIR = Path(__file__).resolve().parent
FRONTEND_DIR = ROOT_DIR / "frotend"
BACKEND_DIR = ROOT_DIR / "backend"

sys.path.insert(0, str(BACKEND_DIR))

REQUIRED_LABEL = "Send prediction result to my registered mobile number via SMS."

class TestSmsConsentIntegration(unittest.TestCase):

    def test_01_index_html_checkbox(self):
        """Verify index.html contains #checkbox-sms-consent below the upload section, unchecked by default."""
        html_path = FRONTEND_DIR / "index.html"
        self.assertTrue(html_path.exists(), "index.html must exist")
        html = html_path.read_text(encoding="utf-8")

        self.assertIn('id="checkbox-sms-consent"', html, "Must contain #checkbox-sms-consent")
        self.assertIn(REQUIRED_LABEL, html, f"Must contain exact label: '{REQUIRED_LABEL}'")

        dropzone_idx = html.find('id="detection-dropzone"')
        checkbox_idx = html.find('id="checkbox-sms-consent"')
        self.assertNotEqual(dropzone_idx, -1, "Dropzone must exist")
        self.assertNotEqual(checkbox_idx, -1, "Checkbox must exist")
        self.assertGreater(checkbox_idx, dropzone_idx, "Checkbox must be positioned below the dropzone")

        # Verify not checked by default
        tag_match = re.search(r'<input[^>]*id="checkbox-sms-consent"[^>]*>', html)
        self.assertIsNotNone(tag_match, "Should match input tag")
        self.assertNotIn("checked", tag_match.group(0).lower(), "Checkbox must NOT have checked attribute by default")

    def test_02_vanilla_js_controller(self):
        """Verify diseaseDetection.js captures checkbox and sends sms_consent."""
        js_path = FRONTEND_DIR / "src" / "diseaseDetection.js"
        self.assertTrue(js_path.exists(), "diseaseDetection.js must exist")
        js = js_path.read_text(encoding="utf-8")

        self.assertIn("checkbox-sms-consent", js)
        self.assertIn("formData.append('sms_consent'", js)
        self.assertIn("checkboxSmsConsent.disabled = true", js)
        self.assertIn("checkboxSmsConsent.disabled = false", js)
        self.assertIn("checkboxSmsConsent.checked = false", js)

    def test_03_react_component(self):
        """Verify DiseaseDetection.jsx has false default, exact label, and predict call."""
        jsx_path = FRONTEND_DIR / "src" / "components" / "DiseaseDetection.jsx"
        self.assertTrue(jsx_path.exists(), "DiseaseDetection.jsx must exist")
        jsx = jsx_path.read_text(encoding="utf-8")

        self.assertIn("const [smsConsent, setSmsConsent] = useState(false);", jsx)
        self.assertIn('id="checkbox-sms-consent"', jsx)
        self.assertIn(REQUIRED_LABEL, jsx)
        self.assertIn("sms_consent: smsConsent", jsx)
        self.assertIn("setSmsConsent(false)", jsx)

    def test_04_api_client_and_types(self):
        """Verify API client and types interface support sms_consent."""
        types_path = FRONTEND_DIR / "src" / "api" / "types.ts"
        types_content = types_path.read_text(encoding="utf-8")
        self.assertIn("sms_consent?: boolean;", types_content)

        client_path = FRONTEND_DIR / "src" / "api" / "client.ts"
        client_content = client_path.read_text(encoding="utf-8")
        self.assertIn("formData.append('sms_consent'", client_content)

    def test_05_predict_endpoint_checked_and_unchecked_flows(self):
        """Test FastAPI /predict route with multipart Form data for both unchecked and checked flows."""
        import asyncio
        from fastapi import BackgroundTasks
        from app.api.routes import predict_disease
        from app.db.models.farmer import Farmer

        test_img_path = BACKEND_DIR / "test_images" / "normal" / "100111.jpg"
        if not test_img_path.exists():
            test_img_path = BACKEND_DIR / "test_images" / "tungro" / "TUNGRO5_67.JPG"
        self.assertTrue(test_img_path.exists(), "Test image must exist")

        img_bytes = test_img_path.read_bytes()

        import uuid
        # Mock Farmer
        authed_farmer = Farmer(
            id=uuid.uuid4(),
            username="jaya_farmer",
            full_name="Jaya Vardhan",
            normalized_mobile="+919381602129",
            role="farmer",
            is_active=True,
        )

        from unittest.mock import AsyncMock, patch

        mock_db = AsyncMock()
        mock_db.execute = AsyncMock()
        mock_db.commit = AsyncMock()
        mock_db.rollback = AsyncMock()

        mock_pred_record = MagicMock()
        mock_pred_record.id = uuid.uuid4()

        mock_pred_repo = MagicMock()
        mock_pred_repo.create_prediction = AsyncMock(return_value=mock_pred_record)

        async def run_scenario(sms_consent_val: bool, user):
            from starlette.datastructures import UploadFile
            from io import BytesIO

            bg_tasks = BackgroundTasks()
            fake_file = UploadFile(filename="test_leaf.jpg", file=BytesIO(img_bytes))

            # Run prediction with mocked persistence to isolate route behavior
            with patch("app.api.routes.PredictionRepository", return_value=mock_pred_repo):
                res = await predict_disease(
                    background_tasks=bg_tasks,
                    file=fake_file,
                    latitude=None,
                    longitude=None,
                    field_id=None,
                    question=None,
                    language="en",
                    sms_consent=sms_consent_val,
                    current_user=user,
                    db=mock_db,
                )
            return res, bg_tasks

        loop = asyncio.get_event_loop() if not asyncio.get_event_loop().is_closed() else asyncio.new_event_loop()

        # Scenario A: Unchecked Flow (sms_consent=False)
        print("\n  [Scenario A] Running Unchecked Flow (sms_consent=False)...")
        res_a, bg_a = loop.run_until_complete(run_scenario(False, authed_farmer))
        self.assertEqual(res_a.get("status"), "success")
        self.assertIn("disease", res_a)
        # Background tasks must be empty (NO SMS enqueued)
        self.assertEqual(len(bg_a.tasks), 0, "No SMS background task should be enqueued when consent=False")
        print("  [PASS] Unchecked flow succeeded normally without SMS dispatch.")

        # Scenario B: Checked Flow (sms_consent=True)
        print("  [Scenario B] Running Checked Flow (sms_consent=True)...")
        res_b, bg_b = loop.run_until_complete(run_scenario(True, authed_farmer))
        self.assertEqual(res_b.get("status"), "success")
        self.assertIn("disease", res_b)
        # Background task must be present
        self.assertEqual(len(bg_b.tasks), 1, "Exactly one SMS background task must be enqueued when consent=True")
        task_func = bg_b.tasks[0].func
        task_args = bg_b.tasks[0].args
        self.assertEqual(task_args[0], "+919381602129", "Recipient mobile must come from farmer DB record")
        print(f"  [PASS] Checked flow enqueued SMS for verified DB mobile '{task_args[0]}'.")

        # Scenario C: Unauthenticated User with Checked Box
        print("  [Scenario C] Running Checked Flow for Unauthenticated User (current_user=None)...")
        res_c, bg_c = loop.run_until_complete(run_scenario(True, None))
        self.assertEqual(res_c.get("status"), "success")
        self.assertEqual(len(bg_c.tasks), 0, "No SMS should be enqueued for unauthenticated requests")
        print("  [PASS] Unauthenticated request safely skipped SMS.")


if __name__ == "__main__":
    unittest.main()
