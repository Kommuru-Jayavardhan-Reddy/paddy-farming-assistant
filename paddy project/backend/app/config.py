"""
Paddy Farming Assistant - Backend Configuration
Centralizes application settings, CORS, hardware device configuration,
upload limits, storage/asset paths, and production startup validation.
"""

import os
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import parse_qs, unquote, urlsplit
from dotenv import load_dotenv

from app.exceptions import SecurityConfigurationError

logger = logging.getLogger(__name__)

# Base Directory Resolution
BACKEND_DIR = Path(__file__).resolve().parent.parent
BASE_PROJECT_DIR = BACKEND_DIR.parent

# Load local .env if present in backend directory (existing process env vars take precedence)
ENV_FILE = BACKEND_DIR / ".env"
if ENV_FILE.exists():
    load_dotenv(dotenv_path=ENV_FILE)
else:
    load_dotenv()


def _resolve_path(env_var_name: str, default_path: Path) -> Path:
    """
    Resolves relative or absolute path from environment variable,
    falling back to standard project structure default.
    """
    configured_val = os.getenv(env_var_name)
    if not configured_val or not configured_val.strip():
        return default_path

    path = Path(configured_val.strip())
    if not path.is_absolute():
        path = (BACKEND_DIR / path).resolve()
    return path


def _parse_bool(env_var_name: str, default: bool) -> bool:
    raw = os.getenv(env_var_name)
    if raw is None:
        return default
    return raw.strip().lower() in ("true", "1", "yes", "on")


def _parse_cors_origins(raw: str, strip_null: bool = False) -> List[str]:
    """
    Parses comma-separated CORS origins, removing whitespace,
    trailing slashes, and duplicate entries while preserving order.
    """
    origins: List[str] = []
    seen = set()
    for item in raw.split(","):
        cleaned = item.strip().rstrip("/")
        if not cleaned:
            continue
        if strip_null and cleaned.lower() == "null":
            continue
        if cleaned not in seen:
            seen.add(cleaned)
            origins.append(cleaned)
    return origins


# Configure Matplotlib cache directory without mutating filesystem on import unless opted in
TMP_MPL_DIR: Path = _resolve_path("TMP_MPL_DIR", BACKEND_DIR / "tmp_mpl")
if "MPLCONFIGDIR" not in os.environ:
    os.environ["MPLCONFIGDIR"] = str(TMP_MPL_DIR)

# Application Information
PROJECT_NAME: str = os.getenv("PROJECT_NAME", "Paddy Farming Assistant API")
API_VERSION: str = os.getenv("API_VERSION", "v1")
PROJECT_VERSION: str = os.getenv("PROJECT_VERSION", "1.0.0")
MODEL_VERSION: str = os.getenv("MODEL_VERSION", "phaseC_best")
MULTIMODAL_MODEL_VERSION: str = os.getenv("MULTIMODAL_MODEL_VERSION", "step7L_controlled_best")
ENVIRONMENT: str = os.getenv("ENVIRONMENT", "development").strip().lower()
DEBUG: bool = _parse_bool("DEBUG", True)

# Server & Worker Configuration
HOST: str = os.getenv("HOST", "127.0.0.1")
PORT: int = int(os.getenv("PORT", "8000"))
WORKERS: int = int(os.getenv("WORKERS", "1"))
ALLOW_MULTI_WORKER: bool = _parse_bool("ALLOW_MULTI_WORKER", False)
CREATE_DIRS_ON_IMPORT: bool = _parse_bool("CREATE_DIRS_ON_IMPORT", False)

# CORS Configuration
DEFAULT_DEV_CORS_ORIGINS = (
    "http://localhost:5173,http://127.0.0.1:5173,"
    "http://localhost:3000,http://127.0.0.1:3000,"
    "http://localhost:4173,http://127.0.0.1:4173"
)
RAW_CORS_ORIGINS: str = os.getenv("CORS_ORIGINS", DEFAULT_DEV_CORS_ORIGINS)
CORS_ORIGINS: List[str] = _parse_cors_origins(RAW_CORS_ORIGINS, strip_null=(ENVIRONMENT == "production"))
# Security constraint: Do not enable credentials if wildcard origin is configured
CORS_ALLOW_CREDENTIALS: bool = "*" not in CORS_ORIGINS and len(CORS_ORIGINS) > 0

