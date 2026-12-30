# Pre-Deployment Project Audit — Paddy Disease Detection & Farmer Advisory System

**Audit Date:** 2026-12-02  
**Audited Workspace Path:** `D:\paddy project`  
**Scope:** Full read-only architecture & dependency audit, safe disposable-cache cleanup (`__pycache__`, stale logs, ephemeral headless Chrome profile), post-cleanup verification, and pre-deployment blocker identification. No source code, database schemas, Alembic migrations, ML checkpoints, datasets, `.env` secrets, or ChromaDB indexes were altered.

> [!NOTE]
> **Workspace Path Discrepancy (`C:\paddy project` vs `D:\paddy project`):** The task specification referenced `C:\paddy project` (which also exists on disk), while the active workspace opened for this audit is `D:\paddy project`. All inspection, safe cleanup, verification, and this report were executed against `D:\paddy project`. Additionally, **26 development/test/utility scripts** (`6` at project root, `8` in `backend/`, and `12` in `backend/scripts/`) still hardcode `C:\paddy project` internally.

---

## 1. Executive Summary

- **Backend Core Ready to Boot on CPU:** FastAPI (`backend/app/main.py`) booted cleanly in `11.0s` on CPU, successfully loading both EfficientNet-B4 (`222.83 MB` / `212.51 MiB`) and the Temporal Cross-Attention multimodal model (`17.89 MB` / `17.06 MiB`), `FieldMappingService`, and `SHAPService`.
- **Critical Assets Untouched:** All ML checkpoints, runtime `.npy`/`.csv` satellite artifacts, ChromaDB `paddy_disease_knowledge` collection (`110` chunks across `18` `Agricultural_Sources` documents), PostgreSQL 18.6 ORM models (`11` tables), Alembic migrations (`7` revisions), `.env` configurations, and frontend source files remain intact.
- **Safe Cleanup Executed:** Removed **773 disposable files** across **24 targets** freeing **43,953,552 bytes (41.92 MB)** (`17` source `__pycache__` directories, `4` stale/empty server logs, `2` Matplotlib font cache JSONs, and `.chrome-profile-gps-home-sync/`). Note that `backend/tmp_mpl/fontlist-v3.11.0.json` (`97,566 B`) automatically regenerated when `SHAPService` initialized `matplotlib` during Uvicorn startup verification.
- **Critical Deployment Blockers Identified:**
  1. **Broken Frontend Production Bundle (`frotend/dist/`):** `frotend/index.html` loads `8` core vanilla-JS modules without `type="module"`, causing `vite build` to leave raw `/src/*.js` `<script>` tags unbundled in `dist/index.html`.
  2. **Hardcoded Localhost API URLs & Dev `.env` Settings:** Vanilla JS modules fall back to `http://127.0.0.1:8000` / `http://localhost:8000`; `backend/.env` is configured for `ENVIRONMENT=development`, `DEBUG=True`, `POSTGRES_DB=paddy_farming_staging`, and `CORS_ORIGINS` containing `"null"`.
  3. **Missing Runtime Dependencies in `backend/requirements.txt`:** `chromadb`, `sentence-transformers`, `pypdf`, `python-docx`, and `httpx` are imported at runtime inside `venv` but omitted from `backend/requirements.txt`.
  4. **Shadowed `POST /advisory` Route & Invalid `MODEL_METADATA_PATH`:** Router registration order in `backend/app/main.py` causes `advisory_router` to intercept legacy `disease_name` payloads with HTTP `422`, and `MODEL_METADATA_PATH` points to a non-existent file path.
  5. **Repository & Deployment Footprint:** `.git/` is `4,856.11 MB` (`27,731` files, no remote, `113` uncommitted workspace paths) and `AI_model/` is `3,918.18 MB` (`27,009` files), whereas the production runtime ML subset is only ~`245.10 MB` (~`233.74 MiB`).

---

## 2. Project Architecture & Folder Structure

### 2.1 System Architecture

```mermaid
flowchart LR
    subgraph FE["Frontend (frotend/ - Hybrid React + Vite + Vanilla SPA)"]
        HTML["index.html<br/>(Vanilla Pages + React Root Mounts)"]
        React["src/main.jsx -> App.jsx<br/>(Auth, AdminDashboard, MultimodalAnalysis)"]
        Vanilla["8 Vanilla Scripts<br/>(data, home, diseaseDetection, fieldHealth,<br/>cropInsights, market, reports, fieldForm)"]
        CDN["External CDNs<br/>(Leaflet, Chart.js, html2pdf, Confetti, Google Fonts)"]
    end

    subgraph BE["Backend (backend/app/main.py - FastAPI + Uvicorn)"]
        Routers["4 Routers<br/>advisory_router (4) | api_router (46)<br/>auth_router + /auth alias (10) | admin_router (17)"]
        Auth["Security & Multi-Tenancy<br/>Argon2id + HS256 JWT + Fernet<br/>Per-Farmer PostgreSQL Schemas"]
        ML["Inference & XAI Services<br/>EfficientNet-B4 (13 classes)<br/>Temporal Cross-Attention (11 classes)<br/>Grad-CAM + SHAP"]
        RAG["Advisory & Q&A Pipeline<br/>ChromaDB + all-MiniLM-L6-v2 (offline)<br/>Ollama qwen2.5:3b -> Deterministic Fallback"]
    end

    subgraph DATA["Data, Models & External APIs"]
        PG["PostgreSQL 18.6<br/>(Async SQLAlchemy + asyncpg + Alembic)"]
        AI["AI_model/ Runtime Subset (~245.1 MB)<br/>Checkpoints + 5 NPY + 4 CSV"]
        Chroma["advisory/chroma_store/<br/>(110 Chunks) + Agricultural_Sources/ (18 Docs)"]
        Ext["External Integrations<br/>Ollama (:11434) | Open-Meteo | Data.gov.in<br/>TextBee SMS | Tesseract OCR Binary"]
    end

    HTML --> React
    HTML --> Vanilla
    HTML --> CDN
    React -->|"HTTP/JSON + Bearer JWT"| Routers
    Vanilla -->|"fetch (127.0.0.1:8000 default)"| Routers
    Routers --> Auth
    Routers --> ML
    Routers --> RAG
    Auth --> PG
    Routers --> PG
    ML --> AI
    RAG --> Chroma
    RAG --> Ext
    ML --> Ext
    Routers --> Ext
```

### 2.2 Top-Level Workspace Inventory (`D:\paddy project`)

| Path | Type | File Count | Size | Git Status / Role |
|---|---|---:|---:|---|
| `.git/` | Git repository | 27,731 | 4,856.11 MB | Local history (`main` at `84a8506`); no remote |
| `AI_model/` | ML models, datasets, CSV/NPY, docs | 27,009 | 3,918.18 MB | Runtime subset (~245.10 MB) + training/eval/datasets |
| `venv/` | Python 3.12.10 virtual env | 53,572 | 1,521.46 MB | Ignored; local Python environment |
| `frotend/` | Frontend Vite + React + Vanilla SPA | 2,475 | 157.78 MB | Pre-cleanup total (includes `node_modules/` & `dist/`) |
| `backend/` | FastAPI backend, Alembic, tests | 488 | 15.65 MB | Pre-cleanup total (now 0 `__pycache__` dirs) |
| `advisory/` | ChromaDB vector store, logs, reports | 16 | 3.74 MB | Pre-cleanup total (`logs/` grew to `754,524 B` after tests) |
| `backups/` | Pre-migration code & DB dump backup | 80 | 1.29 MB | Untracked snapshot (`pre_migration_20261101_192000`) |
| `backups_sms_consent/` | Pre-SMS-consent UI backup | 3 | 405,581 B | Untracked manual snapshot |
| `backups_pre_textbee/` | Pre-TextBee integration backup | 7 | 233,858 B | Untracked manual snapshot |
| `backups_field_uuid_fix/` | Pre-UUID-fix code backup | 3 | 116,363 B | Untracked manual snapshot |
| `backups_step9_10_audit_fixes/` | `.bak` snapshots from Step 9/10 fixes | 5 | 81,804 B | Untracked manual snapshot |
| `test_gps_images/` | Sample GPS-tagged field test photos | 5 | 810,272 B | Dev/test fixture photos |
| `scratch/` | Ad-hoc Playwright/API/admin scripts | 13 | 78,848 B | Ignored dev scripts |
| `.chrome-profile-gps-home-sync/` | Ephemeral Chrome user-data dir | 602 -> **0** | 39.45 MB -> **0 B** | **Removed during Safe Cleanup** |
| Root files (`17` items) | Docs, `.bat` launchers, CDP/E2E tests | 17 | — | Dev docs, runners, E2E test scripts, `.gitignore`, `.hintrc` |

