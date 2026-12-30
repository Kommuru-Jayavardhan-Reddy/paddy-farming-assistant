"""
Unit & API Integration Tests for Passwordless Farmer Login OTP Endpoints:
- POST /api/v1/auth/login/request-otp
- POST /api/v1/auth/login/resend-otp
- POST /api/v1/auth/login/verify-otp
"""

import sys
import uuid
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.main import app
from app.core.security import decode_access_token, hash_password
from app.db.models.farmer import Farmer, UserRole
from app.db.models.login_otp import LoginOTP
from app.db.session import get_db
from app.services.sms_service import SMSDispatchResult, SMSDeliveryError


class _FakeResult:
    def __init__(self, row=None):
        self._row = row

    def scalar_one_or_none(self):
        return self._row


class _FakeAsyncSession:
    def __init__(self, farmers):
        self.farmers = list(farmers)
        self.login_otps = {}
        self.added = []
        self.committed = 0

    def add(self, obj):
        self.added.append(obj)
        if isinstance(obj, LoginOTP):
            self.login_otps[obj.id] = obj

    async def commit(self):
        self.committed += 1

    async def rollback(self):
        pass

    async def close(self):
        pass

    async def execute(self, stmt):
        sql_text = str(stmt)
        params = stmt.compile().params

        if "UPDATE login_otps" in sql_text:
            for row in self.login_otps.values():
                if not row.is_used:
                    if "normalized_mobile" in params and row.normalized_mobile == params["normalized_mobile_1" if "normalized_mobile_1" in params else "normalized_mobile"]:
                        row.is_used = True
                    elif any(val == row.normalized_mobile for val in params.values()):
                        row.is_used = True
                    elif any(val == row.farmer_id for val in params.values()):
                        row.is_used = True
            return _FakeResult(None)

        if "FROM farmers" in sql_text:
            for val in params.values():
                for f in self.farmers:
                    if f.normalized_mobile == val or f.id == val or f.username == val:
                        return _FakeResult(f)
            return _FakeResult(None)

        if "FROM login_otps" in sql_text:
            for val in params.values():
                if val in self.login_otps:
                    return _FakeResult(self.login_otps[val])
            return _FakeResult(None)

        # Password reset OTP isolation check: login_otps sessions never exist in password_reset_otps
        return _FakeResult(None)


def _make_farmer(
    username="farmer_otp_1",
    mobile="+919876543210",
    role=UserRole.FARMER.value,
    is_active=True,
):
    return Farmer(
        id=uuid.uuid4(),
        username=username,
        password_hash=hash_password("ValidPass123!"),
        mobile_number=mobile,
        normalized_mobile=mobile,
        role=role,
        schema_name=None,
        encrypted_db_secret=None,
        full_name="Test OTP Farmer",
        farm_name="Delta Farms",
        village="Guntur",
        is_active=is_active,
    )


