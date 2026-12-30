# Phase 5 — Final Model, RAG, Database & Security Integrity Audit

**Audit Date:** 2026-12-03  
**Active Project Root:** `D:\paddy project`  
**Backend:** `D:\paddy project\backend`  
**Frontend:** `D:\paddy project\frotend`  
**Audit Mode:** Strictly Read-Only (only `D:\paddy project\results\phase5_final_integrity_audit.md` created as requested deliverable; `C:\paddy project` untouched; zero database migrations, retraining, or ChromaDB rebuilds executed)

---

## 1. Executive Summary

An independent, evidence-backed Phase 5 verification audit was conducted across the workspace, Git repository, Phase 4 remediation diffs, ML/DL checkpoints, prediction and explainability pipelines, ChromaDB knowledge store, agricultural advisory guardrails, local Ollama Q&A service, staging PostgreSQL database, RBAC/JWT security controls, frontend bundle and API routes, and regression test suites.

### Headline Verification Outcomes
- **Core Computer Vision & Multimodal ML Integrity (PASS):** The original `EfficientNet-B4` checkpoint (`efficientnet_b4_phaseC_best.pth`, `222,833,055` bytes) matches its recorded baseline SHA-256 hash identically (`54310355960C2806886F5FC8F0CB237C1E1076D49FB9A01E83433D8357CDF3CB`). Independent full evaluation across all `3,057` images in `D:\paddy project\AI_model\Dataset_Split\test` confirmed **94.50% standard accuracy** (`weighted F1 = 0.9445`, `macro F1 = 0.9064`) and **94.64% 5-view TTA accuracy** (`weighted F1 = 0.9457`, `macro F1 = 0.9071`). The original multimodal checkpoint (`step7L_controlled_best.pth`, `17,891,342` bytes) also matches its recorded SHA-256 baseline (`1A54853F078A571DEED8F03174E7E10B4F5C9177A9AF7EBFE650CB310773E025`).
- **Database, Security & Frontend Build (PASS with minor remaining items):** Staging database `paddy_farming_staging` connects under non-superuser role `paddy_app`, sits at Alembic head `c8d4e5f6a7b8`, has zero broken foreign-key references across `23` farmers, `82` fields (`58` public catalog + `24` user-owned), `109` predictions, and `5` reports, and enforces strict authentication and role/tenant boundaries on live HTTP checks. Frontend linting (`oxlint`: `0` errors) and Vite production bundling (`53` modules) pass cleanly.
- **Critical/High Blockers Found in RAG & Multilingual Q&A (FAIL):**
  1. **High:** Inside `D:\paddy project\advisory\chroma_store\chroma.sqlite3` (`110` embeddings across `18` source files), every document's chunks are duplicated (`2x`), and **`False smut - IRRI Rice Knowledge Bank.pdf` (`2` chunks) is erroneously tagged with metadata `disease='leaf_smut'`** and retrieved with similarity `0.4054` when querying `leaf_smut` (`Entyloma oryzae`).
  2. **High:** **Telugu Unicode Q&A workflows fail end-to-end.** Telugu Unicode questions bypass English ASCII keyword matching in `qa_service.py`, fail to propagate explicit `detected_disease` into `matched_disease`, score below `0.35` on English-only `all-MiniLM-L6-v2` embeddings, and fall back to an English `unverified_knowledge` response. Additionally, calling Ollama `qwen2.5:3b` directly with Telugu prompts (`language="te"`) timed out after `60.0s` (`status="timeout"`, `llm_used=False`) even on idle CPU.
- **Additional Medium Findings Remaining:** Three-way low-confidence threshold divergence (`60%` in `/predict` & PDF reports vs `70%` in `/advisory`, `/qa`, & LLM prompts vs `75%` in `diseaseDetection.js`), unmocked `SMS_PROVIDER="auto"` with live TextBee credentials in `backend/.env` even in development mode, `0/30` human agricultural expert evaluations completed (`pending_expert_review`), broken relative/non-existent admin export URLs in `AdminDashboard.jsx`, `/questions` schema omitting `llm_status`, and missing `backend/test_images/` fixtures breaking legacy HTTP endpoint scripts.

**Final Verdict:** **FAIL — CRITICAL OR HIGH ISSUES REMAIN**

---

## 2. Workspace and Git Integrity

| Check | Observed Result |
|---|---|
| Active workspace | `D:\paddy project` (`PWD` verified) |
| Legacy workspace isolation | `C:\paddy project` was NOT accessed or modified during Phase 5 |
| Git history | Single commit `84a8506 Initial commit: backend, frontend, models, and scripts` on branch `main` (no remote configured) |
| Git working tree summary | `75` tracked files changed (`+9,432` insertions, `-3,049` deletions): `54` modified (`M`), `21` deleted (`D`), plus `76` untracked entries (`??`) |
| Tracked deletions | `backend/app/db/tenant_session.py` (intentional Phase 4 multi-tenant cleanup) and `20` files under `backend/test_images/{blast,brown_spot,normal,tungro}/*` (deleted prior to Phase 4) |
| Tracked binary modification | `backend/reports_storage/diagnostic/report_04dd0f48-859a-4a9d-8cc0-f58385b07ef0_2f258d79.pdf` (`4,272` bytes, `LastWriteTime: 2026-11-22 20:17:02`, pre-Phase 4) |
| Secret exclusion check | `git check-ignore -v backend/.env frotend/.env` confirmed both `.env` files are gitignored (`backend/.gitignore:5`, `frotend/.gitignore:14`). `git ls-files` confirmed zero `.env` or `.sqlite3`/`.db` secret artifacts are tracked in Git. |
| `.env.example` audit | `backend/.env.example` contains placeholders only (`POSTGRES_PASSWORD="CHANGE_ME_STRONG_DB_PASSWORD"`, `JWT_SECRET_KEY="CHANGE_ME_GENERATE_AT_LEAST_32_CHARS_RANDOM_HEX"`, empty optional API keys). |
| Hardcoded paths & debug code | **Zero** `C:\paddy`, `C:\Users\jayav`, `pdb`, `breakpoint`, or hardcoded secret literals exist in active runtime paths (`backend/app`, `backend/advisory`, `backend/alembic`, `frotend/src`, `*.bat`). However, **non-runtime** dev/test scripts still contain hardcoded `C:\paddy project` paths (`inspect_page.py`, `test_5_real_user_e2e.py`, `test_cdp_smoke.py`, `test_cdp_upload.py`, `test_gps_system.py`, `test_reg_debug.py`, `test_typing.py`, plus `backend/test_*.py` and `backend/scripts/*.py`), and `run_servers.bat:37-49` echoes staging demo credentials (`farmer1`/`password123`, `admin`/`password123`) to the Windows launcher console. |
| Chroma SQLite header note | During an early read check (`task-1430`) opening `D:\paddy project\advisory\chroma_store` via `chromadb.PersistentClient`, SQLite updated its internal header hash metadata (shifting `chroma.sqlite3` SHA-256 from `04B003...` to `2B1919A16BADE39886688AF067520BD253BA3FEEB92DA8CE5F64309A00AD2936`) with zero vector or metadata mutations (`110` embeddings preserved identically). Subsequent Chroma checks were isolated via `sqlite3 ?mode=ro` URI mode and temporary scratch copies (cleaned after verification). |