### 2.3 `AI_model/` Subdirectory Breakdown

| Subdirectory | File Count | Size | Runtime Requirement |
|---|---:|---:|---|
| `AI_model/Agricultural_Sources/` | 18 | 5.66 MB | Source corpus (`10` PDF, `6` TXT, `1` MD, `1` DOCX) for rebuilding ChromaDB |
| `AI_model/Dataset_Split/` (`train/`, `val/`, `test/`) | 20,320 | 2,038.61 MB | Training/validation/test image dataset only |
| `AI_model/gps/` (11 disease folders) | 3,070 | 270.38 MB | GPS photo dataset used for satellite pairing research |
| `AI_model/Modal/` | 0 | 0.00 MB | Empty directory |
| `AI_model/research_visualizations/` | 30 | 77.06 MB | Offline research figures (`cross_attention/`, `gradcam/`, `original_plus_channels_fixed/`) |
| `AI_model/step_1_to_4/` | 75 | 317.03 MB | Contains runtime `efficientnet_b4_phaseC_best.pth` (`222.83 MB`), plus non-runtime `efficientnet_b4_setup_v1.pth` (`74.66 MB`), `xgboost_v1/v2.json`, scripts, graphs, CSVs |
| `AI_model/step_5_to_10/` (`Step 5`–`Step 10`) | 3,496 | 1,209.44 MB | Contains runtime `step7L_controlled_best.pth` (`17.89 MB`), 5 runtime `.npy`, 4 runtime `.csv`, plus `3,096` Step 8 PNGs (`722.78 MB`), non-runtime checkpoints, and evaluation CSVs |

---

## 3. Dependency Map (Runtime vs Build vs Dev/Training)

### 3.1 Production Runtime Dependency Chain

| Layer | File / Directory | Consumers / Role |
|---|---|---|
| Backend Boot | `backend/app/main.py` | Entry point; initializes FastAPI app, lifespan ML loaders, DB engine, routers, `/static` |
| Backend Config | `backend/app/config.py`, `backend/.env` | Resolves paths, secrets, CORS, device (`cpu`), service thresholds, external URLs |
| API Routers | `backend/advisory/routers/advisory_router.py`, `backend/app/api/{routes,auth,admin}.py` | Expose 77 total route decorators across advisory, inference, fields, weather, market, reports, auth, and admin |
| Core Security | `backend/app/core/{security,crypto,dependencies,phone}.py` | Argon2id hashing, HS256 PyJWT verification, Fernet+HKDF field encryption, RBAC dependencies, E.164 normalization |
| Database & Migrations | `backend/app/db/{base,session,tenant_session}.py`, `backend/app/db/models/*.py`, `backend/app/db/repositories/*.py`, `backend/alembic.ini`, `backend/alembic/env.py`, `backend/alembic/versions/*.py` | Async SQLAlchemy ORM (11 tables), per-farmer schema switching, and 7 Alembic migration revisions |
| ML & Satellite Inference | `backend/app/models/{model_loader,multimodal_model}.py`, `backend/app/services/{prediction,multimodal_prediction,field_mapping,field_health,gradcam,shap_service,ocr_gps_service}.py` | EfficientNet-B4 classification, Temporal Cross-Attention fusion, Grad-CAM, SHAP, EXIF+Tesseract OCR GPS extraction |
| Runtime Model Assets | `AI_model/step_1_to_4/models/dl/efficientnet_b4_phaseC_best.pth` (`222,833,055 B`), `AI_model/step_5_to_10/Step 7/models_7/Step7L_Temporal_CrossAttention_m_1/step7L_controlled_best.pth` (`17,891,342 B`), `bilstm_sequences.npy` (`7,088 B`), `step6F_final_satellite_embeddings.npy` (`59,520 B`), `step7E_paired_satellite_embeddings_640x256.npy` (`655,488 B`), `shap_satellite_background.npy` (`2,528 B`), `shap_background_indices.npy` (`288 B`), `step7_verified_field_embedding_mapping.csv` (`3,006 B`), `field_locations.csv` (`1,514 B`), `step7I_final_11class_multimodal_dataset.csv` (`3,615,918 B`), `sentinel2_timeseries.csv` (`28,321 B`) | Exact 11 runtime files referenced in `backend/app/config.py` (excluding broken `MODEL_METADATA_PATH` reference) |
| RAG & LLM Advisory | `backend/app/services/{knowledge_base,llm_service,advisory_service,qa_service,advisory_logger,conversation_memory}.py`, `backend/advisory/schemas/advisory_schemas.py` | Queries `advisory/chroma_store/`, embeds via cached `all-MiniLM-L6-v2`, calls Ollama or deterministic fallback |
| Reports, Weather, Market & SMS | `backend/app/services/{weather_service,market_service,sms_service,report_service,pdf_report_service,tenant_provisioning,geo_service}.py` | Open-Meteo, Data.gov.in, TextBee, ReportLab PDFs (`backend/reports_storage/diagnostic/`), per-farmer DB schema creation |
| Frontend Build & Source | `frotend/package.json`, `frotend/vite.config.js`, `frotend/postcss.config.js`, `frotend/tailwind.config.js`, `frotend/index.html`, `frotend/src/{main.jsx,App.jsx,index.css}`, `frotend/src/api/*`, active JSX components & JS modules, `frotend/public/*`, `frotend/assets/paddy-bg.jpg` | React/Vite entry plus vanilla SPA modules & public images |

---

## 4. Frontend & Backend Technology Details

### 4.1 Frontend (`frotend/`)

- **Framework & Tooling:** Hybrid **React 19.2.8 + Vite 8.3.0 + Tailwind CSS v4.3.3** application paired with a large multi-page **vanilla JS + HTML SPA** living inside `frotend/index.html` (`4,964` lines, `350,400 B`).
  - Linter: `oxlint 1.81.0` (`.oxlintrc.json`). TypeScript `7.0.2` is installed for `.ts` typing (`src/api/client.ts`, `config.ts`, `types.ts`, `index.ts`), though `package.json` defines no `typecheck` script.