# File Upload Constraints
MAX_UPLOAD_SIZE_MB: int = int(os.getenv("MAX_UPLOAD_SIZE_MB", "10"))
MAX_UPLOAD_SIZE_BYTES: int = MAX_UPLOAD_SIZE_MB * 1024 * 1024
ALLOWED_IMAGE_EXTENSIONS: List[str] = [".jpg", ".jpeg", ".png", ".webp"]

# Hardware & Inference Configuration
DEVICE: str = os.getenv("DEVICE", "cpu").strip().lower()

# Model Artifact Locations (Preserving existing checkpoints in AI_model)
EFFICIENTNET_CHECKPOINT_PATH: Path = _resolve_path(
    "EFFICIENTNET_CHECKPOINT_PATH",
    BASE_PROJECT_DIR / "AI_model" / "step_1_to_4" / "models" / "dl" / "efficientnet_b4_phaseC_best.pth",
)

MODEL_METADATA_PATH: Path = _resolve_path(
    "MODEL_METADATA_PATH",
    BASE_PROJECT_DIR / "AI_model" / "step_1_to_4" / "photoes_graphs_csv_files" / "STEP_4A_EfficientNet_B4_metadata.json",
)

MULTIMODAL_CHECKPOINT_PATH: Path = _resolve_path(
    "MULTIMODAL_CHECKPOINT_PATH",
    BASE_PROJECT_DIR / "AI_model" / "step_5_to_10" / "Step 7" / "models_7" / "Step7L_Temporal_CrossAttention_m_1" / "step7L_controlled_best.pth",
)

# Optional trusted SHA-256 digests supplied via environment (never generated/guessed automatically)
EFFICIENTNET_CHECKPOINT_SHA256: Optional[str] = (os.getenv("EFFICIENTNET_CHECKPOINT_SHA256") or "").strip().lower() or None
MULTIMODAL_CHECKPOINT_SHA256: Optional[str] = (os.getenv("MULTIMODAL_CHECKPOINT_SHA256") or "").strip().lower() or None

# Satellite Data & Field Mapping Artifacts (Step 5 - 10)
SATELLITE_SEQUENCES_PATH: Path = _resolve_path(
    "SATELLITE_SEQUENCES_PATH",
    BASE_PROJECT_DIR / "AI_model" / "step_5_to_10" / "Step 5" / "models_5" / "bilstm_sequences.npy",
)

FIELD_MASTER_MAPPING_PATH: Path = _resolve_path(
    "FIELD_MASTER_MAPPING_PATH",
    BASE_PROJECT_DIR / "AI_model" / "step_5_to_10" / "Step 7" / "step7_verified_field_embedding_mapping.csv",
)

FIELD_LOCATIONS_PATH: Path = _resolve_path(
    "FIELD_LOCATIONS_PATH",
    BASE_PROJECT_DIR / "AI_model" / "step_5_to_10" / "Step 5" / "text_and_csv_files_5" / "field_locations.csv",
)

MULTIMODAL_DATASET_MAPPING_PATH: Path = _resolve_path(
    "MULTIMODAL_DATASET_MAPPING_PATH",
    BASE_PROJECT_DIR / "AI_model" / "step_5_to_10" / "Step 7" / "text_and_csv_files_7" / "step7I_final_11class_multimodal_dataset.csv",
)

FIELD_EMBEDDINGS_PATH: Path = _resolve_path(
    "FIELD_EMBEDDINGS_PATH",
    BASE_PROJECT_DIR / "AI_model" / "step_5_to_10" / "Step 6" / "models_6" / "step6F_final_satellite_embeddings.npy",
)

PAIRED_SATELLITE_EMBEDDINGS_PATH: Path = _resolve_path(
    "PAIRED_SATELLITE_EMBEDDINGS_PATH",
    BASE_PROJECT_DIR / "AI_model" / "step_5_to_10" / "Step 7" / "models_7" / "step7E_paired_satellite_embeddings_640x256.npy",
)

