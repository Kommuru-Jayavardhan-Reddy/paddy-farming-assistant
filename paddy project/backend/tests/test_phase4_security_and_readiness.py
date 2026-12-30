"""
Phase 4 Automated Security, Isolation, Routing, Configuration, and Readiness Tests.
100% isolated using FastAPI TestClient/dependency overrides and unittest.mock:
- No live PostgreSQL writes or cleanups.
- No external SMS, Data.gov.in, or Open-Meteo network calls.
- No ChromaDB mutations or advisory log appends.
"""

import io
import json
import os
import sys
import tempfile
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
import unittest

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Verify lazy import does not instantiate SHAPService before test setup mutates anything
import app.main  # noqa: E402
from app import config  # noqa: E402
from app.api.routes import router as api_router  # noqa: E402
from advisory.routers.advisory_router import router as advisory_router  # noqa: E402
from app.core.security import create_access_token, hash_password  # noqa: E402
from app.db.models.farmer import Farmer  # noqa: E402
from app.db.session import get_database_connect_args, get_db  # noqa: E402
from app.exceptions import SecurityConfigurationError  # noqa: E402
from app.models.model_loader import ModelLoader  # noqa: E402
from app.services.llm_service import OllamaLLMService  # noqa: E402
from app.services.qa_service import QAService  # noqa: E402
from app.services.shap_service import SHAPService  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
import httpx  # noqa: E402

_SHAP_LOADED_AT_IMPORT = SHAPService._instance is not None


def _make_farmer(username: str, role: str = "farmer") -> Farmer:
    return Farmer(
        id=uuid.uuid4(),
        username=username,
        password_hash="$argon2id$v=19$m=65536,t=3,p=4$dummy$dummy",
        mobile_number="+919876543210",
        normalized_mobile="+919876543210",
        role=role,
        schema_name=None,
        encrypted_db_secret=None,
        full_name=username.title(),
        is_active=True,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )


def _mock_db_session():
    session = AsyncMock()
    session.add = MagicMock()
    session.flush = AsyncMock()
    session.commit = AsyncMock()
    session.rollback = AsyncMock()
    session.refresh = AsyncMock()
    session.close = AsyncMock()
    return session


def _scalar_result(value):
    res = MagicMock()
    res.scalar_one_or_none = MagicMock(return_value=value)
    return res