- **Entry Points & Active Architecture:**
  - `frotend/src/main.jsx` mounts `<App />` to `#react-root` and conditionally mounts `<MultimodalAnalysis />` to `#multimodal-analysis-root` (if present in `index.html`).
  - `frotend/src/App.jsx` handles route-like view states for unauthenticated/auth/admin views (`FarmerLogin`, `Register`, `ForgotPassword`, `AdminLogin`, `AdminDashboard`), while toggling `#app` vanilla page containers (`page-home`, `page-detection`, `page-field-health`, `page-multimodal-analysis`, `page-crop-insights`, `page-market-buyers`, `page-reports`) via `window.goToPage(...)`.
  - **Dead/Legacy JSX Components:** `App.jsx` imports `Welcome` and `Dashboard` (`src/components/Welcome.jsx`, `src/components/Dashboard.jsx`, which in turn pull child components such as `DiseaseDetection.jsx`, `FieldHealth.jsx`, `CropInsights.jsx`, `WeatherMarket.jsx`, `Reports.jsx`, `PredictionHistory.jsx`, `BackendStatus.jsx`), generating `oxlint` unused-import warnings because `<Welcome />` and `<Dashboard />` are not rendered in JSX; `src/components/Login.jsx` is also unreferenced. Meanwhile `frotend/index.html` renders the vanilla farmer pages powered by `src/home.js`, `src/diseaseDetection.js`, `src/fieldHealth.js`, `src/cropInsights.js`, `src/market.js`, `src/reports.js`, `src/fieldForm.js`, and `src/data.js`.
- **Production Build Defect (`vite build`):**
  - Lines `4186–4193` of `frotend/index.html` load `/src/data.js`, `/src/fieldForm.js`, `/src/diseaseDetection.js`, `/src/fieldHealth.js`, `/src/cropInsights.js`, `/src/reports.js`, `/src/market.js`, and `/src/home.js` as plain `<script src="...">` without `type="module"`.
  - Consequently, `vite build` warns on all 8 scripts and preserves `<script src="/src/*.js"></script>` verbatim inside `frotend/dist/index.html` (verified lines `4186–4193`). Only `type="module"` scripts (`/src/main.jsx` and `/src/services/fieldHealthHistory.js`) were bundled into `dist/assets/`.
- **API Integration & Hardcoded URLs:**
  - `frotend/.env` defines `VITE_API_BASE_URL=http://localhost:8000` (`import.meta.env.VITE_API_BASE_URL` in `src/api/config.ts`).
  - `frotend/index.html` (line `4252`) and vanilla scripts (`home.js`, `diseaseDetection.js`, `fieldHealth.js`, `cropInsights.js`, `market.js`, `reports.js`, `data.js`, `services/auth.js`, etc.) default to `window.API_BASE_URL || 'http://127.0.0.1:8000'` or `'http://localhost:8000'`, ignoring `VITE_API_BASE_URL` unless `window.API_BASE_URL` is injected globally.
- **External CDN Dependencies:**
  - `index.html`: Google Fonts (`fonts.googleapis.com` / `fonts.gstatic.com` — `Inter` & `Noto Sans Telugu`), Leaflet `1.9.4` CSS & JS (`unpkg.com`), Chart.js (`cdn.jsdelivr.net`), `html2pdf.js` `0.10.1` (`cdnjs.cloudflare.com`), `canvas-confetti` `1.9.2` (`cdn.jsdelivr.net`).
  - `src/index.css`: Google Fonts `Outfit` via `@import url(...)`.

### 4.2 Backend (`backend/`)

- **Entry Point & Lifecycle:** `backend/app/main.py` initializes Uvicorn/FastAPI, configures `CORSMiddleware`, registers 4 global exception handlers (`AppBaseException`, `StarletteHTTPException`, `RequestValidationError`, generic `Exception`), mounts `/static` (`backend/static`), and warms up on startup:
  1. `ModelLoader` (EfficientNet-B4)
  2. `MultimodalModelLoader` (Temporal Cross-Attention)
  3. `FieldMappingService` (GPS/field/satellite CSVs & embeddings)
  4. `SHAPService` (SHAP explainer background arrays)
  5. `init_db_engine()` + `check_db_connectivity()` (non-fatal warning if DB unreachable at boot)
- **Routers & Endpoint Inventory (`77` route decorators):**
  - `backend/advisory/routers/advisory_router.py` (**4 routes** — mounted 1st): `POST /advisory`, `POST /api/v1/advisory`, `POST /questions`, `POST /api/v1/questions`.
    - **Route Shadowing Bug:** Mounted ahead of `api_router`, so `advisory_router`'s `AdvisoryRequestSchema` (requiring `disease`) intercepts `POST /advisory` before `routes.py`'s legacy handler (`disease_name`), causing `test_ollama_llm_service.py::test_08_low_confidence_predictions` to fail with HTTP `422`.
  - `backend/app/api/routes.py` (**46 routes** — mounted 2nd): `/health`, `/health/model`, `/health/database`, `/classes`, `/fields*` (`GET/POST /fields`, `POST /fields/extract-gps`, health summary/analysis/history/threshold-config/timeseries), `/weather*`, `/qa`, `/advisory/ask`, `/api/v1/qa`, shadowed `/advisory`, `/advisory/disease`, `/predict`, `/predict/multimodal`, `/predictions*`, `/reports*` (generate/list/get/PDF download), `/explain/gradcam`, `/explain/shap`, `/market*`, `/buyers*` + SMS dispatch.
  - `backend/app/api/auth.py` (**10 routes** — mounted at `/api/v1/auth*` & `/api/v1/admin*`, plus unprefixed `/auth*` direct aliases added dynamically in `main.py` lines `159–173`): `/auth/register`, `/auth/login`, `/auth/me`, `/admin/provision`, `/admin/promote`, `/admin/system-status`, `/auth/forgot-password`, `/auth/resend-otp`, `/auth/verify-otp`, `/auth/reset-password`.
  - `backend/app/api/admin.py` (**17 routes** — dual-mounted under both `/api/admin` and `/api/v1/admin`): `/dashboard/overview`, `/overview`, `/farmers`, `/farmers/{farmer_id}`, `/farmers/{farmer_id}/status`, `/analytics/{diseases,predictions,trends}`, `/disease-analytics`, `/system/health`, `/system-health`, `/reports`, `/reports/{report_id}/download`, `/audit-logs`, `/satellite/overview`, `/satellite/fields/{field_id}/timeseries`, `/market/overview`.
- **Services (`20` files in `backend/app/services/`) & Schemas (`13` files in `backend/app/schemas/` + `advisory_schemas.py`):**
  - `ocr_gps_service.py` searches `PATH` and hardcoded Windows install folders (`C:\Program Files\Tesseract-OCR\tesseract.exe`, etc.) for external `tesseract` binary; EXIF extraction works without it, while overlay OCR fallback requires OS-installed Tesseract.
  - `weather_service.py` queries Open-Meteo (`https://api.open-meteo.com/v1/forecast`); `market_service.py` queries Data.gov.in; `sms_service.py` supports TextBee (`https://api.textbee.dev/api/v1`), MSG91, generic webhook, or dev mock.
- **Python Dependency Drift (`backend/requirements.txt` vs `venv`):**
  - `backend/requirements.txt` lists `19` packages (`fastapi`, `uvicorn[standard]`, `python-multipart`, `python-dotenv`, `pydantic`, `pillow`, `numpy`, `torch`, `torchvision`, `shap`, `requests`, `sqlalchemy`, `asyncpg`, `greenlet`, `alembic`, `reportlab`, `argon2-cffi`, `pyjwt`, `cryptography`), all installed inside `.\venv` (`Python 3.12.10`).
  - **5 packages imported by runtime modules are installed in `.\venv` but MISSING from `backend/requirements.txt`:**
    1. `chromadb` (`1.5.9`) — imported in `knowledge_base.py`
    2. `sentence-transformers` (`6.3.0`) — imported in `knowledge_base.py`
    3. `pypdf` (`6.21.2`) — imported in `knowledge_base.py`
    4. `python-docx` (`1.2.0`) — imported in `knowledge_base.py`
    5. `httpx` (`0.29.0`) — imported in `llm_service.py`
  - **Note on Python Environments:** System Python lacks `sqlalchemy`, `asyncpg`, `greenlet`, `alembic`, `reportlab`, `chromadb`, `sentence-transformers`, `pypdf`, and `python-docx` — deployment must run exclusively from `.\venv` or a cleanly built environment from a complete `requirements.txt`. `pytest` and `playwright` are not installed in either environment.