SENTINEL2_TIMESERIES_CSV_PATH: Path = _resolve_path(
    "SENTINEL2_TIMESERIES_CSV_PATH",
    BASE_PROJECT_DIR / "AI_model" / "step_5_to_10" / "Step 5" / "code_5" / "sentinel2_timeseries.csv",
)

# Satellite Data Specifications (Step 5 & 6)
SATELLITE_TIMESTEPS: int = 10
SATELLITE_FEATURES: List[str] = ["NDVI", "NDRE", "GNDVI"]
NUM_SATELLITE_FEATURES: int = len(SATELLITE_FEATURES)
TOTAL_SATELLITE_FIELDS: int = 58

# EfficientNet-B4 Preprocessing Specifications (from Step 2B & Step 4A)
IMAGE_SIZE: int = 224
IMAGENET_MEAN: List[float] = [0.485, 0.456, 0.406]
IMAGENET_STD: List[float] = [0.229, 0.224, 0.225]

# Verified 13 Disease Classes (from STEP_4A metadata)
DISEASE_CLASSES: List[str] = [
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
NUM_CLASSES: int = len(DISEASE_CLASSES)

# Multimodal Cross-Attention Model Specifications (Step 7L & Step 9)
MULTIMODAL_IMAGE_SIZE: int = 380
MULTIMODAL_CLASSES: List[str] = [
    "bacterial_leaf_blight",
    "bacterial_leaf_streak",
    "bacterial_panicle_blight",
    "blast",
    "brown_spot",
    "dead_heart",
    "downy_mildew",
    "hispa",
    "leaf_scald",
    "sheath_blight",
    "tungro",
]
NUM_MULTIMODAL_CLASSES: int = len(MULTIMODAL_CLASSES)

# Visualization, Report & Knowledge Base Storage Paths (Env-Configurable)
STATIC_DIR: Path = _resolve_path("STATIC_DIR", BACKEND_DIR / "static")
GRADCAM_OUTPUT_DIR: Path = _resolve_path("GRADCAM_OUTPUT_DIR", STATIC_DIR / "visualizations" / "gradcam")
GRADCAM_TARGET_LAYER: str = "features.8"

SHAP_BACKGROUND_PATH: Path = _resolve_path(
    "SHAP_BACKGROUND_PATH",
    BASE_PROJECT_DIR / "AI_model" / "step_5_to_10" / "Step 10" / "models_10" / "shap_satellite_background.npy",
)
SHAP_BACKGROUND_INDICES_PATH: Path = _resolve_path(
    "SHAP_BACKGROUND_INDICES_PATH",
    BASE_PROJECT_DIR / "AI_model" / "step_5_to_10" / "Step 10" / "models_10" / "shap_background_indices.npy",
)
SHAP_OUTPUT_DIR: Path = _resolve_path("SHAP_OUTPUT_DIR", STATIC_DIR / "visualizations" / "shap")
SHAP_NSAMPLES: int = int(os.getenv("SHAP_NSAMPLES", "100"))

REPORTS_STORAGE_DIR: Path = _resolve_path("REPORTS_STORAGE_DIR", BACKEND_DIR / "reports_storage")

CHROMA_DIR: Path = _resolve_path("CHROMA_DIR", BASE_PROJECT_DIR / "advisory" / "chroma_store")
AGRICULTURAL_SOURCES_DIR: Path = _resolve_path(
    "AGRICULTURAL_SOURCES_DIR",
    BASE_PROJECT_DIR / "AI_model" / "Agricultural_Sources",
)

# OCR & Offline Embedding Settings
TESSERACT_CMD: Optional[str] = (os.getenv("TESSERACT_CMD") or "").strip() or None
HF_HUB_OFFLINE: str = os.getenv("HF_HUB_OFFLINE", "1").strip()
TRANSFORMERS_OFFLINE: str = os.getenv("TRANSFORMERS_OFFLINE", "1").strip()
EMBEDDING_MODEL_NAME_OR_PATH: str = (
    os.getenv("EMBEDDING_MODEL_PATH", "").strip()
    or os.getenv("EMBEDDING_MODEL_NAME", "all-MiniLM-L6-v2").strip()
)

# Weather Service Configuration (Step 11E - Open-Meteo)
WEATHER_PROVIDER: str = os.getenv("WEATHER_PROVIDER", "Open-Meteo")
WEATHER_API_BASE_URL: str = os.getenv("WEATHER_API_BASE_URL", "https://api.open-meteo.com/v1/forecast")
WEATHER_REQUEST_TIMEOUT_SECONDS: float = float(os.getenv("WEATHER_REQUEST_TIMEOUT_SECONDS", "10.0"))
WEATHER_SERVICE_ENABLED: bool = _parse_bool("WEATHER_SERVICE_ENABLED", True)
WEATHER_DEFAULT_TIMEZONE: str = os.getenv("WEATHER_DEFAULT_TIMEZONE", "Asia/Kolkata")

def _normalize_postgres_ssl(raw_ssl: Optional[str]) -> Optional[str]:
    """
    Normalizes PostgreSQL SSL mode values for asyncpg (None when disabled/unset).
    Supports standard libpq modes and boolean toggles ('true'/'false').
    """
    if raw_ssl is None:
        return None
    cleaned = raw_ssl.strip().lower()
    if not cleaned or cleaned in ("false", "0", "no", "off", "disable"):
        return None
    if cleaned in ("true", "1", "yes", "on", "require"):
        return "require"
    if cleaned in ("allow", "prefer", "verify-ca", "verify-full"):
        return cleaned
    raise ValueError(
        f"Unsupported POSTGRES_SSL value '{raw_ssl}'. "
        "Use one of: disable, allow, prefer, require, verify-ca, verify-full."
    )


def _parse_database_url(raw_url: str) -> Dict[str, Any]:
    """
    Extracts PostgreSQL connection fields and optional SSL mode from DATABASE_URL
    (such as Neon or Supabase connection strings) without leaking credentials.
    """
    parsed = urlsplit(raw_url.strip())
    scheme = parsed.scheme.lower()
    if scheme not in ("postgresql", "postgres", "postgresql+asyncpg"):
        raise ValueError(
            f"Unsupported DATABASE_URL scheme '{parsed.scheme}'. Expected postgresql:// or postgres://."
        )

    query = parse_qs(parsed.query)
    ssl_values = query.get("sslmode") or query.get("ssl") or []
    db_name = parsed.path.lstrip("/")
    return {
        "host": unquote(parsed.hostname) if parsed.hostname else None,
        "port": str(parsed.port) if parsed.port else None,
        "database": unquote(db_name) if db_name else None,
        "user": unquote(parsed.username) if parsed.username else None,
        "password": unquote(parsed.password) if parsed.password else None,
        "ssl": ssl_values[0] if ssl_values else None,
    }


# Database Configuration (STEP 11F - PostgreSQL & SQLAlchemy)
DATABASE_URL: str = (os.getenv("DATABASE_URL") or "").strip()
_PARSED_DATABASE_URL: Dict[str, Any] = _parse_database_url(DATABASE_URL) if DATABASE_URL else {}

POSTGRES_HOST: str = _PARSED_DATABASE_URL.get("host") or (os.getenv("POSTGRES_HOST") or "").strip() or "127.0.0.1"
POSTGRES_PORT: int = int(_PARSED_DATABASE_URL.get("port") or (os.getenv("POSTGRES_PORT") or "").strip() or "5432")
POSTGRES_DB: str = _PARSED_DATABASE_URL.get("database") or (os.getenv("POSTGRES_DB") or "").strip() or "paddy_farming_db"
POSTGRES_USER: str = _PARSED_DATABASE_URL.get("user") or (os.getenv("POSTGRES_USER") or "").strip() or "paddy_app"
POSTGRES_PASSWORD: str = _PARSED_DATABASE_URL.get("password") or os.getenv("POSTGRES_PASSWORD") or ""
POSTGRES_SSL: Optional[str] = _normalize_postgres_ssl(
    (os.getenv("POSTGRES_SSL") or "").strip() or _PARSED_DATABASE_URL.get("ssl")
)

DB_POOL_SIZE: int = int(os.getenv("DB_POOL_SIZE", "5"))
DB_MAX_OVERFLOW: int = int(os.getenv("DB_MAX_OVERFLOW", "10"))
DB_POOL_TIMEOUT: int = int(os.getenv("DB_POOL_TIMEOUT", "30"))
DB_POOL_PRE_PING: bool = _parse_bool("DB_POOL_PRE_PING", True)
DB_ECHO: bool = _parse_bool("DB_ECHO", False)

# Market Price Service Configuration (Step 11G - Data.gov.in / Agmarknet)
MARKET_SERVICE_ENABLED: bool = _parse_bool("MARKET_SERVICE_ENABLED", True)
MARKET_PROVIDER: str = os.getenv("MARKET_PROVIDER", "Data.gov.in")
DATAGOVIN_API_KEY: Optional[str] = os.getenv("DATAGOVIN_API_KEY", None)
DATAGOVIN_RESOURCE_ID: str = os.getenv("DATAGOVIN_RESOURCE_ID", "9ef84268-d588-465a-a308-a864a43d0070")
DATAGOVIN_BASE_URL: str = os.getenv(
    "DATAGOVIN_BASE_URL",
    f"https://api.data.gov.in/resource/{DATAGOVIN_RESOURCE_ID}",
)
MARKET_REQUEST_TIMEOUT_SECONDS: float = float(os.getenv("MARKET_REQUEST_TIMEOUT_SECONDS", "15.0"))
MARKET_CACHE_TTL_MINUTES: int = int(os.getenv("MARKET_CACHE_TTL_MINUTES", "720"))
MARKET_STALENESS_DAYS: int = int(os.getenv("MARKET_STALENESS_DAYS", "3"))
MARKET_SYNC_COOLDOWN_MINUTES: int = int(os.getenv("MARKET_SYNC_COOLDOWN_MINUTES", "15"))

# Security & JWT Authentication Configuration (Step 1 & 1A - Argon2id & PyJWT)
ALLOWED_JWT_ALGORITHMS: List[str] = ["HS256"]
_configured_jwt_alg: str = os.getenv("JWT_ALGORITHM", "HS256").strip().upper()
if _configured_jwt_alg not in ALLOWED_JWT_ALGORITHMS:
    raise ValueError(
        f"Unsupported or unapproved JWT algorithm '{_configured_jwt_alg}'. "
        f"Strictly allowed algorithms: {ALLOWED_JWT_ALGORITHMS}"
    )
JWT_ALGORITHM: str = _configured_jwt_alg
JWT_SECRET_KEY: str = os.getenv("JWT_SECRET_KEY", "")
JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "1440"))