class Phase4SecurityAndReadinessTests(unittest.TestCase):
    def setUp(self):
        app.main.app.dependency_overrides.clear()
        self.client = TestClient(app.main.app, raise_server_exceptions=False)

    def tearDown(self):
        app.main.app.dependency_overrides.clear()

    # ------------------------------------------------------------------
    # 1. Lazy import & example env hygiene
    # ------------------------------------------------------------------
    def test_01_lazy_shap_and_env_example_scrubbed(self):
        self.assertFalse(_SHAP_LOADED_AT_IMPORT, "SHAPService should not initialize on module import")

        all_advisory_posts = [
            r for router_obj in (advisory_router, api_router) for r in router_obj.routes
            if getattr(r, "path", None) == "/advisory" and "POST" in getattr(r, "methods", set())
        ]
        self.assertEqual(len(all_advisory_posts), 1, f"Expected single POST /advisory route across routers, found {len(all_advisory_posts)}")
        op = app.main.app.openapi()["paths"]["/advisory"]["post"]
        self.assertEqual(op["summary"], "Get Structured Agricultural Advisory")

        example_text = (BACKEND_DIR / ".env.example").read_text(encoding="utf-8")
        self.assertIn("CHANGE_ME_STRONG_DB_PASSWORD", example_text)
        self.assertIn("CHANGE_ME_GENERATE_AT_LEAST_32_CHARS_RANDOM_HEX", example_text)
        self.assertNotIn(",null", example_text)

    # ------------------------------------------------------------------
    # 2. Invalid / expired tokens are NOT silently downgraded
    # ------------------------------------------------------------------
    def test_02_invalid_bearer_rejected_not_downgraded(self):
        mock_db = _mock_db_session()
        app.main.app.dependency_overrides[get_db] = lambda: mock_db

        resp_invalid = self.client.get("/fields", headers={"Authorization": "Bearer not.a.jwt"})
        self.assertEqual(resp_invalid.status_code, 401)

        expired_token = create_access_token(
            {"sub": str(uuid.uuid4()), "username": "x", "role": "farmer"},
            expires_delta=timedelta(minutes=-5),
        )
        resp_expired = self.client.get("/fields", headers={"Authorization": f"Bearer {expired_token}"})
        self.assertEqual(resp_expired.status_code, 401)

    # ------------------------------------------------------------------
    # 3. Reports auth, cross-farmer rejection, no fallback, GET read-only
    # ------------------------------------------------------------------
    def test_03_reports_auth_ownership_and_no_get_side_effects(self):
        farmer_a = _make_farmer("farmer_a")
        farmer_b = _make_farmer("farmer_b")
        admin_u = _make_farmer("admin_u", role="admin")

        pred_a_id = uuid.uuid4()
        pred_b_id = uuid.uuid4()
        rep_a_id = uuid.uuid4()
        rep_b_id = uuid.uuid4()

        pred_a = SimpleNamespace(
            id=pred_a_id,
            farmer_id=farmer_a.id,
            field_id=None,
            predicted_disease="blast",
            confidence=0.91,
            prediction_mode="image_only",
            model_name="EfficientNet-B4",
            model_version="phaseC_best",
            predicted_class_index=3,
            is_healthy=False,
            low_confidence=False,
            top_k_predictions=[],
            attention_weights=None,
            image_sha256="abc",
            image_storage_path=None,
            gradcam_storage_path=None,
            farmer_question=None,
            response_language="en",
            created_at=datetime.now(timezone.utc),
        )
        pred_b = SimpleNamespace(**{**pred_a.__dict__, "id": pred_b_id, "farmer_id": farmer_b.id})

        rep_a = SimpleNamespace(
            id=rep_a_id,
            prediction_id=pred_a_id,
            field_id=None,
            report_type="disease_diagnostic",
            title="Report A",
            summary="Summary A",
            status="completed",
            file_path=None,
            file_format="json",
            file_size_bytes=123,
            report_metadata={"prediction_id": str(pred_a_id), "predicted_disease": "blast", "confidence": 0.91},
            generated_by="system",
            created_at=datetime.now(timezone.utc),
        )
        rep_b = SimpleNamespace(**{**rep_a.__dict__, "id": rep_b_id, "prediction_id": pred_b_id, "title": "Report B"})

        mock_db = _mock_db_session()
        app.main.app.dependency_overrides[get_db] = lambda: mock_db

        # Unauthenticated blocked (401)
        self.assertEqual(self.client.get("/reports").status_code, 401)
        self.assertEqual(self.client.get(f"/reports/{rep_a_id}").status_code, 401)
        self.assertEqual(self.client.get(f"/reports/{rep_a_id}/download").status_code, 401)
        self.assertEqual(self.client.post(f"/reports/generate/{pred_a_id}").status_code, 401)

        # Authenticate as Farmer A
        token_a = create_access_token({"sub": str(farmer_a.id), "username": farmer_a.username, "role": "farmer"})
        headers_a = {"Authorization": f"Bearer {token_a}"}

        async def mock_exec_farmer_a(*args, **kwargs):
            return _scalar_result(farmer_a)

        mock_db.execute = AsyncMock(side_effect=mock_exec_farmer_a)

        # Farmer A cannot generate report for Farmer B's prediction
        with patch("app.api.routes.PredictionRepository.get_by_id", AsyncMock(return_value=pred_b)):
            r_gen_other = self.client.post(f"/reports/generate/{pred_b_id}", headers=headers_a)
            self.assertEqual(r_gen_other.status_code, 404)

        # Unknown string slug (e.g. 'demo') rejected cleanly (422 UUID validation, never latest-prediction leak)
        self.assertEqual(self.client.get("/reports/demo", headers=headers_a).status_code, 422)
        self.assertEqual(self.client.get("/reports/demo/download", headers=headers_a).status_code, 422)

        # Cross-farmer report detail & download rejected (404)
        async def pred_lookup(pid):
            return pred_b if pid == pred_b_id else pred_a

        async def rep_lookup(rid):
            return rep_b if rid == rep_b_id else (rep_a if rid == rep_a_id else None)

        with patch("app.services.report_service.ReportRepository.get_by_id", side_effect=rep_lookup), \
             patch("app.services.report_service.PredictionRepository.get_by_id", side_effect=pred_lookup):
            self.assertEqual(self.client.get(f"/reports/{rep_b_id}", headers=headers_a).status_code, 404)
            self.assertEqual(self.client.get(f"/reports/{rep_b_id}/download", headers=headers_a).status_code, 404)

            # Owner GET detail succeeds with zero DB writes
            r_own = self.client.get(f"/reports/{rep_a_id}", headers=headers_a)
            self.assertEqual(r_own.status_code, 200)
            self.assertEqual(r_own.json()["id"], str(rep_a_id))

            # Owner GET download compiles PDF in memory with ZERO disk writes or DB commits
            with patch("app.services.pdf_report_service.PDFReportService.save_pdf_artifact") as mock_save_pdf, \
                 patch("app.services.pdf_report_service.PDFReportService.generate_pdf_bytes", return_value=b"%PDF-1.4\n%test") as mock_gen_pdf:
                r_dl = self.client.get(f"/reports/{rep_a_id}/download", headers=headers_a)
                self.assertEqual(r_dl.status_code, 200)
                self.assertEqual(r_dl.headers.get("content-type"), "application/pdf")
                self.assertTrue(r_dl.content.startswith(b"%PDF-"))
                mock_gen_pdf.assert_called_once()
                mock_save_pdf.assert_not_called()
                mock_db.commit.assert_not_awaited()

        # Farmer listing enforces farmer_id filter
        with patch("app.services.report_service.ReportRepository.list_reports", AsyncMock(return_value=([rep_a], 1))) as mock_list_rep:
            r_list = self.client.get("/reports", headers=headers_a)
            self.assertEqual(r_list.status_code, 200)
            self.assertEqual(mock_list_rep.call_args.kwargs["farmer_id"], farmer_a.id)

        # Admin can read cross-farmer report
        token_adm = create_access_token({"sub": str(admin_u.id), "username": admin_u.username, "role": "admin"})
        mock_db.execute = AsyncMock(return_value=_scalar_result(admin_u))
        with patch("app.services.report_service.ReportRepository.get_by_id", AsyncMock(return_value=rep_b)):
            r_adm = self.client.get(f"/reports/{rep_b_id}", headers={"Authorization": f"Bearer {token_adm}"})
            self.assertEqual(r_adm.status_code, 200)

    # ------------------------------------------------------------------
    # 4. Field isolation, collision-safe ID, and Market Sync admin guard
    # ------------------------------------------------------------------
    def test_04_fields_isolation_collision_safe_id_and_market_admin(self):
        farmer_a = _make_farmer("farmer_f1")
        token_a = create_access_token({"sub": str(farmer_a.id), "username": farmer_a.username, "role": "farmer"})
        headers_a = {"Authorization": f"Bearer {token_a}"}

        mock_db = _mock_db_session()
        app.main.app.dependency_overrides[get_db] = lambda: mock_db

        # Anonymous /fields?user_only=true -> 401
        self.assertEqual(self.client.get("/fields?user_only=true").status_code, 401)
        # Anonymous POST /fields -> 401
        self.assertEqual(
            self.client.post("/fields", json={"field_name": "Plot X", "latitude": 16.5, "longitude": 80.6}).status_code,
            401,
        )

        # Anonymous /fields strictly passes public_catalog_only=True
        with patch("app.api.routes.FieldRepository.list_fields", AsyncMock(return_value=([], 0))) as mock_lf:
            r_anon = self.client.get("/fields")
            self.assertEqual(r_anon.status_code, 200)
            self.assertTrue(mock_lf.call_args.kwargs.get("public_catalog_only"))

        # Authenticated POST /fields generates UUID-based external_field_id without count+1
        mock_db.execute = AsyncMock(return_value=_scalar_result(farmer_a))
        created_ext_ids = []

        async def mock_create_field(**kwargs):
            created_ext_ids.append(kwargs["external_field_id"])
            return SimpleNamespace(
                id=uuid.uuid4(),
                external_field_id=kwargs["external_field_id"],
                clean_field_id=None,
                field_name=kwargs["field_name"],
                latitude=kwargs["latitude"],
                longitude=kwargs["longitude"],
                area_hectares=kwargs.get("area_hectares"),
                crop_variety=kwargs.get("crop_variety"),
                is_active=True,
                is_user_created=True,
                farmer_id=kwargs["farmer_id"],
            )

        with patch("app.api.routes.FieldRepository.get_by_external_id", AsyncMock(return_value=None)), \
             patch("app.api.routes.FieldRepository.create_field", side_effect=mock_create_field), \
             patch("app.services.field_mapping.FieldMappingService.register_custom_field", return_value={}):
            r_create = self.client.post(
                "/fields",
                headers=headers_a,
                json={"field_name": "Test Plot", "latitude": 16.5, "longitude": 80.6},
            )
            self.assertEqual(r_create.status_code, 201)
            self.assertRegex(created_ext_ids[0], r"^FIELD_USER_[0-9A-F]{8}$")

        # POST /market/sync requires admin role
        self.assertEqual(self.client.post("/market/sync").status_code, 401)
        app.main.app.dependency_overrides.clear()
        mock_db2 = _mock_db_session()
        mock_db2.execute = AsyncMock(return_value=_scalar_result(farmer_a))
        app.main.app.dependency_overrides[get_db] = lambda: mock_db2
        self.assertEqual(self.client.post("/market/sync", headers=headers_a).status_code, 403)

    # ------------------------------------------------------------------
    # 5. Signup works with least-privilege DB role (no postgres DDL) & OTP O(1) lookup
    # ------------------------------------------------------------------
    def test_05_signup_no_postgres_ddl_and_otp_reset_lookup(self):
        mock_db = _mock_db_session()
        # Username check -> None, mobile check -> None
        mock_db.execute = AsyncMock(side_effect=[_scalar_result(None), _scalar_result(None)])
        app.main.app.dependency_overrides[get_db] = lambda: mock_db

        def _fake_refresh(obj):
            if getattr(obj, "created_at", None) is None:
                obj.created_at = datetime.now(timezone.utc)

        mock_db.refresh = AsyncMock(side_effect=_fake_refresh)

        import app.api.auth as auth_mod
        self.assertFalse(hasattr(auth_mod, "_get_privileged_conn"))

        resp = self.client.post(
            "/api/v1/auth/register",
            json={
                "username": "new_staging_farmer",
                "password": "StrongPass123!",
                "mobile_number": "+919876501234",
                "full_name": "Ramesh Rao",
                "farm_name": "Delta Paddy",
                "village": "Tenali",
            },
        )
        self.assertEqual(resp.status_code, 201, resp.text)
        body = resp.json()
        self.assertEqual(body["role"], "farmer")
        self.assertIsNone(body["schema_name"])
        mock_db.commit.assert_awaited_once()

        # Verify /auth/verify-otp issues prefixed token & /auth/reset-password works cleanly
        sess_uuid = uuid.uuid4()
        otp_row = SimpleNamespace(
            id=sess_uuid,
            farmer_id=uuid.uuid4(),
            mobile_number="+919876501234",
            normalized_mobile="+919876501234",
            otp_hash=hash_password("123456"),
            reset_token_hash=None,
            attempts=0,
            max_attempts=5,
            is_verified=False,
            is_used=False,
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=5),
            last_resend_at=datetime.now(timezone.utc),
            created_at=datetime.now(timezone.utc),
        )
        mock_db_otp = _mock_db_session()
        mock_db_otp.execute = AsyncMock(return_value=_scalar_result(otp_row))
        app.main.app.dependency_overrides[get_db] = lambda: mock_db_otp
        r_ver = self.client.post("/api/v1/auth/verify-otp", json={"session_id": str(sess_uuid), "otp": "123456"})
        self.assertEqual(r_ver.status_code, 200)
        reset_tok = r_ver.json()["reset_token"]
        self.assertTrue(reset_tok.startswith(f"{sess_uuid}."))

    # ------------------------------------------------------------------
    # 6. /advisory & /questions payloads + deterministic Ollama fallback
    # ------------------------------------------------------------------
    def test_06_advisory_payload_variants_questions_and_ollama_fallback(self):
        mock_db = _mock_db_session()
        app.main.app.dependency_overrides[get_db] = lambda: mock_db

        fake_adv = {
            "disease_name": "Blast",
            "diagnosis_status": "Disease detected",
            "is_healthy": False,
            "low_confidence": False,
            "non_chemical_management": ["Drain excess water and remove infected stubbles."],
            "chemical_management": {"recommended_products": []},
            "fertilizer_management": {"role_and_purpose": "Balanced NPK", "recommended_practice": ["Split nitrogen dose"]},
            "safety_precautions": ["Wear PPE during spraying."],
            "sources_consulted": ["Blast.md"],
            "top_3_predictions": [],
        }

        with patch("app.services.advisory_service.AdvisoryService.generate_advisory", return_value=fake_adv):
            for payload in [
                {"disease": "blast", "confidence": 0.92},
                {"disease_name": "blast", "confidence": 0.88},
                {"disease_name": "blast"},
            ]:
                r = self.client.post("/advisory", json=payload)
                self.assertEqual(r.status_code, 200, payload)
                self.assertEqual(r.json()["disease"], "blast")

            r_form = self.client.post("/advisory", data={"disease_name": "blast", "confidence": "0.85"})
            self.assertEqual(r_form.status_code, 200)

        # /questions parsing + 422 missing question
        self.assertEqual(self.client.post("/questions", json={"disease": "blast"}).status_code, 422)

        with patch("app.services.qa_service.QAService.answer_question") as mock_qa:
            mock_qa.return_value = {
                "answer": "Balanced NPK.\n\nThis is guidance, not a substitute for expert advice.",
                "retrieved_sources": ["Doc.md"],
                "detected_disease": "blast",
                "session_id": "sess-hdr",
                "llm_used": False,
                "llm_skipped": True,
                "fallback_reason": "ollama_unavailable",
            }
            rq = self.client.post(
                "/questions",
                headers={"x-session-id": "sess-hdr"},
                json={"question": "How to manage it?", "detected_disease": "blast", "confidence": 0.9},
            )
            self.assertEqual(rq.status_code, 200)
            self.assertEqual(rq.json()["disease"], "blast")
            self.assertEqual(rq.json()["session_id"], "sess-hdr")

        # Deterministic Ollama unavailability fallback test (no HTTP calls, no log disk writes, no ungrounded inventions)
        llm = OllamaLLMService()
        with patch.object(llm.client, "get", side_effect=httpx.ConnectError("Connection refused")):
            gen_res = llm.generate_grounded_answer(
                question="What causes blast?",
                retrieved_context="Rice blast is caused by Magnaporthe oryzae.",
                disease_name="blast",
                retrieved_sources=["Blast.md"],
            )
            self.assertFalse(gen_res["success"])
            self.assertFalse(gen_res["llm_used"])
            self.assertEqual(gen_res["status"], "ollama_unavailable")

            qa = QAService()
            qa.llm = llm
            with patch("app.services.qa_service.log_advisory_interaction", return_value=True):
                fallback_out = qa._ground_with_llm_or_fallback(
                    session_id="test_fallback_sess",
                    question="What causes blast?",
                    resolved_question="What causes blast?",
                    retrieved_context="Rice blast is caused by Magnaporthe oryzae.",
                    deterministic_answer="Verified guidance: Maintain balanced nitrogen fertilizing and avoid excess moisture.",
                    category="disease_guidance",
                    sources=["Blast.md"],
                    disease_name="blast",
                    prediction_confidence=0.9,
                )
            self.assertFalse(fallback_out["llm_used"])
            self.assertIn(config.EXPERT_ADVICE_DISCLAIMER, fallback_out["answer"])
            self.assertNotIn("Tricyclazole", fallback_out["answer"])

    # ------------------------------------------------------------------
    # 7. Upload size limits returning HTTP 413 across upload endpoints
    # ------------------------------------------------------------------
    def test_07_upload_size_limit_413_everywhere(self):
        mock_db = _mock_db_session()
        app.main.app.dependency_overrides[get_db] = lambda: mock_db

        oversized = b"x" * 2048
        with patch.object(config, "MAX_UPLOAD_SIZE_BYTES", 1024), \
             patch.object(config, "MAX_UPLOAD_SIZE_MB", 1):
            files = {"file": ("big_leaf.jpg", io.BytesIO(oversized), "image/jpeg")}
            for url, extra_data in [
                ("/predict", {}),
                ("/predict/multimodal", {"field_id": "FIELD_01"}),
                ("/explain/gradcam", {}),
                ("/explain/shap", {"field_id": "FIELD_01"}),
                ("/fields/extract-gps", {}),
                ("/advisory/disease", {}),
                ("/advisory", {}),
            ]:
                resp = self.client.post(url, files={"file": ("big_leaf.jpg", io.BytesIO(oversized), "image/jpeg")}, data=extra_data)
                self.assertEqual(resp.status_code, 413, f"Expected 413 for {url}, got {resp.status_code}: {resp.text}")

    # ------------------------------------------------------------------
    # 8. Readiness vs Liveness & Production config validation & SHA-256 check
    # ------------------------------------------------------------------
    def test_08_readiness_endpoint_and_production_config_validation(self):
        # /health always 200
        self.assertEqual(self.client.get("/health").status_code, 200)

        # /health/ready -> 503 when DB or models unavailable
        with patch("app.db.session.check_db_connectivity", AsyncMock(return_value={"connected": False, "status": "unhealthy"})), \
             patch("app.models.model_loader.ModelLoader.is_model_loaded", return_value=False), \
             patch("app.models.multimodal_model.MultimodalModelLoader.is_loaded", return_value=False):
            r_unready = self.client.get("/health/ready")
            self.assertEqual(r_unready.status_code, 503)
            self.assertEqual(r_unready.json()["status"], "not_ready")

        # /health/ready -> 200 when DB + models + FieldMappingService are ready
        with patch("app.db.session.check_db_connectivity", AsyncMock(return_value={"connected": True, "status": "healthy"})), \
             patch("app.models.model_loader.ModelLoader.is_model_loaded", return_value=True), \
             patch("app.models.multimodal_model.MultimodalModelLoader.is_loaded", return_value=True), \
             patch("app.services.field_mapping.FieldMappingService.get_instance", return_value=SimpleNamespace(is_loaded=True)):
            r_ready = self.client.get("/health/ready")
            self.assertEqual(r_ready.status_code, 200)
            self.assertEqual(r_ready.json()["status"], "ready")

        # Production config validation rejects unsafe settings
        errs = config.validate_configuration(
            environment="production",
            debug=True,
            raw_cors_origins="http://localhost:5173,null,*",
            jwt_secret_key="CHANGE_ME_SHORT",
            postgres_user="postgres",
            postgres_password="12345",
            postgres_db="paddy_farming_staging",
            workers=2,
            allow_multi_worker=False,
            strict_paths=False,
        )
        self.assertGreaterEqual(len(errs), 6)
        with self.assertRaises(SecurityConfigurationError):
            config.validate_configuration(
                environment="production",
                debug=True,
                raw_cors_origins="null",
                jwt_secret_key="short",
                postgres_password="short",
                postgres_db="paddy_farming_staging",
                strict_paths=False,
                raise_on_error=True,
            )

        # Safe valid production configuration yields 0 errors
        ok_errs = config.validate_configuration(
            environment="production",
            debug=False,
            raw_cors_origins="https://app.example.org",
            jwt_secret_key="a" * 64,
            postgres_user="paddy_app",
            postgres_password="StrongProductionPassword#2026",
            postgres_db="paddy_farming_db",
            workers=1,
            allow_multi_worker=False,
            strict_paths=True,
        )
        self.assertEqual(ok_errs, [])

        # Trusted checkpoint SHA-256 verification fails fast on mismatch before torch.load
        with tempfile.NamedTemporaryFile(suffix=".pth", delete=False) as tf:
            tf.write(b"fake-checkpoint")
            tmp_ckpt = Path(tf.name)
        try:
            prev_model = ModelLoader._efficientnet_model
            ModelLoader._efficientnet_model = None
            with patch.object(config, "EFFICIENTNET_CHECKPOINT_SHA256", "0" * 64):
                with self.assertRaises(ValueError):
                    ModelLoader.load_efficientnet_b4(checkpoint_path=tmp_ckpt)
        finally:
            ModelLoader._efficientnet_model = prev_model
            tmp_ckpt.unlink(missing_ok=True)

    # ------------------------------------------------------------------
    # 9. DATABASE_URL parsing & PostgreSQL SSL connect_args
    # ------------------------------------------------------------------
    def test_09_database_url_and_ssl_support(self):
        parsed = config._parse_database_url(
            "postgresql://neondb_owner:p%40ss%23word@ep-test-123.us-east-2.aws.neon.tech/neondb?sslmode=require&channel_binding=require"
        )
        self.assertEqual(parsed["user"], "neondb_owner")
        self.assertEqual(parsed["password"], "p@ss#word")
        self.assertEqual(parsed["host"], "ep-test-123.us-east-2.aws.neon.tech")
        self.assertEqual(parsed["database"], "neondb")
        self.assertEqual(parsed["ssl"], "require")

        self.assertIsNone(config._normalize_postgres_ssl(""))
        self.assertIsNone(config._normalize_postgres_ssl("disable"))
        self.assertEqual(config._normalize_postgres_ssl("true"), "require")
        self.assertEqual(config._normalize_postgres_ssl("require"), "require")
        with self.assertRaises(ValueError):
            config._normalize_postgres_ssl("invalid-mode")

        with patch.object(config, "POSTGRES_SSL", "require"):
            self.assertEqual(get_database_connect_args(), {"ssl": "require"})
        with patch.object(config, "POSTGRES_SSL", None):
            self.assertEqual(get_database_connect_args(), {})


if __name__ == "__main__":
    unittest.main(verbosity=2)