---

## 5. Model & Knowledge-Base Dependencies

### 5.1 Image Disease Classification (`EfficientNet-B4`)

- **Runtime Checkpoint:** `AI_model/step_1_to_4/models/dl/efficientnet_b4_phaseC_best.pth` (`222,833,055 B`, SHA-256 prefix `54310355960c2806`).
- **Classes (`13`):** `bacterial_leaf_blight`, `bacterial_leaf_streak`, `bacterial_panicle_blight`, `blast`, `brown_spot`, `dead_heart`, `downy_mildew`, `hispa`, `leaf_scald`, `leaf_smut`, `normal`, `sheath_blight`, `tungro`.
- **Broken Metadata Config Path:** `MODEL_METADATA_PATH` in `backend/app/config.py:98`, `backend/.env`, and `backend/.env.example` points to `../AI_model/step_1_to_4/STEP_4A_EfficientNet_B4_metadata.json`, whereas the actual file resides inside `AI_model/step_1_to_4/photoes_graphs_csv_files/STEP_4A_EfficientNet_B4_metadata.json`. (Startup still succeeds because classes are defined in `config.DISEASE_CLASSES`.)

### 5.2 Multimodal Satellite & Temporal Fusion + XAI

- **Model Architecture (`TemporalCrossAttentionModel` in `multimodal_model.py`):** EfficientNet-B4 1792-d image projection + 2-layer BiLSTM over satellite sequences + 8-head cross-attention + fusion classifier across `11` classes (`weights_only=False` checkpoint loading).
- **Runtime Checkpoint:** `AI_model/step_5_to_10/Step 7/models_7/Step7L_Temporal_CrossAttention_m_1/step7L_controlled_best.pth` (`17,891,342 B`, SHA-256 prefix `1a54853f078a571d`).
- **Required Satellite & SHAP Assets (`9` files):**
  - `AI_model/step_5_to_10/Step 5/models_5/bilstm_sequences.npy` (`7,088 B`)
  - `AI_model/step_5_to_10/Step 6/models_6/step6F_final_satellite_embeddings.npy` (`59,520 B`)
  - `AI_model/step_5_to_10/Step 7/models_7/step7E_paired_satellite_embeddings_640x256.npy` (`655,488 B`)
  - `AI_model/step_5_to_10/Step 10/models_10/shap_satellite_background.npy` (`2,528 B`)
  - `AI_model/step_5_to_10/Step 10/models_10/shap_background_indices.npy` (`288 B`)
  - `AI_model/step_5_to_10/Step 7/step7_verified_field_embedding_mapping.csv` (`3,006 B`)
  - `AI_model/step_5_to_10/Step 5/text_and_csv_files_5/field_locations.csv` (`1,514 B`)
  - `AI_model/step_5_to_10/Step 7/text_and_csv_files_7/step7I_final_11class_multimodal_dataset.csv` (`3,615,918 B`)
  - `AI_model/step_5_to_10/Step 5/code_5/sentinel2_timeseries.csv` (`28,321 B`)
- **Footprint Observation:** Total runtime `AI_model` checkpoint + satellite + SHAP payload is **245,098,068 B (~233.74 MiB / 245.10 MB)**, versus `3,918.18 MB` across all of `AI_model/`.

### 5.3 ChromaDB RAG & Ollama LLM

- **Vector Store:** `advisory/chroma_store/` (`chroma.sqlite3` `3,018,752 B` + HNSW index dir `e63d92e2-efe6-4f04-b555-5593001a5797/`) holds collection **`paddy_disease_knowledge`** with **`110` indexed chunks**.
- **Source Documents:** `AI_model/Agricultural_Sources/` contains `18` verified agricultural documents (`10` IRRI PDFs, `6` `.txt` schedules/guides, `1` `.md`, `1` `.docx`).
- **Offline Embedding Requirement:** `backend/app/services/knowledge_base.py` hardcodes `os.environ["HF_HUB_OFFLINE"] = "1"` and `os.environ["TRANSFORMERS_OFFLINE"] = "1"` for `SentenceTransformer("all-MiniLM-L6-v2")`. Target deployment servers/containers MUST pre-populate the HuggingFace model cache (`HF_HOME`).
- **LLM & Fallback Behavior (`llm_service.py`):** Configured for local Ollama (`http://localhost:11434`, model `qwen2.5:3b`, timeout `60.0s`, temperature `0.2`). When Ollama is unreachable or times out, `LLM_FALLBACK_TO_DETERMINISTIC=True` falls back to structured RAG retrieval rules (`RAG_SIMILARITY_THRESHOLD=0.35`, `CONVERSATION_HISTORY_LIMIT=5`) enforcing Step 10 safety guardrails.
- **Process-Local Memory & Logging:** `ConversationMemoryService` stores conversation turns in an in-memory `_sessions` dict (not shared across multiple Uvicorn workers), and `advisory_logger.py` mirrors interaction logs to both `advisory/logs/advisory_interactions.jsonl` and `backend/advisory/logs/advisory_interactions.jsonl` (`754,524 B` each post-verification).

---

## 6. Database & Environment Requirements

### 6.1 PostgreSQL Schema & Migrations

- **Engine Config (`app/db/session.py`):** Async SQLAlchemy (`postgresql+asyncpg`), pool size `5`, max overflow `10`.
- **Tables (`11` SQLAlchemy models under `backend/app/db/models/`):**
  `farmers`, `fields`, `prediction_history`, `satellite_observations`, `weather_records`, `reports`, `market_prices`, `buyers`, `field_health_analyses`, `password_reset_otps`, `admin_audit_logs`.
- **Alembic Revisions (`7` scripts under `backend/alembic/versions/`):**
  1. `00ef7277e811_create_initial_schema_seven_tables.py`
  2. `3b10bb821b3d_add_buyer_coordinates.py`
  3. `c748e89f1d2a_add_farmers_and_prediction_farmer_id.py`
  4. `e8f91a2b3c4d_add_tenant_isolation_and_mobile_to_farmers.py`
  5. `f9a1b2c3d4e5_add_password_reset_otps_table.py`
  6. `a1b2c3d4e5f6_add_farmer_id_to_fields.py`
  7. `b2c3d4e5f6a7_create_field_health_analyses_table.py`
- **Multi-Tenant Provisioning Risk (`tenant_provisioning.py` & `auth.py`):** On farmer registration, the backend opens a direct `asyncpg` connection as role `postgres` (reusing `POSTGRES_PASSWORD`) to `CREATE ROLE` and `CREATE SCHEMA` per farmer, plus clone tenant tables. Managed cloud PostgreSQL providers typically disallow superuser/`CREATEROLE` connections from application containers.

### 6.2 Environment Variables Inventory (Secrets Redacted)