# TextBee SMS Gateway Configuration
TEXTBEE_API_KEY: Optional[str] = os.getenv("TEXTBEE_API_KEY", None)
TEXTBEE_DEVICE_ID: Optional[str] = os.getenv("TEXTBEE_DEVICE_ID", None)
TEXTBEE_BASE_URL: str = os.getenv("TEXTBEE_BASE_URL", "https://api.textbee.dev/api/v1")
TEXTBEE_TIMEOUT_SECONDS: float = float(os.getenv("TEXTBEE_TIMEOUT_SECONDS", "5.0"))

# Local LLM Runtime Configuration (Step 9 - Ollama Qwen2.5 3B)
LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", "ollama").lower()
OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
OLLAMA_MODEL: str = os.getenv("OLLAMA_MODEL", "qwen2.5:3b")
LLM_REQUEST_TIMEOUT_SECONDS: float = float(os.getenv("LLM_REQUEST_TIMEOUT_SECONDS", "25.0"))
LLM_CONNECT_TIMEOUT_SECONDS: float = float(os.getenv("LLM_CONNECT_TIMEOUT_SECONDS", "2.0"))
LLM_TEMPERATURE: float = float(os.getenv("LLM_TEMPERATURE", "0.2"))
LLM_MAX_TOKENS: int = int(os.getenv("LLM_MAX_TOKENS", "160"))
LLM_NUM_CTX: int = int(os.getenv("LLM_NUM_CTX", "1536"))
_raw_llm_threads: int = int(os.getenv("LLM_NUM_THREAD", "0"))
LLM_NUM_THREAD: int = (
    _raw_llm_threads
    if _raw_llm_threads > 0
    else min(8, max(2, (os.cpu_count() or 4) // 2))
)
OLLAMA_KEEP_ALIVE: str = os.getenv("OLLAMA_KEEP_ALIVE", "15m").strip() or "15m"
OLLAMA_WARMUP_ON_STARTUP: bool = _parse_bool("OLLAMA_WARMUP_ON_STARTUP", True)
LLM_FALLBACK_TO_DETERMINISTIC: bool = _parse_bool("LLM_FALLBACK_TO_DETERMINISTIC", True)

# Step 10 - Guardrails, Retrieval Threshold & Conversation Memory
RAG_SIMILARITY_THRESHOLD: float = float(os.getenv("RAG_SIMILARITY_THRESHOLD", "0.35"))
RAG_TOP_K: int = int(os.getenv("RAG_TOP_K", "2"))
RAG_MAX_CONTEXT_CHARS: int = int(os.getenv("RAG_MAX_CONTEXT_CHARS", "1500"))
CONVERSATION_HISTORY_LIMIT: int = int(os.getenv("CONVERSATION_HISTORY_LIMIT", "5"))
ADVISORY_LOG_DIR: Path = _resolve_path("ADVISORY_LOG_DIR", BACKEND_DIR / "advisory" / "logs")
ADVISORY_MIRROR_ROOT_LOGS: bool = _parse_bool("ADVISORY_MIRROR_ROOT_LOGS", False)

EXPERT_ADVICE_DISCLAIMER: str = "This is guidance, not a substitute for expert advice."
SAFE_FALLBACK_ANSWER: str = (
    "I don't have verified information on this, please consult your local agriculture officer.\n\n"
    + EXPERT_ADVICE_DISCLAIMER
)

# Multilingual Advisory Translation Configuration (Backend-only provider settings)
TRANSLATION_ENABLED: bool = _parse_bool("TRANSLATION_ENABLED", True)
TRANSLATION_PROVIDER: str = os.getenv("TRANSLATION_PROVIDER", "auto").strip().lower()
TRANSLATION_API_URL: str = os.getenv(
    "TRANSLATION_API_URL",
    "https://translate.googleapis.com/translate_a/single",
).strip()
TRANSLATION_FAST_API_URL: str = os.getenv(
    "TRANSLATION_FAST_API_URL",
    "https://clients5.google.com/translate_a/t",
).strip()
TRANSLATION_MYMEMORY_API_URL: str = os.getenv(
    "TRANSLATION_MYMEMORY_API_URL",
    "https://api.mymemory.translated.net/get",
).strip()
TRANSLATION_API_KEY: Optional[str] = (os.getenv("TRANSLATION_API_KEY") or "").strip() or None
TRANSLATION_TIMEOUT_SECONDS: float = float(os.getenv("TRANSLATION_TIMEOUT_SECONDS", "18.0"))
TRANSLATION_CACHE_MAX_SIZE: int = int(os.getenv("TRANSLATION_CACHE_MAX_SIZE", "512"))
SUPPORTED_TRANSLATION_LANGUAGES: Dict[str, str] = {
    "en": "English",
    "te": "తెలుగు",
    "ta": "தமிழ்",
    "hi": "हिन्दी",
}


def ensure_runtime_directories() -> None:
    """Creates writable runtime storage directories explicitly when the app boots."""
    for directory in (
        TMP_MPL_DIR,
        GRADCAM_OUTPUT_DIR,
        SHAP_OUTPUT_DIR,
        REPORTS_STORAGE_DIR,
        ADVISORY_LOG_DIR,
    ):
        directory.mkdir(parents=True, exist_ok=True)


if CREATE_DIRS_ON_IMPORT:
    ensure_runtime_directories()


def validate_required_asset_paths() -> List[str]:
    """Returns error descriptions for missing required ML/satellite artifact files."""
    required = {
        "EFFICIENTNET_CHECKPOINT_PATH": EFFICIENTNET_CHECKPOINT_PATH,
        "MODEL_METADATA_PATH": MODEL_METADATA_PATH,
        "MULTIMODAL_CHECKPOINT_PATH": MULTIMODAL_CHECKPOINT_PATH,
        "SATELLITE_SEQUENCES_PATH": SATELLITE_SEQUENCES_PATH,
        "FIELD_MASTER_MAPPING_PATH": FIELD_MASTER_MAPPING_PATH,
        "SHAP_BACKGROUND_PATH": SHAP_BACKGROUND_PATH,
    }
    errors: List[str] = []
    for name, artifact_path in required.items():
        if not artifact_path.exists():
            errors.append(f"Missing required artifact {name}: {artifact_path}")
    return errors


def validate_configuration(
    *,
    environment: Optional[str] = None,
    debug: Optional[bool] = None,
    raw_cors_origins: Optional[str] = None,
    jwt_secret_key: Optional[str] = None,
    postgres_user: Optional[str] = None,
    postgres_password: Optional[str] = None,
    postgres_db: Optional[str] = None,
    workers: Optional[int] = None,
    allow_multi_worker: Optional[bool] = None,
    strict_paths: bool = True,
    raise_on_error: bool = False,
) -> List[str]:
    """
    Validates configuration safety without exposing secret values.
    In production mode, enforces strict checks on DEBUG, CORS, secret strength,
    database target/role, single-worker constraint, and required ML assets.
    """
    eff_env = (ENVIRONMENT if environment is None else environment).strip().lower()
    eff_debug = DEBUG if debug is None else debug
    eff_cors_raw = RAW_CORS_ORIGINS if raw_cors_origins is None else raw_cors_origins
    eff_cors = _parse_cors_origins(eff_cors_raw, strip_null=False)
    eff_jwt = JWT_SECRET_KEY if jwt_secret_key is None else jwt_secret_key
    eff_pg_user = POSTGRES_USER if postgres_user is None else postgres_user
    eff_pg_pass = POSTGRES_PASSWORD if postgres_password is None else postgres_password
    eff_pg_db = POSTGRES_DB if postgres_db is None else postgres_db
    eff_workers = WORKERS if workers is None else workers
    eff_multi_worker = ALLOW_MULTI_WORKER if allow_multi_worker is None else allow_multi_worker

    errors: List[str] = []
    is_prod = eff_env == "production"

    if strict_paths:
        errors.extend(validate_required_asset_paths())

    if eff_workers < 1:
        errors.append("WORKERS must be at least 1.")
    elif eff_workers > 1 and not eff_multi_worker:
        errors.append(
            f"WORKERS={eff_workers} is unsupported with in-memory session/field state unless ALLOW_MULTI_WORKER=True."
        )

    if any(origin.lower() == "null" for origin in eff_cors):
        msg = "CORS_ORIGINS contains unsafe 'null' origin."
        if is_prod:
            errors.append(msg)
        else:
            logger.warning(msg)

    if is_prod:
        if eff_debug:
            errors.append("DEBUG must be False when ENVIRONMENT=production.")
        if not eff_cors:
            errors.append("CORS_ORIGINS must specify at least one explicit origin in production.")
        if "*" in eff_cors:
            errors.append("CORS_ORIGINS wildcard '*' is not allowed in production.")
        if not eff_jwt or len(eff_jwt) < 32 or "CHANGE_ME" in eff_jwt:
            errors.append("JWT_SECRET_KEY is missing, placeholder, or shorter than 32 characters in production.")
        if not eff_pg_pass or len(eff_pg_pass) < 12 or "CHANGE_ME" in eff_pg_pass:
            errors.append("POSTGRES_PASSWORD is missing, placeholder, or too short (<12 chars) in production.")
        if eff_pg_user.strip().lower() == "postgres":
            errors.append("POSTGRES_USER must be a least-privilege application role, not 'postgres', in production.")
        lower_db = eff_pg_db.strip().lower()
        if "staging" in lower_db or "test" in lower_db:
            errors.append(f"POSTGRES_DB='{eff_pg_db}' appears to target a staging/test database while ENVIRONMENT=production.")

    if errors and raise_on_error:
        raise SecurityConfigurationError("Invalid backend configuration: " + "; ".join(errors))

    return errors