---

## 3. Phase 4 Changes Review

Inspection of the Git diff and untracked Phase 4 modules confirmed the following architectural updates and verified whether regressions were introduced:

| Area | Phase 4 Changes Observed | Verification Status |
|---|---|---|
| Tenant model & DB isolation | Removed `backend/app/db/tenant_session.py`; consolidated shared async PostgreSQL access into `backend/app/db/session.py` (`paddy_app` non-superuser role); added Alembic revisions `a1b2c3d4e5f6`, `b2c3d4e5f6a7`, and `c8d4e5f6a7b8` (`farmer_id`, `field_health_analyses`, `ix_fields_is_user_created`). | **Verified clean:** `alembic current` == `heads` (`c8d4e5f6a7b8`); zero orphaned FKs; strict owner checks (`farmer_id`) enforced on fields, field-health, predictions, and reports. *(Note: `25` empty legacy `farmer_*` schemas remain in PostgreSQL alongside `public`.)* |
| Auth, RBAC & admin router | Added `backend/app/api/admin.py` and `backend/app/schemas/admin.py` mounted at both `/api/admin` and `/api/v1/admin` (`main.py:170-171`), enforcing `Depends(require_admin)`, Argon2id password hashing (`core/security.py`), JWT validation, OTP reset flows, and `admin_audit_logs`. | **Verified clean on live HTTP probe:** Protected routes reject unauthenticated/invalid/expired JWTs with `401` and reject farmer tokens on admin/sync endpoints with `403`. *(Note: `run_servers.bat` still prints demo login credentials; `AdminDashboard.jsx` contains broken report export URLs — see Section 11 & 14.)* |
| Bounded image upload guard | Added `backend/app/core/uploads.py` (`read_and_validate_uploaded_image`) and wired it across `/predict`, `/predict/multimodal`, `/explain/gradcam`, `/explain/shap`, and GPS OCR routes. | **Verified clean:** Rejects disallowed extensions, empty payloads (`400`), oversized files > `10 MB` (`413`), and corrupt images via Pillow `.verify()`. |
| Production config hardening | Updated `backend/app/config.py` (`validate_configuration()`, `ENVIRONMENT`, CORS origin validation, secret strength & placeholder checks). | **Verified clean:** Unit tests confirm unsafe configs (`DEBUG=True`, `<12` char DB password, `"staging"` DB name, placeholder secrets, `*`/`null` CORS) raise `SecurityConfigurationError` under `ENVIRONMENT="production"`. |
| RAG / Advisory & Ollama | Added `backend/advisory/` (`advisory_router.py`, `advisory_schemas.py`, `tests/`), `knowledge_base.py`, `advisory_service.py`, `qa_service.py`, `llm_service.py`, `conversation_memory.py`, `advisory_logger.py`. | **Regressions/Defects Remaining (High):** Polluted & duplicated `chroma_store` (`False smut` tagged as `leaf_smut`), Telugu Q&A retrieval failure + `60s` Ollama timeout, `0.60`/`0.70`/`0.75` confidence mismatch, `QuestionResponseSchema` missing `llm_status`, and `body.get("confidence") or conf` truthiness edge case (`routes.py:1241`). |
| Frontend bundling & env API config | Added `frotend/src/legacyEntry.js` and `frotend/src/api/env.js`; updated `index.html`, `config.ts`, `client.ts`, `auth.js`, and all `8` vanilla JS modules (`data.js`, `fieldForm.js`, `diseaseDetection.js`, `fieldHealth.js`, `cropInsights.js`, `reports.js`, `market.js`, `home.js`). | **Mostly clean:** All modules bundle through Vite (`53` modules) and resolve `getApiBaseUrl()`/`API_BASE_URL`; minor defect remains in `AdminDashboard.jsx:1772,1787,1843` relative/non-existent download URLs. |

---

## 4. EfficientNet-B4 Integrity

| Verification Item | Observed Evidence | Status |
|---|---|---|
| Checkpoint file existence & size | `D:\paddy project\AI_model\step_1_to_4\models\dl\efficientnet_b4_phaseC_best.pth` (`222,833,055` bytes) | **PASS** |
| Baseline SHA-256 verification | Live SHA-256: `54310355960C2806886F5FC8F0CB237C1E1076D49FB9A01E83433D8357CDF3CB` — **exact match** to baseline in `paddy_qa_disease_testing_report.md:5` and prefix `54310355960c2806` in `PRE_DEPLOYMENT_PROJECT_AUDIT.md`. | **PASS** |
| Architecture & 13-class mapping | Loads cleanly on CPU as `EfficientNet` (`model_loader.py`, classifier `1792 -> 512 -> Dropout(0.4) -> 13`). `STEP_4A_EfficientNet_B4_metadata.json` (`num_classes=13`, `input_size=[224, 224]`) matches `config.DISEASE_CLASSES` identically: `bacterial_leaf_blight`, `bacterial_leaf_streak`, `bacterial_panicle_blight`, `blast`, `brown_spot`, `dead_heart`, `downy_mildew`, `hispa`, `leaf_scald`, `leaf_smut`, `normal`, `sheath_blight`, `tungro` (`leaf_smut=True`, `false_smut=False`). Checkpoint metadata records `epoch: 1`, `best_val_accuracy: 0.9337270341207349`. | **PASS** |
| Standard test-split inference | Executed read-only evaluation (`task-1357`) across all **`3,057`** approved test images in `D:\paddy project\AI_model\Dataset_Split\test` (matching `Step_1C_Split_Distribution.csv`): **94.50% accuracy**, `weighted_f1 = 0.9445`, `macro_f1 = 0.9064` (`272.7s`). | **PASS** |
| 5-view TTA evaluation | Executed original 5-view TTA transforms (`STEP_4F_TTA.py`) across all **`3,057`** test images: **94.64% accuracy**, `weighted_f1 = 0.9457`, `macro_f1 = 0.9071` (`1055.7s`) — exact match to `STEP_4F_final_metrics.json` and `TTA_predictions.csv`. *(Older `STEP_4E_Test_Metrics.csv` / `STEP_4E_TTA_Metrics.csv` referenced a `3,053`-image subset at `93.25%`/`95.02%`; the active canonical `3,057`-image split yields exact `94.50%` / `94.64%`.)* | **PASS** |