| Variable | Current `backend/.env` | `.env.example` / Default Note | Deployment Consideration |
|---|---|---|---|
| `PROJECT_NAME`, `API_VERSION` | `"Paddy Farming Assistant API"`, `"v1"` | Matches | Safe |
| `ENVIRONMENT`, `DEBUG` | `"development"`, `"True"` | Dev defaults | **Must switch to `production` & `False`** |
| `HOST`, `PORT` | `"127.0.0.1"`, `"8000"` | Loopback only | Bind `0.0.0.0` behind reverse proxy if containerized |
| `CORS_ORIGINS` | `"http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000,http://localhost:4173,http://127.0.0.1:4173,null"` | Includes `"null"` origin | **Remove `"null"` & dev localhost origins; add prod domain** |
| `MAX_UPLOAD_SIZE_MB` | `"10"` | 10 MB | Matches Nginx/proxy upload limit planning |
| `DEVICE` | `"cpu"` | CPU inference | Switch only if GPU host provisioned |
| `EFFICIENTNET_CHECKPOINT_PATH` | `../AI_model/step_1_to_4/models/dl/efficientnet_b4_phaseC_best.pth` | Valid relative path | Ensure present in release artifact |
| `MODEL_METADATA_PATH` | `../AI_model/step_1_to_4/STEP_4A_EfficientNet_B4_metadata.json` | Missing at this path | Update to `.../photoes_graphs_csv_files/STEP_4A_EfficientNet_B4_metadata.json` |
| `MULTIMODAL_CHECKPOINT_PATH` | `../AI_model/step_5_to_10/Step 7/models_7/Step7L_Temporal_CrossAttention_m_1/step7L_controlled_best.pth` | Valid relative path | Ensure present in release artifact |
| `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | `127.0.0.1`, `5432`, `paddy_farming_staging`, `paddy_app`, `<REDACTED>` | Staging DB configured | Point to prod DB & rotate password |
| `JWT_SECRET_KEY`, `JWT_ALGORITHM`, `JWT_ACCESS_TOKEN_EXPIRE_MINUTES` | `<REDACTED>`, `"HS256"`, `<REDACTED>` | Enforces >=32-char secret | Rotate per environment |
| `TENANT_ENCRYPTION_KEY` | Optional in config (HKDF-SHA256 derived from `JWT_SECRET_KEY` if unset) | Not explicitly set in `.env` | Set dedicated key in prod for independent key rotation |
| `MARKET_SERVICE_ENABLED`, `DATAGOVIN_API_KEY` | `True`, `<REDACTED>` | Live govt API key present | Keep secret in vault |
| `TEXTBEE_API_KEY`, `TEXTBEE_DEVICE_ID`, `TEXTBEE_BASE_URL` | `<REDACTED>`, `<REDACTED>`, `https://api.textbee.dev/api/v1` | Live keys active even when `ENVIRONMENT=development` | Causes live network SMS attempts unless overridden/mocked |
| `LLM_PROVIDER`, `OLLAMA_BASE_URL`, `OLLAMA_MODEL`, `LLM_REQUEST_TIMEOUT_SECONDS`, `LLM_TEMPERATURE`, `LLM_MAX_TOKENS`, `LLM_FALLBACK_TO_DETERMINISTIC` | `ollama`, `http://localhost:11434`, `qwen2.5:3b`, `60.0`, `0.2`, `<REDACTED>`, `True` | Loopback Ollama URL | Configure sidecar/service URL or accept deterministic fallback |
| `RAG_SIMILARITY_THRESHOLD`, `CONVERSATION_HISTORY_LIMIT`, `ADVISORY_LOG_DIR` | `0.35`, `5`, `advisory/logs` | Matches codebase | Ensure `ADVISORY_LOG_DIR` is writable & persisted |
| `VITE_API_BASE_URL` (`frotend/.env`) | `http://localhost:8000` | Frontend build-time URL | Set to public API origin & unify vanilla JS config |

---

## 7. Git Repository & Backup Status

- **Repository State:** Single branch `main` at commit `84a8506` (*"Initial commit: backend, frontend, models, and scripts"*), **no configured git remote** (`git remote -v` empty).
- **Working Tree Dirtiness:** `git status --short` reports **`113` uncommitted paths** (`42` tracked modified files, `71` untracked entries).
- **Repository Size & `.gitignore` Gaps:** `.git/` consumes **`4,856.11 MB` (`27,731` files)** due to committed large binaries/datasets in the initial commit. Root `.gitignore` ignores `.env`, `venv/`, `frotend/node_modules/`, `frotend/dist/`, `backups/`, `scratch/`, `*.log`, and `.pth`/dataset patterns, **but does NOT ignore** `backups_field_uuid_fix/`, `backups_pre_textbee/`, `backups_sms_consent/`, `backups_step9_10_audit_fixes/`, `.chrome-profile-*`, `advisory/chroma_store/`, or `backend/advisory/logs/`.
- **Backup Recommendation:** Because there is no remote backup and `113` paths are uncommitted, create an off-workspace archive (or push a clean branch after secret scan) plus a fresh `pg_dump` + `pg_dumpall --globals-only` backup of PostgreSQL **before** deleting any uncertain files or rewriting `.git/` history.

---

## 8. Safe Cleanup Executed (Files Removed & Reasons)

All Phase 5 removals targeted strictly verified disposable caches/logs/profiles without touching source code, checkpoints, datasets, migrations, or ChromaDB. Full JSON audit trail stored in `cleanup_log.json` (workspace-external scratch directory).

| Target Path (Relative) | Type | Files Removed | Bytes Freed | Reason for Removal | Runtime Impact & Verification |
|---|---|---:|---:|---|---|
| `advisory/__pycache__/` | Python bytecode dir | 1 | 1,138 B | Gitignored Python `.pyc` cache | Zero impact; `0` remaining in `advisory/` |
| `backend/__pycache__/` + `15` nested dirs under `backend/{advisory,alembic,app,scratch,scripts}` | Python bytecode dirs (16 total) | 164 | 2,400,615 B | Gitignored Python `.pyc` caches auto-generated on execution | Zero impact; `0` remaining in `backend/` (using `-B`) |
| `backend/tmp_mpl/fontlist-v390.json` | Matplotlib font cache | 1 | 74,595 B | Legacy Matplotlib 3.9 cache superseded by 3.11 | Zero impact; stays removed |
| `backend/tmp_mpl/fontlist-v3.11.0.json` | Matplotlib font cache | 1 | 97,566 B | Auto-generated Matplotlib font cache (`backend/tmp_mpl/` is gitignored) | **Note:** Auto-regenerated (`97,566 B`) when `SHAPService` imported `matplotlib` during Uvicorn check |
| `backend/uvicorn_stdout.log` | Empty log file | 1 | 0 B | 0-byte leftover Uvicorn stdout capture | Zero impact; stays removed |
| `backend/uvicorn_stderr.log` | Empty log file | 1 | 0 B | 0-byte leftover Uvicorn stderr capture | Zero impact; stays removed |
| `backend_server.log` | Dev server log | 1 | 9,444 B | Stale Nov 20 dev Uvicorn output from E2E harness (`*.log` gitignored) | Zero impact; stays removed |
| `frontend_server.log` | Dev server log | 1 | 1,565 B | Stale Nov 20 dev Vite output (`*.log` gitignored) | Zero impact; stays removed |
| `.chrome-profile-gps-home-sync/` | Chromium user-data-dir | 602 | 41,368,629 B | Ephemeral Chrome cache generated by `backend/test_e2e_gps_home_sync.py` | Zero impact; stays removed |
| **TOTAL REMOVED** | **24 Targets** | **773** | **43,953,552 B (41.92 MB)** | Verified disposable caches & logs only | All post-cleanup smoke checks & startup unaffected |

*(Protected `venv/` caches (`~19,202` `.pyc` files inside third-party site-packages) and `backups/` internals were intentionally left untouched.)*

---

## 9. Uncertain & Candidate Files Retained (Awaiting Explicit Approval)

Per project rules, **zero uncertain files, backups, datasets, checkpoints, logs with domain history, or UI assets were deleted**. Below is the per-candidate evaluation required before pruning or archiving prior to deployment:

