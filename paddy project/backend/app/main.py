"""
Paddy Farming Assistant - FastAPI Main Application Entrypoint
Initializes the FastAPI application, mounts CORS middleware, and registers routes.
"""

import asyncio
import logging
import os
import sys
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from starlette.exceptions import HTTPException as StarletteHTTPException

from app import config
from app.exceptions import AppBaseException
from app.api.routes import router as api_router
from app.models.model_loader import ModelLoader

from app.models.multimodal_model import MultimodalModelLoader
from app.services.field_mapping import FieldMappingService

# Configure logging
logging.basicConfig(
    level=logging.DEBUG if config.DEBUG else logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("paddy_backend")
logging.getLogger("urllib3").setLevel(logging.WARNING)
logging.getLogger("requests").setLevel(logging.WARNING)


def _is_test_process() -> bool:
    """Detect test runners without misclassifying libraries like PyTorch that import unittest."""
    entry = os.path.basename(sys.argv[0]).lower() if sys.argv else ""
    return (
        "pytest" in sys.modules
        or "unittest.__main__" in sys.modules
        or bool(os.getenv("PYTEST_CURRENT_TEST"))
        or entry.startswith("test_")
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Runs once when the server starts: validates production configuration,
    creates runtime storage directories, and loads the AI models/mappings into memory.
    """
    config.ensure_runtime_directories()
    config_errors = config.validate_configuration(
        strict_paths=(config.ENVIRONMENT == "production"),
        raise_on_error=(config.ENVIRONMENT == "production"),
    )
    for cfg_err in config_errors:
        logger.warning("Configuration check warning: %s", cfg_err)

    logger.info(
        "Server runtime mode: environment=%s, debug=%s, workers=%d",
        config.ENVIRONMENT,
        config.DEBUG,
        config.WORKERS,
    )

    try:
        ModelLoader.get_model()
        logger.info("EfficientNet-B4 model warm-up complete.")
    except Exception as e:
        logger.error("EfficientNet-B4 model warm-up error: %s", e)

    try:
        MultimodalModelLoader.get_model()
        logger.info("Multimodal Cross-Attention model warm-up complete.")
    except Exception as e:
        logger.error("Multimodal model warm-up error: %s", e)

    try:
        FieldMappingService.get_instance().load()
        logger.info("FieldMappingService warm-up complete.")
    except Exception as e:
        logger.error("FieldMappingService warm-up error: %s", e)

    try:
        from app.services.shap_service import SHAPService
        SHAPService.get_instance()
        logger.info("SHAPService warm-up complete.")
    except Exception as e:
        logger.error("SHAPService warm-up error: %s", e)

    is_test_runner = _is_test_process()

    if (
        config.OLLAMA_WARMUP_ON_STARTUP
        and config.LLM_PROVIDER == "ollama"
        and not is_test_runner
    ):
        def _bg_ollama_warmup():
            try:
                from app.services.llm_service import OllamaLLMService
                ok = OllamaLLMService.get_instance().warm_up(timeout=60.0)
                logger.info("Ollama model warm-up finished (loaded=%s).", ok)
            except Exception as w_exc:
                logger.info("Ollama background warm-up skipped: %s", w_exc)

        threading.Thread(target=_bg_ollama_warmup, name="ollama-warmup", daemon=True).start()

    if config.TRANSLATION_ENABLED and not is_test_runner:
        try:
            from app.services.translation_service import AdvisoryTranslationService
            app.state.translation_warmup_task = asyncio.create_task(
                AdvisoryTranslationService.get_instance().warmup()
            )
        except Exception as w_exc:
            logger.debug("Translation background warm-up skipped: %s", w_exc)

    try:
        from app.db.session import init_db_engine, check_db_connectivity
        init_db_engine()
        db_check = await check_db_connectivity()
        if db_check.get("connected"):
            logger.info("Database connectivity check succeeded: db='%s', user='%s'.", db_check.get("database"), db_check.get("user"))
        else:
            logger.warning("Database connectivity check failed on startup [%s]: %s (Application will continue running)", db_check.get("error_type"), db_check.get("detail"))
    except Exception as e:
        logger.warning("Database engine initialization error on startup: %s (Application will continue running)", e)

    yield

    try:
        from app.services.translation_service import AdvisoryTranslationService
        await AdvisoryTranslationService.get_instance().aclose()
    except Exception:
        pass

    try:
        from app.db.session import close_db_engine
        await close_db_engine()
        logger.info("Database engine shutdown complete.")
    except Exception as e:
        logger.error("Error shutting down database engine: %s", e)


# Initialize FastAPI App
app = FastAPI(
    title=config.PROJECT_NAME,
    version=config.PROJECT_VERSION,
    description="Multimodal Paddy Disease Detection and Advisory Backend",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# Configure CORS Middleware (React + Vite frontend)
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_credentials=config.CORS_ALLOW_CREDENTIALS,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Global Exception Handlers
@app.exception_handler(AppBaseException)
async def app_base_exception_handler(request: Request, exc: AppBaseException):
    logger.warning("Application error [%s] on %s: %s", exc.status_code, request.url.path, exc.message)
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": exc.__class__.__name__, "detail": exc.message},
    )


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    logger.warning("HTTP error [%s] on %s: %s", exc.status_code, request.url.path, exc.detail)
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail},
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    logger.warning("Request validation error on %s: %s", request.url.path, exc.errors())
    return JSONResponse(
        status_code=422,
        content={"error": "ValidationError", "detail": "Invalid request parameters."},
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    logger.error("Unhandled server exception on %s: %s", request.url.path, exc, exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "error": "InternalServerError",
            "detail": "An internal server error occurred. Please contact the administrator.",
        },
    )


from fastapi.staticfiles import StaticFiles
from fastapi import APIRouter
from app.api.auth import router as auth_router
from app.api.admin import router as admin_router
from advisory.routers.advisory_router import router as advisory_router

# Register API Routers
app.include_router(advisory_router)
app.include_router(api_router)
app.include_router(auth_router)
app.include_router(admin_router, prefix="/api/admin")
app.include_router(admin_router, prefix="/api/v1/admin")

# Also mount un-prefixed /auth routes for direct access (e.g. POST /auth/forgot-password, /auth/verify-otp)
auth_direct_router = APIRouter(tags=["Authentication Direct Routes"])
for route in auth_router.routes:
    if hasattr(route, "path") and route.path.startswith("/api/v1/auth"):
        clean_path = route.path.replace("/api/v1/auth", "/auth")
        auth_direct_router.add_api_route(
            clean_path,
            route.endpoint,
            methods=route.methods,
            response_model=getattr(route, "response_model", None),
            status_code=getattr(route, "status_code", 200),
            summary=getattr(route, "summary", None),
            description=getattr(route, "description", None),
            include_in_schema=False,
        )
app.include_router(auth_direct_router)

# Mount Static Files (check_dir=False avoids import-time directory requirement; lifespan creates dir)
app.mount("/static", StaticFiles(directory=str(config.STATIC_DIR), check_dir=False), name="static")


@app.get("/", summary="Root Index", tags=["System"])
async def root():
    return {
        "project": config.PROJECT_NAME,
        "version": config.PROJECT_VERSION,
        "api_version": config.API_VERSION,
        "status": "ready",
        "docs": "/docs",
        "health": "/health",
        "health_model": "/health/model",
        "health_database": "/health/database",
        "classes": "/classes",
    }


@app.get("/favicon.ico", include_in_schema=False)
async def favicon():
    return Response(status_code=204)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host=config.HOST,
        port=config.PORT,
        reload=config.DEBUG and config.ENVIRONMENT != "production",
        workers=1 if config.DEBUG else config.WORKERS,
    )