---

## 5. Multimodal Model Integrity

| Verification Item | Observed Evidence | Status |
|---|---|---|
| Checkpoint file existence & size | `D:\paddy project\AI_model\step_5_to_10\Step 7\models_7\Step7L_Temporal_CrossAttention_m_1\step7L_controlled_best.pth` (`17,891,342` bytes) | **PASS** |
| Baseline SHA-256 verification | Live SHA-256: `1A54853F078A571DEED8F03174E7E10B4F5C9177A9AF7EBFE650CB310773E025` — matches baseline prefix `1a54853f078a571d` in `PRE_DEPLOYMENT_PROJECT_AUDIT.md:183`. Checkpoint metadata records `best_val_accuracy = 0.8046875`, matching `STEP7_FINAL_VERIFICATION.json` (`epoch: 11`, `27/27` verification checks passed). | **PASS** |
| Architecture, 11-class mapping & input shape | Strictly loads into `TemporalCrossAttentionModel` (`multimodal_model.py`), configured for `11` disease classes (excluding `normal` and `leaf_smut`), `image_dim = 1792`, `satellite_input_dim = 3` (`NDVI`, `NDRE`, `GNDVI`), and `satellite_timesteps = 10` (`(10, 3)`). `FieldMappingService` (`test_field_mapping.py`, `RC_FM=0`) verified `(58, 10, 3)` `float32` satellite tensor integrity (`[0.0081, 0.8766]`, zero NaN/Inf, `FIELD_01`–`FIELD_58` exact alignment). | **PASS** |
| Read-only inference check | Direct forward pass with `(1, 1792)` tensor and `bilstm_sequences.npy[0:1]` `(1, 10, 3)` returned `(1, 11)` logits and `(1, 1, 10)` attention weights cleanly. `MultimodalPredictionService().predict()` on `tungro/100024.jpg` + `FIELD_01` returned `brown_spot` (`confidence = 0.4281`, `temporal_attention_weights` populated). | **PASS** |
| Historical Step 9 per-class note | `step9_final_controlled_evaluation_report.txt` (`n=640`, `11` classes) documents `82.97%` overall accuracy (`macro F1 = 0.7485`, `weighted F1 = 0.8144`) with weaker minority-class recall on `blast` (`18.18%`, `n=11`), `bacterial_leaf_streak` (`25.00%`, `n=60`), and `leaf_scald` (`46.67%`, `n=15`). No retraining or weight replacement occurred. | **NOTE (Baseline behavior)** |

---

## 6. Prediction API Verification

Inspection of `backend/app/api/routes.py`, `backend/app/services/prediction.py`, `backend/app/services/multimodal_prediction.py`, `backend/app/services/gradcam.py`, `backend/app/services/shap_service.py`, `backend/app/core/uploads.py`, and `backend/app/schemas/prediction.py` confirmed:

| Requirement | Verified Behavior | Status |
|---|---|---|
| Image upload & validation | `read_and_validate_uploaded_image` (`core/uploads.py`) enforces allowed image extensions, `10 MB` size cap (`HTTP 413`), non-empty body (`HTTP 400`), and Pillow `.verify()`. | **PASS** |
| EfficientNet-B4 prediction (`POST /predict`) | `PredictionService.predict()` preprocesses `224x224` ImageNet-normalized tensors and predicts across the `13` classes. Smoke check on `tungro/100024.jpg` yielded `tungro` (`confidence = 0.8168`, `low_confidence = False`, `is_healthy = False`, `top3` length `3`). | **PASS** |
| Multimodal integration (`POST /predict/multimodal`) & fallback | `MultimodalPredictionService().predict()` extracts `1792`-D features (`380x380` input), normalizes field `(10, 3)` satellite sequences, verifies `11` classes (`excluding normal, leaf_smut`), and reports modality status fields. In `/predict` (`routes.py`), supplying optional `field_id` also validates field ownership if private before storing `PredictionHistory`. | **PASS** |
| `normal` handling | Both `PredictionService.predict` (`prediction.py:125`) and `/predict` (`routes.py`) set `is_healthy = True` when `predicted_disease == "normal"`. | **PASS** |
| `leaf_smut` isolation | `config.DISEASE_CLASSES` keeps index `9` strictly as `leaf_smut` — never remapped to `false_smut`. | **PASS** |
| **Top-3 uncertainty / Low-confidence cutoff (`< 70%` vs `< 60%`)** | **Mismatch detected:** `prediction.py:21,126`, `routes.py:1434,1573`, `schemas/prediction.py:26`, `report_service.py:94`, and `pdf_report_service.py:274` set `low_confidence = confidence < 0.60` (`< 60%`), whereas `advisory_service.py:25`, `qa_service.py:587`, and `llm_service.py:31` apply `0.70` (`< 70%`) certainty gating (and frontend `diseaseDetection.js:595` flags `pct < 75`). Predictions in `[0.60, 0.70)` therefore report `low_confidence: false` on `/predict` while advisory/Q&A treat them as uncertain. | **FAIL (Medium)** |
| Grad-CAM & SHAP explainability (`/explain/gradcam`, `/explain/shap`) | `GradCAMService.generate_gradcam` computes activations on `features[8]`, detaches hooks inside a `finally` block, and writes UUID-named JPEGs safely. `GradCAMService` smoke run (`GRADCAM_OUTPUT_DIR` redirected to scratch) produced a valid `480x640` overlay (`heatmap_intensity_mean = 0.3225`, `1` file). `SHAPService.explain_multimodal` ran cleanly on `tungro/100024.jpg` + `FIELD_01` (`status = "success"`, `target_class = "brown_spot"`, all `21` response keys returned). `/explain/shap` (`routes.py:2131-2137`) enforces field ownership/admin authorization before executing SHAP on private fields. | **PASS** |
| Authenticated ownership & prediction-history isolation | On live HTTP verification (`task-1524`), unauthenticated `GET /predictions` returned `401`, and authenticated farmer `GET /predictions/{other_or_legacy_id}` returned `404`. | **PASS** |

---

## 7. RAG and ChromaDB Verification

Read-only SQLite inspection (`sqlite3.connect("file:.../chroma.sqlite3?mode=ro", uri=True)`) and read-only vector retrieval against a temporary scratch copy of `D:\paddy project\advisory\chroma_store\chroma.sqlite3` revealed **severe index contamination**:

| Inspection Item | Observed Evidence | Status |
|---|---|---|
| ChromaDB collection & size | Collection name: `paddy_disease_knowledge`, dimension: `384`, file size: `3,018,752` bytes, total embedding rows: **`110`** spanning `18` source files under `AI_model/Agricultural_Sources/`. | **Verified** |
| Embedding model configuration | `knowledge_base.py:35` configures `sentence-transformers/all-MiniLM-L6-v2` (384-dim, **English-monolingual** embeddings, loaded offline from local HF cache). | **PASS for EN / FAIL for TE** |
| **Duplicate chunks across collection** | Every source document in `paddy_disease_knowledge` appears **duplicated (2x)** across the `110` rows (e.g., `Paddy_Disease_Fertilizer_Pesticide_Advisory.md` has `28` chunks, `Tungro` PDF has `8`, `False smut - IRRI Rice Knowledge Bank.pdf` has `6`), indicating repeated ingestion without ID deduplication. | **FAIL (Medium/High)** |
| **CRITICAL DEFECT: `leaf_smut` polluted by `False smut` metadata** | Read-only SQLite metadata inspection of `chroma.sqlite3` proved **`False smut - IRRI Rice Knowledge Bank.pdf` (`2` chunks containing `"Spore balls are initially orange and turn greenish black when mature..."`) is tagged with `disease='leaf_smut'`**. Live vector retrieval querying `disease_name='leaf_smut'` returned `False smut - IRRI Rice Knowledge Bank.pdf` as **chunk #2 (`similarity = 0.4054`)** alongside `Paddy_Disease_Fertilizer_Pesticide_Advisory.md`. | **FAIL (High)** |
| Multilingual vector retrieval (`te`) | When queried with Telugu Unicode text (`"వరి పంటలో బ్లాస్ట్ తెగులుకు ఏ పురుగుమందు వాడాలి?"`, `language="te"`), English-only `all-MiniLM-L6-v2` similarity fell below the `0.35` retrieval floor, triggering `unverified_knowledge` and returning English fallback prose instead of Blast knowledge or Telugu text. *(In contrast, ASCII/English disease queries match cleanly when disease metadata matches cleanly.)* | **FAIL (High)** |

---

## 8. Agricultural Recommendation Safety

Evaluation of `advisory_service.py`, `qa_service.py`, `knowledge_base.py`, `AI_model/Agricultural_Sources/Paddy_Disease_Fertilizer_Pesticide_Advisory.md`, and audit records under `backend/advisory/evaluation/` showed mixed results (strong runtime guardrails, incomplete clinical review & polluted vector store):

| Safety Control | Observed Evidence | Status |
|---|---|---|
| Normal/healthy crop protection | Both `AdvisoryService` (`normal` check) and curated Q&A strictly enforce `is_healthy = True`, `treatment = []`, `recommended_products = []`, and prohibit unneeded pesticides/fungicides (`test_ollama_llm_service.py::test_09` & direct check). | **PASS** |
| Curated `leaf_smut` vs `false_smut` separation | In code/curated markdown (`Paddy_Disease_Fertilizer_Pesticide_Advisory.md` Section 10 & `qa_service.py`), `leaf_smut` explicitly identifies *Entyloma oryzae* and warns farmers not to confuse it with False Smut (*Ustilaginoidea virens*). However, because ChromaDB still tags `False smut - IRRI Rice Knowledge Bank.pdf` under `disease='leaf_smut'`, RAG retrieval for `leaf_smut` can inject False Smut PDF text into retrieved context! | **PARTIAL / FAIL (High risk in Chroma retrieval)** |
| Unsupported dosages, brands & prices | Retrieval guardrails (`top_similarity < 0.35`), off-topic refusal, vague blanket fertilizer clarification requests (`test_10` / `test_08` / `test_06`), and English Ollama grounded prompt (`qwen2.5:3b` refused local shop/price fabrication cleanly) protect against unsupported chemical hallucination. | **PASS** |
| Low-confidence withholding (`< 70%`) | `advisory_service.py:25` (`CONFIDENCE_CERTAINTY_THRESHOLD = 0.70`) and `qa_service.py:587` suppress chemical pesticide dosages below `70%` confidence and emit verification warnings. *(See Section 6/14 regarding `0.60`/`0.70`/`0.75` mismatch with `/predict` & frontend.)* | **PASS (with threshold mismatch noted)** |
| Human agricultural expert audit status | `backend/advisory/evaluation/expert_evaluation_results.json` and `expert_evaluation_review.md` record `evaluation_status = "pending_expert_review"` with **`0 of 30`** evaluation questions (`EVAL-01`–`EVAL-30`) verified by a human agronomist. Also `advisory/qa_15_fertilizer_test_results.json:213` retains a stale pre-curated record showing `Leaf Smut` unverified. | **FAIL / PENDING (Medium)** |

---

## 9. Ollama and Q&A Verification

Direct inspection and live probing of Ollama (`http://localhost:11434`, `OLLAMA_MODEL="qwen2.5:3b"`, `OLLAMA_TIMEOUT=60.0s`) and `/qa` + `/questions` endpoints (`routes.py`, `advisory_router.py`, `qa_service.py`, `llm_service.py`) observed:

| Verification Check | Observed Evidence | Status |
|---|---|---|
| Ollama connectivity & model availability | Live `GET` / service status confirmed `connected: True`, `available: True`, `model: "qwen2.5:3b"` running locally. | **PASS** |
| Connection & timeout fallback | Isolated unit suites (`test_ollama_llm_service.py`, `test_step10_guardrails_memory.py`, `test_qa_routing_fixes.py`) and live timeout telemetry confirmed that when Ollama is offline or times out, `QAService` seamlessly switches to deterministic RAG fallback (`llm_used: false`, `llm_status: "timeout"` or `"disconnected"`) without HTTP `500` errors. | **PASS** |
| English grounded generation & non-hallucination | Live `OllamaLLMService.generate_grounded_answer(language="en", ...)` generated an accurate grounded answer referencing retrieved facts, explicitly declined to fabricate agro-shop names or market prices, and emitted zero Tamil characters. | **PASS** |
| **Telugu (`language="te"`) Q&A & Ollama latency** | (1) In `qa_service.py:568-585`, passing a Telugu Unicode question (`"వరి పంటలో బ్లాస్ట్ తెగులుకు ఏ పురుగుమందు వాడాలి?"`) even alongside `detected_disease="blast"` fails ASCII keyword extraction and does **not** fall back to `detected_disease` for `matched_disease`; combined with `all-MiniLM-L6-v2`'s inability to match Telugu script (`< 0.35`), `/qa` returned an English `"unverified_knowledge"` refusal. (2) Direct `OllamaLLMService.generate_grounded_answer(language="te", ...)` with `qwen2.5:3b` **timed out at `60.0s`** (`status="timeout"`, `llm_used=False`, `has_tamil=False`) even on idle CPU. | **FAIL (High)** |
| Response schema (`llm_used`, `llm_status`, confidence edge case) | `POST /qa` (`routes.py:1193`) returns the complete `QAService` payload including both `llm_used` and `llm_status`. However: (a) `POST /questions` (`advisory_router.py:365-379` via `QuestionResponseSchema` in `advisory_schemas.py:183-199`) exposes `llm_used` and `llm_skipped` but **omits `llm_status`**; (b) `routes.py:1241` uses `body.get("confidence") or conf`, dropping explicit `0.0` confidence; (c) `/qa`, `/questions`, and `/advisory` (without `prediction_id`) remain unauthenticated. | **FAIL (Low/Medium)** |
| Isolation from `/predict` | `/qa` and `/questions` neither call nor modify `/predict` or `prediction_history`. | **PASS** |