| Relative Path | Type & Purpose | Why Appears Unnecessary / Uncertain | App Reference Check | Risk if Removed | Recommendation |
|---|---|---|---|---|---|
| `backups/` (80 files, `1.29 MB`), `backend/backups/` (3 files, `106.9 KB`) | Nov 2026 pre-migration PostgreSQL `.dump`, `globals.sql`, old Alembic scripts & report copies | Pre-migration rollback snapshots (`paddy_farming_db_verified_pre_migration.dump` `fed676b2...` differs from `paddy_farming_db_custom.dump` `c6109752...`) | Not referenced by runtime app | Loss of historical DB/migration rollback snapshot | **Archive** externally off-repo; exclude from deploy image |
| `backups_field_uuid_fix/` (3 files, `116 KB`), `backups_pre_textbee/` (7 files, `234 KB`), `backups_sms_consent/` (3 files, `406 KB`), `backups_step9_10_audit_fixes/` (5 `.bak` files, `82 KB`) | Manual pre-patch copies of edited `.py`/`.jsx`/`.js`/`.html` files | Redundant superseded code backups superseded by current workspace files | None | Low risk if git commit is taken first; loses quick diff vs pre-patch state | **Delete upon approval** after committing git baseline |
| `AI_model/step_1_to_4/models/ml/xgboost_v1.json` & `xgboost_v2.json` (`10,438,523 B` each) | Classical baseline ML checkpoints | **Exact byte-for-byte duplicate pair** (identical SHA-256 prefix `c95981e08569e09b`); neither used at runtime | None in `backend/app` | Violates rule protecting checkpoints if removed unapproved | **Retain / Archive** `v1`, delete duplicate `v2` only with explicit approval |
| `AI_model/step_1_to_4/models/dl/efficientnet_b4_setup_v1.pth` (`74.66 MB`), non-runtime `Step 7` checkpoints (`step7L_controlled_final.pth`, `Step7L_Temporal_CrossAttention_m/*.pth`) | Intermediate / non-best training checkpoints | Not loaded by `backend/app/config.py` (which uses `phaseC_best` & `Step7L_Temporal_CrossAttention_m_1/step7L_controlled_best.pth`) | None at runtime | Loses reproducibility for earlier ablation experiments | **Archive** outside deploy artifact; retain in research archive |
| `AI_model/Modal/` (0 files) | Empty directory | Unused leftover placeholder | None | None | **Delete upon approval** |
| `AI_model/Dataset_Split/` (`20,320` files, `2,038.61 MB`), `AI_model/gps/` (`3,070` files, `270.38 MB`), `AI_model/research_visualizations/` (`77.06 MB`), `AI_model/step_5_to_10/Step 8/` PNGs (`3,096` files, `722.78 MB`) | Raw datasets, research plots, and Grad-CAM batch visualization outputs | Combined **~3.11 GB** not read by FastAPI runtime | Referenced only by offline training/research scripts | Critical research assets protected by Phase 3 rule | **Retain** locally / **Exclude via `.dockerignore`/deploy filter** |
| `backend/reports_storage/diagnostic/` (`32` PDF/JSON files, `136,461 B`), `backend/static/visualizations/gradcam/` (`59` JPG files, `2,037,613 B`) | Generated PDF reports and Grad-CAM heatmap images | Many likely originate from Step 11 tests; DB was unreachable in sandbox to cross-check active `reports`/`prediction_history` FK paths | `/static/visualizations/...` and `/reports/{id}/download` serve files on disk by stored path | Deleting files referenced by live DB rows breaks download/UI image links | **Retain** until live DB foreign-key cross-check runs |
| `advisory/logs/advisory_interactions.jsonl` & `backend/advisory/logs/advisory_interactions.jsonl` (`754,524 B` each, exact duplicates) | Dual-mirrored JSONL audit log of Q&A & advisory runs | `advisory_logger.py` mirrors writes to both files (`DEFAULT` + fallback/mirror path); includes offline test traffic | Written at runtime by `advisory_logger.py` | Losing prod/eval interaction history | **Retain**; truncate/rotate test entries only upon explicit approval |
| `advisory/*.json`, `advisory/*.md` (`8` evaluation/test reports), `backend/advisory/evaluation/*`, `backend/*.json` (`step_11d`, `step_11e_5`, `qa_20_questions`), `paddy_qa_disease_testing_report.md` | Model & RAG/QA evaluation reports (`expert_evaluation_review.md` still `0/30 reviewed`) | Non-runtime documentation/audit JSON & Markdown outputs | None at runtime | Loses Step 8–12 evaluation provenance | **Retain / Archive** outside production container |
| `scratch/` (`13` files, `78.8 KB`), `backend/scratch/` (`4` files, `3.5 KB`), `inspect_page.py`, root `test_*.py`, `backend/{test_*,verify_*,cleanup_*,check_*}.py`, `backend/scripts/` (`35` files), `backend/test_images/` (`20` files), `test_gps_images/` (`5` files), `frotend/test_*.{js,mjs}` (`18` files) | Dev, migration, seeding (`seed_database.py`, `import_market_buyer_csv.py`), DB cleanup, and verification scripts/fixtures | **Never delete indiscriminately**: `backend/scripts/seed_database.py`, `setup_postgres_db.py`, `build_knowledge_base.py`, `import_market_buyer_csv.py`, and `import_buyer_coordinates.py` may be needed for production DB/Chroma initialization | CLI operational scripts (`scripts/`), dev test harnesses (`test_*`, `scratch/`) | Deleting seeding/setup scripts breaks repeatable prod DB/KB provisioning | **Retain** `backend/scripts/` seeding/setup tools & core tests; **Archive/Prune** ad-hoc `scratch/` & debug tests only upon approval |
| `frotend/` unreferenced files (`src/App.css`, `src/assets/{hero.png,react.svg,vite.svg,paddy-bg.webp}`, `src/components/Login.jsx`, `public/icons.svg`, `sample_response.json`, `frotend/assets/paddy-banner.png`, `public/assets/leaves/leaf-brown-spot.jpg` [byte-identical to `leaf-blast.jpg`], `public/assets/{crop-insights-hero.png,field-health-background.png,image copy.png,multimodal-hero-banner.jpg}`, `frotend/src/assets/images/` [11 images, byte-identical copies of `public/assets/`, only checked by `test_field_health_redesign.js`], unused `Dashboard.jsx` & `Welcome.jsx` imports) | Vite template leftovers, duplicate images (~`16+ MB`), legacy unused React components | Left over across iterative UI redesigns (`src/assets/images/` alone duplicates `public/assets/`) | Unreferenced by active runtime UI (`index.html`, `main.jsx`, `App.jsx` active flow) | Removing `src/assets/images/` breaks `test_field_health_redesign.js` regex checks unless test is updated; removing dead assets carries low runtime risk | **Delete duplicate/Vite-template assets upon explicit approval** after verifying dynamic image paths |
| `run_servers.bat`, `start_backend.bat`, `start_frontend.bat`, `OLLAMA_LOCAL_LLM_SETUP_GUIDE.md` | Local Windows launchers & Ollama guide | Development conveniences (`start_backend.bat` hardcodes `POSTGRES_DB=paddy_farming_staging`) | None at runtime; useful for local dev | Breaks local quick-start workflow | **Retain** for local dev; use process manager/Docker for prod |

---

## 10. Post-Cleanup Verification Results

### 10.1 Critical Assets, Checkpoints, ChromaDB & Clean State