class TestLoginOTP(unittest.TestCase):
    def setUp(self):
        self.farmer = _make_farmer()
        self.admin = _make_farmer(
            username="admin_user",
            mobile="+919811112222",
            role=UserRole.ADMIN.value,
        )
        self.inactive_farmer = _make_farmer(
            username="inactive_farmer",
            mobile="+919833334444",
            is_active=False,
        )
        self.fake_db = _FakeAsyncSession([self.farmer, self.admin, self.inactive_farmer])

        async def _override_get_db():
            yield self.fake_db

        app.dependency_overrides[get_db] = _override_get_db
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.pop(get_db, None)

    def test_01_request_and_verify_login_otp_happy_path_single_use(self):
        sent_otps = []

        async def fake_send_otp(mobile, otp, purpose="verification", language="en"):
            sent_otps.append((mobile, otp, purpose, language))
            return SMSDispatchResult(success=True, provider="textbee", message_id="msg-1", dev_otp=None)

        with patch("app.api.auth.sms_service.send_otp", side_effect=fake_send_otp):
            req_res = self.client.post(
                "/api/v1/auth/login/request-otp",
                json={"mobile_number": "9876543210", "language": "te"},
            )

        self.assertEqual(req_res.status_code, 200)
        body = req_res.json()
        self.assertTrue(body["success"])
        self.assertIn("session_id", body)
        self.assertEqual(body["masked_mobile"], "+91987****210")
        self.assertIsNone(body["dev_otp"])
        self.assertEqual(len(sent_otps), 1)
        self.assertEqual(sent_otps[0][0], "+919876543210")
        self.assertEqual(sent_otps[0][2], "login")
        self.assertEqual(sent_otps[0][3], "te")
        otp_code = sent_otps[0][1]
        self.assertTrue(otp_code.isdigit() and len(otp_code) == 6)

        # Stored OTP in DB must be Argon2id hashed, never plaintext
        sess_uuid = uuid.UUID(body["session_id"])
        stored = self.fake_db.login_otps[sess_uuid]
        self.assertNotEqual(stored.otp_hash, otp_code)
        self.assertTrue(stored.otp_hash.startswith("$argon2"))

        # Verify Login OTP -> issues Farmer JWT
        ver_res = self.client.post(
            "/api/v1/auth/login/verify-otp",
            json={"session_id": body["session_id"], "otp": otp_code},
        )
        self.assertEqual(ver_res.status_code, 200)
        tok = ver_res.json()
        self.assertEqual(tok["role"], "farmer")
        self.assertEqual(tok["username"], "farmer_otp_1")
        claims = decode_access_token(tok["access_token"])
        self.assertEqual(claims["sub"], str(self.farmer.id))

        # Single-use guard: re-submitting same OTP/session must fail
        replay_res = self.client.post(
            "/api/v1/auth/login/verify-otp",
            json={"session_id": body["session_id"], "otp": otp_code},
        )
        self.assertEqual(replay_res.status_code, 400)

    def test_02_rejects_unregistered_invalid_admin_and_inactive_accounts(self):
        # Unregistered mobile -> 404
        r_unreg = self.client.post(
            "/api/v1/auth/login/request-otp",
            json={"mobile_number": "9999888877"},
        )
        self.assertEqual(r_unreg.status_code, 404)

        # Invalid phone format -> 422
        r_bad = self.client.post(
            "/api/v1/auth/login/request-otp",
            json={"mobile_number": "12345"},
        )
        self.assertEqual(r_bad.status_code, 422)

        # Admin account blocked from farmer OTP portal -> 403
        r_admin = self.client.post(
            "/api/v1/auth/login/request-otp",
            json={"mobile_number": "9811112222"},
        )
        self.assertEqual(r_admin.status_code, 403)

        # Inactive farmer -> 403
        r_inactive = self.client.post(
            "/api/v1/auth/login/request-otp",
            json={"mobile_number": "9833334444"},
        )
        self.assertEqual(r_inactive.status_code, 403)

    def test_03_wrong_otp_attempts_and_lockout_and_cross_purpose_isolation(self):
        sent = []

        async def fake_send_otp(mobile, otp, purpose="verification", language="en"):
            sent.append(otp)
            return SMSDispatchResult(success=True, provider="mock", dev_otp=otp)

        with patch("app.api.auth.sms_service.send_otp", side_effect=fake_send_otp):
            req_res = self.client.post(
                "/api/v1/auth/login/request-otp",
                json={"mobile_number": "9876543210"},
            )
        session_id = req_res.json()["session_id"]
        correct_otp = sent[0]
        wrong_otp = "000000" if correct_otp != "000000" else "111111"

        # Login OTP session must NOT work on forgot-password verify endpoint
        cross_res = self.client.post(
            "/api/v1/auth/verify-otp",
            json={"session_id": session_id, "otp": correct_otp},
        )
        self.assertEqual(cross_res.status_code, 400)

        # 5 wrong attempts lock out the session
        for i in range(5):
            bad_res = self.client.post(
                "/api/v1/auth/login/verify-otp",
                json={"session_id": session_id, "otp": wrong_otp},
            )
            self.assertEqual(bad_res.status_code, 400)

        # Even correct OTP is now rejected because max_attempts exhausted
        locked_res = self.client.post(
            "/api/v1/auth/login/verify-otp",
            json={"session_id": session_id, "otp": correct_otp},
        )
        self.assertEqual(locked_res.status_code, 400)

    def test_04_expired_otp_and_resend_cooldown(self):
        sent = []

        async def fake_send_otp(mobile, otp, purpose="verification", language="en"):
            sent.append(otp)
            return SMSDispatchResult(success=True, provider="mock", dev_otp=otp)

        with patch("app.api.auth.sms_service.send_otp", side_effect=fake_send_otp):
            req_res = self.client.post(
                "/api/v1/auth/login/request-otp",
                json={"mobile_number": "9876543210"},
            )
        session_id = req_res.json()["session_id"]
        sess_uuid = uuid.UUID(session_id)

        # Resend within 60s returns HTTP 429
        r_early = self.client.post(
            "/api/v1/auth/login/resend-otp",
            json={"session_id": session_id},
        )
        self.assertEqual(r_early.status_code, 429)

        # Advance last_resend_at past 60s cooldown -> resend succeeds with fresh OTP
        self.fake_db.login_otps[sess_uuid].last_resend_at = datetime.now(timezone.utc) - timedelta(seconds=65)
        with patch("app.api.auth.sms_service.send_otp", side_effect=fake_send_otp):
            r_resend = self.client.post(
                "/api/v1/auth/login/resend-otp",
                json={"session_id": session_id},
            )
        self.assertEqual(r_resend.status_code, 200)
        self.assertEqual(len(sent), 2)

        # Force expiration -> verify rejected cleanly with HTTP 400
        self.fake_db.login_otps[sess_uuid].expires_at = datetime.now(timezone.utc) - timedelta(seconds=10)
        r_exp = self.client.post(
            "/api/v1/auth/login/verify-otp",
            json={"session_id": session_id, "otp": sent[1]},
        )
        self.assertEqual(r_exp.status_code, 400)
        self.assertIn("expired", r_exp.json()["detail"].lower())

    def test_05_sms_gateway_failure_returns_503_and_invalidates_session(self):
        async def fake_failed_sms(mobile, otp, purpose="verification", language="en"):
            return SMSDispatchResult(success=False, provider="textbee", detail="TextBee returned HTTP 500")

        with patch("app.api.auth.sms_service.send_otp", side_effect=fake_failed_sms):
            res = self.client.post(
                "/api/v1/auth/login/request-otp",
                json={"mobile_number": "9876543210"},
            )
        self.assertEqual(res.status_code, 503)
        self.assertIn("SMS delivery failed", res.json()["detail"])
        # Created session was marked is_used=True so it cannot be verified later
        self.assertTrue(all(row.is_used for row in self.fake_db.login_otps.values()))


if __name__ == "__main__":
    unittest.main(verbosity=2)