---

## 10. Database and Authentication Verification

A strictly read-only audit (`SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY`) was executed against the PostgreSQL staging database, paired with live unauthenticated/farmer/admin HTTP checks against the running staging backend:

| Check | Observed Evidence | Status |
|---|---|---|
| Active database target & privilege boundary | Target confirmed: `db = 'paddy_farming_staging'`, user = `'paddy_app'` (`rolsuper = False`, `rolcreaterole = False`, `rolcreatedb = False`, `rolcanlogin = True`, `rolbypassrls = False`). Zero production database connection active (`ENVIRONMENT = "development"`). | **PASS** |
| Alembic head alignment & schema | `alembic_version = ['c8d4e5f6a7b8']` matches repository `alembic heads` identically. Required index `ix_fields_is_user_created` and expected columns/tables are present. *(Note: `26` non-system schemas exist — `public` plus `25` empty legacy `farmer_*` schemas.)* | **PASS** |
| Record counts & referential integrity | `farmers = 23` (`1` admin, `22` farmers; `2` active, `2` null schema_name, `21` non-null schema_name), `fields = 82` (`58` public catalog, `24` user-owned, **`0` orphaned**), `prediction_history = 109` (`41` farmer-owned, `68` unassigned legacy, **`0` broken FK**), `reports = 5` (`1` farmer-linked, `4` unassigned/legacy, **`0` broken FK**), `field_health_analyses = 1`, `satellite_observations = 580`, `weather_records = 2922`, `market_prices = 876`, `buyers = 17`, `password_reset_otps = 12`, `admin_audit_logs = 38`. | **PASS** |
| Live HTTP auth, JWT & RBAC probes (`task-1524`) | `GET /health -> 200`; `GET /health/ready -> 200`; Unauthenticated `GET /fields -> 200` (`58` public catalog fields, `0` user-created); Unauthenticated `GET /fields?user_only=true -> 401`, `/predictions -> 401`, `/reports -> 401`, `/api/v1/admin/overview -> 401`; Invalid JWT -> `401`; Expired JWT -> `401`; Farmer `/api/v1/auth/me -> 200`; Farmer `/api/v1/admin/overview -> 403`; Farmer `POST /market/sync -> 403`; Farmer access to another/legacy `/predictions/{id}` or `/reports/{id}` -> `404`. | **PASS** |

---

## 11. Frontend / API Integration Verification

Inspection of `frotend/index.html`, `frotend/vite.config.js`, `frotend/src/App.jsx`, `frotend/src/legacyEntry.js`, `frotend/src/api/env.js`, `frotend/src/api/config.ts`, `frotend/src/api/client.ts`, `frotend/src/services/auth.js`, and all vanilla/React page controllers confirmed:

| Check | Observed Evidence | Status |
|---|---|---|
| Centralized API base URL | `env.js`, `config.ts`, `client.ts`, `auth.js`, `fieldHealthHistory.js`, and all `8` vanilla modules (`data.js`, `fieldForm.js`, `diseaseDetection.js`, `fieldHealth.js`, `cropInsights.js`, `reports.js`, `market.js`, `home.js`) resolve `getApiBaseUrl()` / `API_BASE_URL` cleanly. *(Non-API intentional test default remains in `BackendStatus.jsx:69,236` for manual offline URL testing.)* | **PASS** |
| Auth gating & cross-role isolation | `App.jsx:101-155` enforces client + authoritative server check (`/api/v1/auth/me`) before displaying protected farmer or admin dashboards, redirects unauthenticated users back to `/` or `/admin/login`, and isolates `farmer` vs `admin` routes strictly. | **PASS** |
| Logout cleanup | `auth.js:805-869` purges `sessionStorage`, `localStorage`, auth cookies, and navigation DOM bars cleanly. | **PASS** |
| Page API route parity | `diseaseDetection.js` calls `/predict`, `/advisory`, `/reports/generate/{id}`, `/questions`; `reports.js` calls `/predictions`, `/fields?user_only=true`, `/reports`, `/reports/generate/{id}`, `/reports/{id}/download`; `fieldHealth.js` & `cropInsights.js` call `/fields/*`, `/predictions/*`; `market.js` & `data.js` call `/market/prices`, `/market/analytics/*`, `/buyers*`, `/buyers/{id}/send-sms`; `home.js` calls `/fields/health-summary`, `/fields/FIELD_01/weather`, `/predictions`, `/market/prices/latest`, `/health*`. | **PASS** |
| **Schema / Route & Threshold mismatches** | (1) **`AdminDashboard.jsx:1772, 1787, 1843` broken export/download buttons:** `window.open('/api/v1/reports/pdf/sample', '_blank')` and `window.open('/api/v1/market/export/csv', '_blank')` target **non-existent backend endpoints** (`404`), and `window.open('/api/admin/reports/' + rep.id + '/download', '_blank')` uses a relative URL without `API_BASE_URL` and without the admin `Authorization` bearer header (`401`). (2) `diseaseDetection.js:595` flags `pct < 75` as Low Confidence while `/predict` uses `< 60%` and `/advisory` uses `< 70%`. (3) Unused dead exports `getSatelliteData` / `getGradcam` remain in `client.ts:573-581` (0 callers). | **FAIL (Medium)** |
| Bundling, lint & build health | `oxlint` reports `0` errors (`108` warnings across `56` files); Vite production build (`53` modules) succeeds in `6.29s` with zero broken imports. | **PASS** |

---

## 12. Dependency and Deployment Readiness