Re-verified post-cleanup on `D:\paddy project`:
- **Source `__pycache__` Count:** `0` in `advisory/`, `0` in `backend/`.
- **Checkpoints & Runtime ML Assets:** All `11` runtime ML/CSV/NPY files, `18` `AI_model/Agricultural_Sources/` documents, `7` Alembic migration scripts (`backend/alembic/versions/`), `backend/alembic.ini`, `backend/alembic/env.py`, `backend/.env`, `frotend/.env`, `frotend/index.html`, `frotend/src/App.jsx`, and `frotend/src/main.jsx` verified present (`[OK]`), including:
  - `efficientnet_b4_phaseC_best.pth`: `222,833,055 B` (SHA-256 prefix `54310355960c2806`)
  - `step7L_controlled_best.pth`: `17,891,342 B` (SHA-256 prefix `1a54853f078a571d`)
- **ChromaDB Integrity:** `advisory/chroma_store/chroma.sqlite3` (`3,018,752 B`) opened cleanly via `chromadb.PersistentClient`; collection **`paddy_disease_knowledge`** reports **`110` chunks** intact. *(Note: opening SQLite via `PersistentClient` updates SQLite file header metadata, shifting its SHA-256 prefix to `1b2a9b63a748fe04` while keeping collection count unchanged.)*

### 10.2 FastAPI Startup Verification (`127.0.0.1:8099` with `venv\Scripts\python.exe -B`)

| Check | Result | Observed Output |
|---|---|---|
| Uvicorn Boot | **PASS** (`11.0s`) | `EfficientNet-B4`, `Multimodal Cross-Attention`, `FieldMappingService`, and `SHAPService` warmed up cleanly on `cpu` |
| `GET /` | **HTTP 200 OK** | Project metadata JSON returned |
| `GET /health` | **HTTP 200 OK** | `{"status":"healthy","service":"Paddy Farming Assistant API","version":"v1"}` |
| `GET /health/model` | **HTTP 200 OK** | `{"status":"loaded","model_loaded":true,"device":"cpu","checkpoint_available":true,"multimodal_status":"loaded","multimodal_model_loaded":true,"multimodal_checkpoint_available":true}` |
| `GET /classes` | **HTTP 200 OK** | `total_classes: 13` |
| `GET /health/database` | **Timed Out** | Expected in network-isolated sandbox where PostgreSQL `127.0.0.1:5432` is unreachable (`21s` asyncpg connect timeout -> `operational_error`; app stayed running) |

### 10.3 Frontend Lint & Production Build Verification (`frotend/`)

- **`npm run lint` (`oxlint`):** Exited `0` — **`Found 108 warnings and 0 errors. Finished in 437ms on 54 files with 104 rules using 16 threads.`**
- **`npm run build` (`vite build`):** Exited `0` (`built in 2.07s`, `42 modules transformed`), generating `dist/index.html` (`350.36 kB`), `dist/assets/index-CzL2kI3O.css` (`125.90 kB`), `dist/assets/index-ip5aftdi.js` (`475.94 kB`), `paddy-bg-BOzPzQoV.jpg` (`753.20 kB`), and `Golden-Hour Rice Field Plowing-Bkm38Go0.png` (`2,541.73 kB`) — **WITH 8 CRITICAL BUILD WARNINGS:** Vite refused to bundle `/src/data.js`, `/src/fieldForm.js`, `/src/diseaseDetection.js`, `/src/fieldHealth.js`, `/src/cropInsights.js`, `/src/reports.js`, `/src/market.js`, and `/src/home.js` due to missing `type="module"` attributes, leaving raw `/src/*.js` tags inside `frotend/dist/index.html`.

### 10.4 Offline Safe Test Suites Executed (`venv\Scripts\python.exe -B` & `node`)

**Backend Python Suites (10 Executed: 8 PASSED, 2 FAILED):**

| Test Suite | Result | Duration / Scope & Observed Failure Cause |
|---|---:|---|
| `backend/test_step1_security.py` | **PASS** | `1.44s` (JWT/Argon2id/Fernet/RBAC security tests) |
| `backend/test_field_mapping.py` | **PASS** | `23.18s` (GPS/field/embedding mapping lookup) |
| `backend/test_predict_sms_route.py` | **PASS** | `22.94s` (Prediction SMS background trigger & E.164/error isolation) |
| `backend/test_field_uuid_lookup.py` | **PASS** | `26.82s` (UUID lookup & clean 404 handling) |
| `test_e2e_sms_consent.py` | **PASS** | `26.66s` (`Ran 5 tests in 24.112s - OK`) |
| `backend/test_step10_guardrails_memory.py` | **PASS** | `35.45s` (`Ran 15 tests in 6.245s - OK`) |
| `backend/test_qa_routing_fixes.py` | **PASS** | `36.48s` (QA routing, disambiguation & deterministic fallback) |
| `backend/advisory/tests/test_advisory_endpoints.py` | **PASS** | `41.03s` (`Ran 10 tests in 8.114s - OK`) |
| `backend/test_textbee_sms.py` | **FAIL (rc=1)** | `24.48s` — `test_otp_password_reset_compatibility` failed `assert res.success is True` (`line 202`): `backend/.env` defines `TEXTBEE_API_KEY` + `TEXTBEE_DEVICE_ID`, so `send_otp()` selects real `textbee` provider and fails offline network POST to `api.textbee.dev` instead of entering dev mock mode |
| `backend/test_ollama_llm_service.py` | **FAIL (rc=1)** | `29.95s` (`Ran 10 tests, FAILED failures=1`) — `test_08_low_confidence_predictions` got `422 != 200` on `POST /advisory` with legacy payload `{"disease_name": "blast", "confidence": 0.45}` because `advisory_router` is mounted before `api_router` in `app/main.py` and enforces `AdvisoryRequestSchema.disease` |

**Frontend Node Scripts (8 Offline Executed: 5 PASSED, 3 FAILED):**

| Test Script (`frotend/`) | Result | Scope & Exact Failure Details |
|---|---|---|
| `test_field_health_redesign.js` | **PASS** | `71 PASSED, 0 FAILED` |
| `test_gps_metadata_extraction.js` | **PASS** | `30 PASSED, 0 FAILED` |
| `test_login_flow_correction.mjs` | **PASS** | Passed |
| `test_redesigned_farmer_login_verification.mjs` | **PASS** | Passed |
| `test_registration_form_corrections.mjs` | **PASS** | `FAILED: 0` |
| `test_farmer_logout_verification.mjs` | **FAIL (rc=1)** | `7` assertions passed; **1 failed**: `index.html handleLogout clears usernameInput DOM element` |
| `test_reports_view_fix.js` | **FAIL (rc=1)** | **`15 / 38 PASSED, 23 FAILED`**: regex/DOM drift between current `index.html` / `reports.js` and `#reports-detail-view`, buttons, loading/error containers, items 1/2/3/4/7/9/11/12, Top-3 predictions, and `#reports?id=...` routing checks |
| `test_step4a_frontend_auth_verification.mjs` | **FAIL (rc=1)** | `8` assertions passed; **1 failed**: `AdminDashboard.jsx queries backend status` |

### 10.5 Tests Not Executed & Reasons