| Verification Item | Observed Evidence | Status |
|---|---|---|
| Python dependency consistency | `backend/requirements.txt` lists all runtime packages; `pip check` returned `No broken requirements found.` | **PASS** |
| Frontend production build | `npx vite build --outDir .../scratch/phase5_dist_verify` transformed `53` modules cleanly (`6.29s`, exit code `0`). | **PASS** |
| Secret separation & `.env` validation | Live `backend/.env` is gitignored and currently configured for staging (`ENVIRONMENT="development"`, `DEBUG="True"`, `POSTGRES_DB=paddy_farming_staging`, `POSTGRES_PASSWORD=[SET(len=5)]`, redacted secrets). In `backend/app/config.py`, `validate_configuration()` verifies rejection of `DEBUG=True`, `<12` char DB passwords, `"staging"` DB names, placeholder secrets, and unsafe `"*"`/`"null"` CORS origins when `ENVIRONMENT="production"`. | **PASS (for code guard; staging `.env` still active)** |
| **SMS provider live side-effect risk in dev** | In `backend/.env`, `SMS_PROVIDER="auto"` with live `TEXTBEE_API_KEY` / `TEXTBEE_DEVICE_ID` configured caused unmocked OTP reset (`send_otp()` in `test_textbee_sms.py` Test 6) to attempt real outbound HTTPS delivery to `api.textbee.dev` even under `ENVIRONMENT="development"`. | **FAIL (Medium)** |
| File upload caps & health/readiness endpoints | `10 MB` cap + MIME/extension/Pillow validation enforced. `/health` (liveness) and `/health/ready` (`routes.py:171-201` checking PostgreSQL, `ModelLoader`, `MultimodalModelLoader`, and `FieldMappingService`) both return HTTP `200` on staging and HTTP `503` when dependencies fail. | **PASS** |
| Deployment path independence | Active runtime modules and `.bat` launchers use relative project resolution and environment config — zero hardcoded developer drive paths (`C:\paddy project` remains only in non-runtime scripts and tests). | **PASS** |

---

## 13. Test Results with Evidence

All checks below were executed directly during Phase 5 under read-only safeguards (zero DB writes, zero source edits, `-B` bytecode suppression, ChromaDB/advisory logs redirected to scratch for isolated suites).

| Category | Test / Command | Result | Exact Scope, Conditions & Evidence |
|---|---|---|---|
| **Python syntax checks** | `python -B -m py_compile` across `backend/app`, `backend/advisory`, `backend/alembic`, `backend/tests` | **PASS** | `0` syntax errors (`task-1419`). |
| **Dependency integrity** | `pip check` in `D:\paddy project\venv` | **PASS** | Output: `No broken requirements found.` (`task-1419`). |
| **Frontend lint** | `npx oxlint` in `D:\paddy project\frotend` | **PASS** | `0` errors, `108` warnings across `56` files, exit code `0` (`task-1435`). |
| **Frontend production build** | `npx vite build --outDir .../scratch/phase5_dist_verify` | **PASS** | `53 modules transformed`, `✓ built in 6.29s`, exit code `0` (`task-1435`; built to scratch leaving `frotend/dist` untouched). |
| **ML evaluation (EfficientNet-B4)** | Full read-only inference on `AI_model\Dataset_Split\test` (`n=3,057`) | **PASS** | Standard: **`94.50%`** (`weighted_f1=0.9445`, `macro_f1=0.9064`, `272.7s`); 5-view TTA: **`94.64%`** (`weighted_f1=0.9457`, `macro_f1=0.9071`, `1055.7s`) (`task-1357`). |
| **ML / XAI service smoke checks** | `PredictionService`, `MultimodalPredictionService`, `GradCAMService`, `SHAPService` on `tungro/100024.jpg` + `FIELD_01` | **PASS** | `PREDICT: tungro 0.8168`; `MULTIMODAL: brown_spot 0.4281`; `GRADCAM: success dim={'width':480,'height':640}` (redirected to scratch); `SHAP: success brown_spot 21 keys`; `RC_SERVICES=0` (`task-1607`, `task-1599`). |
| **Field mapping suite** | `test_field_mapping.py` | **PASS** | `9/9` checks passed (`(58, 10, 3)` tensor, `(640, 256)` pairing, `0`-indexed IDs), `RC_FM=0` (`task-1578`). |
| **Auth / security / Phase 4 unit & route suites** | `tests/test_phase4_security_and_readiness.py`, `test_step1_security.py`, `test_field_uuid_lookup.py`, `test_predict_sms_route.py` | **PASS (Mocked / Isolated)** | `test_phase4_security_and_readiness.py`: `8/8` (`3.754s`, `RC_PHASE4=0`); `test_step1_security.py`: `11/11` (`RC_STEP1=0`); `test_field_uuid_lookup.py`: `5/5` (`RC_UUID=0`); `test_predict_sms_route.py`: `5/5` (`RC_SMS_ROUTE=0`). **Note:** Tests run against mocked DB sessions and mocked external transports (`fastapi.testclient`). |
| **Database integration & staging read-only audit** | `test_database_integration.py` + `phase5_task6_db_audit.py` + live HTTP probe (`task-1524`) | **PASS** | `test_database_integration.py`: `6/6` (`RC_DB_INT=0`); staging DB `READ ONLY` confirmed `alembic_version=c8d4e5f6a7b8`, `0` broken FKs; live HTTP probe confirmed `401` anon/bad/expired JWT, `403` farmer->admin/sync, `404` cross-tenant resource isolation. |
| **RAG / advisory / Ollama unit suites** | `advisory/tests/test_advisory_endpoints.py`, `test_step10_guardrails_memory.py`, `test_ollama_llm_service.py`, `test_qa_routing_fixes.py` | **PASS (Isolated / Fallback)** | `test_advisory_endpoints.py`: `10/10` (`8.684s`); `test_step10_guardrails_memory.py`: `15/15` (`5.996s`, `RC_STEP10=0`); `test_ollama_llm_service.py`: `10/10` (`6.673s`, `RC_OLLAMA=0`); `test_qa_routing_fixes.py`: `RC_QAROUTE=0`. **Note:** `CHROMA_DIR` and `ADVISORY_LOG_DIR` isolated to scratch; Ollama calls mocked or fell back deterministically on timeout. |
| **Live Ollama English grounded Q&A** | Direct call `OllamaLLMService.generate_grounded_answer(language="en", ...)` | **PASS** | Live `qwen2.5:3b` responded accurately without shop/price hallucination and zero Tamil chars. |
| **Live Ollama & Q&A Telugu (`language="te"`)** | Direct Telugu query (`detected_disease="blast"`, `language="te"`) via `QAService` & `OllamaLLMService` | **FAIL** | (1) `QAService` returned English `unverified_knowledge` (`similarity < 0.35`, `detected_disease` ignored); (2) `OllamaLLMService` timed out at `60.0s` (`status="timeout"`, `llm_used=False`). |
| **ChromaDB index metadata & `leaf_smut` check** | Read-only SQLite + scratch vector query (`chroma.sqlite3`) | **FAIL** | `110` duplicated (2x) chunks across `18` docs; `False smut - IRRI Rice Knowledge Bank.pdf` (`2` chunks) tagged `disease='leaf_smut'` and retrieved with similarity `0.4054`. |
| **Weather service unit + live API** | `test_weather_service.py` (Tests 1–10 mocked; Test 11 live Open-Meteo) | **PASS (1–10 Mocked) / BLOCKED (Test 11)** | Tests `1–10` offline mocked suite **PASS** (`RC_WEATHER=0`); Test `11` (`test_live_open_meteo_api`) **BLOCKED / NOT TESTED** inside offline sandbox (external internet disabled). |
| **TextBee SMS verification** | `test_textbee_sms.py` | **FAIL / BLOCKED (`RC_TEXTBEE=1`)** | Tests `1–5` mocked **PASS**; Test `6` (`test_otp_password_reset_compatibility`) failed attempting live outbound `api.textbee.dev` HTTP POST (`SMS_PROVIDER="auto"` + live `.env` keys) blocked by sandbox and unsafe for non-mocked OTP execution. |
| **DB-mutating & missing-fixture HTTP scripts** | `test_cleanup_verification.py`, `test_database_crud_integration.py`, `test_database_reliability.py`, `test_e2e_gps_home_sync.py`, `test_farmer_predictions_isolation.py`, `test_field_health_*.py`, `test_field_weather_integration.py`, `test_market_buyer_endpoints.py`, `test_step_11g_*`, `test_step_11h_*`, `test_step_11i_*`, `test_predict.py`, `test_multimodal_predict.py`, `test_gradcam_endpoint.py`, `test_shap_endpoint.py`, `test_timeseries_endpoint.py`, `test_weather_endpoints.py`, `scripts/test_*.py`, plus legacy `C:\paddy project` QA scripts (`test_15_*`, `test_17_*`, `test_step_8_*`, etc.) | **NOT TESTED** | Excluded per strict read-only audit rules (mutate PostgreSQL / register users / send live HTTP predictions that commit rows), missing deleted `backend/test_images/*` fixture files, or hardcoded `C:\paddy project` paths. |

---

## 14. Remaining Issues and Risks

### Issue 1 — ChromaDB Polluted (`False smut` Tagged as `leaf_smut`) & Duplicated Vector Index
- **Severity:** **High**
- **Exact File / Function:** `D:\paddy project\advisory\chroma_store\chroma.sqlite3` (collection `paddy_disease_knowledge`); `backend/scripts/build_knowledge_base.py`; `backend/app/services/knowledge_base.py` (`retrieve_advisory_context`)
- **Evidence:** Read-only SQLite query confirmed `110` embeddings across `18` source files where every file's chunks appear `2x`, and `2` chunks from `False smut - IRRI Rice Knowledge Bank.pdf` (`"Spore balls are initially orange and turn greenish black..."`) carry metadata `disease='leaf_smut'`. Vector query for `disease_name='leaf_smut'` returned that False Smut PDF as chunk #2 (`similarity = 0.4054`).
- **Actual Impact:** RAG retrieval for `leaf_smut` (*Entyloma oryzae*) injects unrelated/incorrect False Smut (*Ustilaginoidea virens*) disease descriptions and guidance into retrieved context, violating strict clinical separation between the two diseases.
- **Recommended Fix:** Fix the filename/disease tagging rule in `build_knowledge_base.py` so `False smut` PDFs map exclusively to `false_smut` (never `leaf_smut`), enforce idempotent deterministic chunk IDs so re-indexing never duplicates chunks, purge and rebuild `advisory/chroma_store/`, and verify via automated check that querying `leaf_smut` returns zero `False smut` chunks.

### Issue 2 — Telugu (`language="te"`) Q&A Fails Retrieval & Times Out in Ollama
- **Severity:** **High**
- **Exact File / Function:** `D:\paddy project\backend\app\services\qa_service.py` (`answer_question`, lines `523-633`), `D:\paddy project\backend\app\services\knowledge_base.py` (`sentence-transformers/all-MiniLM-L6-v2`, line `35`), `D:\paddy project\backend\app\services\llm_service.py` (`OllamaLLMService.generate_grounded_answer`)
- **Evidence:** Sending Telugu Unicode input (`"వరి పంటలో బ్లాస్ట్ తెగులుకు ఏ పురుగుమందు వాడాలి?"`, `language="te"`, `detected_disease="blast"`) fails ASCII keyword disease extraction, ignores `detected_disease` for `matched_disease` (`qa_service.py:568-585`), scores `< 0.35` on English-only `all-MiniLM-L6-v2`, and returns an English `"unverified_knowledge"` fallback. Calling live `OllamaLLMService.generate_grounded_answer(language="te", ...)` with `qwen2.5:3b` (`timeout=60.0s`) also timed out at `60.0s` (`status="timeout"`, `llm_used=False`).
- **Actual Impact:** Telugu-speaking farmers receive either an English fallback refusal on `/qa` (even when `detected_disease` is already known from `/predict`) or a `60s` timeout fallback when invoking local `qwen2.5:3b`.
- **Recommended Fix:** (a) Propagate `detected_disease` into `matched_disease` / retrieval filter inside `qa_service.py` when keyword extraction returns `None`; (b) add multilingual embeddings or cross-lingual Telugu->English query/intent mapping before vector lookup; (c) translate or serve pre-localized curated Telugu responses / tune local LLM quantization (`max_tokens`/context size or multilingual model) to stay safely within latency SLA.

### Issue 3 — Three-Way Low-Confidence Threshold Divergence (`60%` vs `70%` vs `75%`)
- **Severity:** **Medium**
- **Exact File / Function:** `backend/app/services/prediction.py:21,126` (`0.60`), `backend/app/api/routes.py:1434,1573`, `backend/app/schemas/prediction.py:26`, `backend/app/services/report_service.py:94`, `backend/app/services/pdf_report_service.py:274` vs `backend/app/services/advisory_service.py:25` (`0.70`), `backend/app/services/qa_service.py:587`, `backend/app/services/llm_service.py:31` vs `frotend/src/diseaseDetection.js:595` (`pct < 75`)
- **Evidence:** Source inspection confirms three inconsistent thresholds across `/predict` & PDF reports (`0.60`), advisory/Q&A (`0.70`), and the UI detection badge (`0.75`).
- **Actual Impact:** A prediction at `60.0%–69.9%` returns `low_confidence: false` in `/predict` and diagnostic PDFs, shows "Low Confidence Detection" in the UI, and triggers chemical-withholding certainty warnings in `/advisory` and `/qa`.
- **Recommended Fix:** Centralize a single canonical `LOW_CONFIDENCE_THRESHOLD` (`0.70` to match clinical advisory safety gating and Task 3 specification) in `app/config.py`, expose it consistently across `/predict`, PDF reports, advisory/Q&A, and return `low_confidence` cleanly for frontend display.