| Category / Test Scripts | Reason Not Executed |
|---|---|
| DB CRUD, Auth, Migration, Market, Buyer, Field Health, Weather & Reports Integration (`test_database_*.py`, `test_farmer_predictions_isolation.py`, `test_field_health_*.py`, `test_market_buyer_endpoints.py`, `test_step_11g_*`, `test_step_11h_*`, `test_step_11i_*`, `test_timeseries_endpoint.py`, `backend/scripts/verify_*.py`, `verify_step_11c_final.py`, `verify_step_11d_ai_integration.py`) | PostgreSQL `127.0.0.1:5432` is unreachable inside the isolated sandbox (`asyncpg` connection timeout), and modifying code/DB state is prohibited |
| Live Weather / Market Network Tests (`test_weather_service.py`, `test_weather_endpoints.py`, `test_field_weather_integration.py`, live Data.gov.in / TextBee checks) | External internet access is disabled in the sandbox |
| Live Prediction / Explainability HTTP Suites (`test_predict.py`, `test_multimodal_predict.py`, `test_gradcam_endpoint.py`, `test_shap_endpoint.py`, `test_cross_model_consistency.py`) | Target live HTTP server (`127.0.0.1:8000`) / PostgreSQL DB or real upload persistence |
| Browser E2E / CDP Suites (`test_5_real_user_e2e.py`, `test_cdp_*.py`, `test_e2e_gps_home_sync.py`, `inspect_page.py`, `test_reg_debug.py`, `test_typing.py`, `scratch/*`, `frotend/test_*_integration.js`, `frotend/test_final_e2e_integration_audit.js`, `frotend/test_frontend_backend_connection.js`, `frotend/test_home_redesign.js`, `frotend/test_gps_privacy_verification.js`, `frotend/test_sms_consent_verification.mjs`) | Require simultaneously running backend + frontend servers, live DB, or Chrome/DevTools; `playwright` is also not installed (`NOT INSTALLED`) |
| RAG / Evaluation Harnesses (`test_step_8_retrieval.py`, `verify_step_8.py`, `test_15_fertilizer_questions.py`, `test_17_farmer_questions.py`, `test_qa_advisory_evaluation.py`, `test_steps_9_and_10_verification.py`, `run_qa_20_questions_test.py`) | Hardcode `C:\paddy project` paths, require running server on `:8000`, or hit live Ollama (`test_complete_disease_wise_advisory.py`) |
| Broken / External Fixture Scripts (`test_gps_system.py`, `verify_step_11d_7_class_consistency.py`) | `test_gps_system.py` references an external user image path; `verify_step_11d_7_class_consistency.py` opens the missing `MODEL_METADATA_PATH` (`STEP_4A_EfficientNet_B4_metadata.json` at `AI_model/step_1_to_4/`) |

---

## 11. Remaining Deployment Blockers (Prioritized)

| Priority | Blocker | Concrete Evidence |
|---|---|---|
| **P0 (Critical)** | **Broken Production Frontend Bundle** | `frotend/dist/index.html` leaves 8 unbundled `<script src="/src/*.js">` tags (`vite build` omits scripts without `type="module"`), breaking all vanilla farmer pages when `dist/` is served in production |
| **P0 (Critical)** | **Hardcoded Localhost API URLs in Frontend** | Vanilla JS & `index.html` fall back to `'http://127.0.0.1:8000'` / `'http://localhost:8000'` instead of unified `import.meta.env.VITE_API_BASE_URL` |
| **P0 (Critical)** | **Incomplete `backend/requirements.txt`** | Missing 5 runtime-imported packages (`chromadb`, `sentence-transformers`, `pypdf`, `python-docx`, `httpx`), which would crash fresh server/container builds |
| **P0 (Critical)** | **Development Env & Insecure CORS in `backend/.env`** | `ENVIRONMENT=development`, `DEBUG=True`, `HOST=127.0.0.1`, `POSTGRES_DB=paddy_farming_staging`, `"null"` in `CORS_ORIGINS`, live TextBee keys overriding dev mock behavior |
| **P1 (High)** | **Shadowed `POST /advisory` Contract** | `advisory_router` mounted before `api_router` breaks `disease_name` callers with HTTP `422` (`test_ollama_llm_service.py`) |
| **P1 (High)** | **Postgres Superuser Tenant Provisioning & Auth Gaps** | `register_farmer` connects directly as `"postgres"` (`CREATE ROLE`/`CREATE SCHEMA`), incompatible with restricted managed Postgres roles; several endpoints use `get_optional_user` allowing anonymous access; multi-worker deployments lose in-memory `ConversationMemoryService._sessions`, `MarketService` cooldown state, and local disk PDFs/Grad-CAM JPGs unless shared storage/Redis is added |
| **P1 (High)** | **External Host Dependencies** | Production host requires pre-cached `all-MiniLM-L6-v2` HuggingFace weights (`HF_HUB_OFFLINE=1`), OS `tesseract` binary (for OCR GPS fallback), and Ollama (`qwen2.5:3b`) unless running deterministic RAG fallback |
| **P1 (High)** | **Broken `MODEL_METADATA_PATH` Default** | `config.py`, `.env`, and `.env.example` point to non-existent `AI_model/step_1_to_4/STEP_4A_EfficientNet_B4_metadata.json` |
| **P2 (Medium)** | **Workspace & `.git` Bloat + Uncommitted Changes** | `.git/` (`4.85 GB`), `AI_model/` (`3.92 GB` vs ~`245.1 MB` runtime subset), `113` uncommitted paths, no git remote, `.gitignore` missing `chroma_store/` & manual backup dirs |
| **P2 (Medium)** | **CDN Reliability, Drifted Tests & Hardcoded Paths** | External CDNs (`unpkg`, `jsdelivr`, `cdnjs`, Google Fonts) add third-party latency/availability risk; `3` Node test scripts fail against current UI (`test_reports_view_fix.js`, `test_farmer_logout_verification.mjs`, `test_step4a_frontend_auth_verification.mjs`); `26` scripts hardcode `C:\paddy project`; `expert_evaluation_review.md` remains `0/30 reviewed` |

---

## 12. Recommended Next Steps for Deployment (Do Not Execute Until Approved)

1. **Secure Baseline Backup & Git Hygiene:** Run `pg_dump` / `pg_dumpall` on your target PostgreSQL instance, commit/tag a clean baseline (after auditing `.gitignore` so secrets, logs, backups, and large binaries are excluded), and push to a private remote repository.
2. **Fix Frontend Build & API Configuration (`frotend/`):** Migrate the 8 vanilla `/src/*.js` scripts into ES module imports (or Vite entrypoints) so `npm run build` bundles everything cleanly into `dist/assets/` without `/src/` leaks, and unify all API URL lookups behind `import.meta.env.VITE_API_BASE_URL` (plus decide whether to vendor Leaflet/Chart.js/html2pdf locally).
3. **Complete Backend Packaging & Config Fixes (`backend/`):** Add `chromadb`, `sentence-transformers`, `pypdf`, `python-docx`, and `httpx` with pinned versions to `backend/requirements.txt`; fix `MODEL_METADATA_PATH`; reconcile the duplicate `POST /advisory` route in `app/main.py` / `routes.py` / `advisory_router.py`; and prepare a clean production `.env` (`ENVIRONMENT=production`, `DEBUG=False`, strict `CORS_ORIGINS`, rotated secrets, production Postgres DB, Ollama endpoint).
4. **Confirm Infrastructure Architecture:** Decide single-instance vs multi-worker deployment (if multi-worker/containerized, move `ConversationMemoryService` sessions to Redis/DB, persist `reports_storage/`, `static/visualizations/gradcam/`, and `advisory_interactions.jsonl` on durable volumes/object storage, bundle `all-MiniLM-L6-v2` cache + `tesseract-ocr`, and verify whether managed Postgres permits `CREATEROLE` or needs schema-provisioning adjustment).
5. **Run Full Staging Integration Verification:** With PostgreSQL running, run `alembic upgrade head`, cross-check `backend/reports_storage/` & `static/visualizations/gradcam/` against DB rows before any pruning, execute all DB/API/ML/CDP tests against staging, and request explicit approval before deleting redundant backups or duplicate checkpoints (`xgboost_v2.json`, `.bak` backups, unused `frotend/src/assets/images/`).