### Issue 4 — Unmocked `SMS_PROVIDER="auto"` with Live TextBee Credentials in Development Config
- **Severity:** **Medium**
- **Exact File / Function:** `D:\paddy project\backend\.env`; `backend/app/config.py`; `backend/app/services/sms_service.py` (`send_otp`)
- **Evidence:** `test_textbee_sms.py` Test 6 failed attempting a real outbound HTTPS POST to `api.textbee.dev` because `backend/.env` specifies `SMS_PROVIDER="auto"` while live `TEXTBEE_API_KEY` / `TEXTBEE_DEVICE_ID` values are set under `ENVIRONMENT="development"`.
- **Actual Impact:** Automated staging integration runs or local development password-reset tests trigger unintended external SMS dispatches or fail inside network-restricted environments.
- **Recommended Fix:** Default `SMS_PROVIDER="mock"` (or `"console"`) in non-production `.env` templates/staging configs, and ensure automated OTP tests explicitly mock the transport provider.

### Issue 5 — Broken / Relative Admin Report Export Links & Unauthenticated Headers in Frontend
- **Severity:** **Medium**
- **Exact File / Function:** `D:\paddy project\frotend\src\components\AdminDashboard.jsx:1772, 1787, 1843`
- **Evidence:** Buttons call `window.open('/api/v1/reports/pdf/sample', '_blank')` and `window.open('/api/v1/market/export/csv', '_blank')` (neither route exists in `routes.py` or `admin.py`), and `window.open('/api/admin/reports/' + rep.id + '/download', '_blank')` omits both `API_BASE_URL` and the required Admin JWT `Authorization` header.
- **Actual Impact:** Sample dossier and mandi CSV export buttons in the Admin UI yield `404 Not Found`; direct PDF dossier downloads fail with `401 Unauthorized` and break under separate-origin API hosting.
- **Recommended Fix:** Implement the missing admin export endpoints or remove unbacked buttons, and route report downloads through authenticated `fetch(`${API_BASE_URL}/api/v1/admin/reports/${rep.id}/download`, { headers })` -> `Blob` URL download.

### Issue 6 — Human Agricultural Expert Verification Pending (`0/30` Reviewed) & Stale Legacy Test Artifacts
- **Severity:** **Medium**
- **Exact File / Function:** `backend/advisory/evaluation/expert_evaluation_results.json`; `backend/advisory/evaluation/expert_evaluation_review.md`; `advisory/qa_15_fertilizer_test_results.json:213`
- **Evidence:** `evaluation_status` is `"pending_expert_review"` with `0` of `30` entries (`EVAL-01`–`EVAL-30`) verified by a qualified agronomist.
- **Actual Impact:** Advisory dosage ranges and treatment protocols lack documented clinical sign-off before farmer deployment.
- **Recommended Fix:** Complete human agricultural expert review and sign-off across all 30 evaluation cases prior to production launch, and archive stale evaluation outputs.

### Issue 7 — `/questions` Schema Omits `llm_status`, `/qa` Confidence `0.0` Truthiness Edge Case & Unauthenticated Advisory Endpoints
- **Severity:** **Medium**
- **Exact File / Function:** `backend/advisory/routers/advisory_router.py:365-379`, `backend/advisory/routers/advisory_schemas.py:183-199`, `backend/app/api/routes.py:1193, 1241`
- **Evidence:** `QuestionResponseSchema` exposes `llm_used` and `llm_skipped` but drops `llm_status` returned by `QAService`; `routes.py:1241` evaluates `body.get("confidence") or conf`, converting explicit `0.0` confidence to `None`; `/qa`, `/questions`, and `/advisory` (without `prediction_id`) lack authentication/rate-limiting.
- **Actual Impact:** `/questions` consumers cannot distinguish Ollama `"timeout"` vs `"disconnected"` vs `"disabled"`, explicit `0.0` confidence can bypass `< 0.70` checks depending on request path (`if conf is not None`), and unauthenticated Ollama `/qa` calls pose CPU DoS exposure in production.
- **Recommended Fix:** Add `llm_status: Optional[str]` to `QuestionResponseSchema`, replace `or` with `is not None` check at `routes.py:1241`, and add authentication or per-IP rate limiting on LLM-backed advisory/Q&A endpoints before production.

### Issue 8 — Deleted `backend/test_images/` Fixtures, Legacy `C:\paddy project` Script Paths, Plaintext Console Demo Credentials & Legacy DB Schemas
- **Severity:** **Low / Medium**
- **Exact File / Function:** `backend/test_images/*` (20 deleted files); `run_servers.bat:37-49`; `backend/app/db` (25 empty `farmer_*` schemas); non-runtime `test_*.py` / `scripts/*.py` files; `frotend/src/api/client.ts:573-581`
- **Evidence:** Running `test_multimodal_predict.py`, `test_gradcam_endpoint.py`, or `test_shap_endpoint.py` directly asserts `backend/test_images/tungro/TUNGRO5_67.JPG` (deleted); `run_servers.bat` prints staging demo passwords; `client.ts` retains unused `getSatelliteData`/`getGradcam`.
- **Actual Impact:** Automated CI test runners targeting legacy scripts fail due to missing fixtures or `C:\paddy project` paths; plaintext dev demo credentials could mislead operators if reused near staging/prod.
- **Recommended Fix:** Consolidate active tests cleanly under `backend/tests/` using portable relative/fixture paths or real non-destructive mocks, remove dead client exports, drop empty legacy `farmer_*` DB schemas in staging after final verification backup, and remove demo credential echoes from startup batch scripts.

---

## 15. Final Production-Readiness Verdict

### **FAIL — CRITICAL OR HIGH ISSUES REMAIN**

**Justification:** While the core ML vision model (`EfficientNet-B4`: `94.50%` standard / `94.64%` TTA across `3,057` test images, matching baseline SHA-256), multimodal temporal model (`step7L_controlled_best.pth`, matching baseline SHA-256), Grad-CAM/SHAP pipelines, staging PostgreSQL isolation (`c8d4e5f6a7b8`), JWT/RBAC controls, and frontend Vite build (`53` modules) are verified intact, **two High-severity defects** block promotion to production review:
1. **ChromaDB index contamination and duplication:** `False smut - IRRI Rice Knowledge Bank.pdf` (`2` chunks) is mislabeled as `disease='leaf_smut'` inside `paddy_disease_knowledge` and retrieved for `leaf_smut` queries (`similarity = 0.4054`), alongside full `2x` duplication across `110` embeddings.
2. **Telugu Q&A breakdown:** Non-ASCII Telugu questions fail disease propagation and English-only vector retrieval (returning English `unverified_knowledge`), while direct Telugu inference against local `qwen2.5:3b` times out at `60.0s` on CPU.

*(Important: Resolving these findings still does not authorize production deployment. Production secrets, HTTPS domain, database credentials, SMS provider mode/keys, external API keys, completed `30/30` human agronomist verification, and deployment infrastructure must all be independently configured and re-verified before go-live.)*
