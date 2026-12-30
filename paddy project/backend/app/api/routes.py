from datetime import datetime, date, timezone
import asyncio
import time
import hashlib
import uuid
import io
import logging
from pathlib import Path
from typing import Optional, List, Dict, Any
from PIL import Image

from fastapi import APIRouter, File, UploadFile, Form, HTTPException, status, Response, Query, Depends, BackgroundTasks, Request
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app import config
from app.exceptions import (
    EmptyFileError,
    FileTooLargeError,
    UnsupportedFormatError,
    CorruptedImageError,
    ModelUnavailableError,
    ModelInferenceError,
    FieldNotFoundError,
    SatelliteDataUnavailableError,
    InvalidCoordinatesError,
    InvalidForecastDaysError,
    WeatherServiceDisabledError,
    WeatherServiceUnavailableError,
    WeatherProviderError,
    WeatherParsingError,
    BuyerNotFoundError,
    MarketServiceDisabledError,
    MarketApiKeyMissingError,
    MarketProviderError,
    MarketServiceUnavailableError,
    MarketParsingError,
)
from app.db.session import get_db
from app.db.repositories.field_repository import FieldRepository
from app.db.repositories.field_health_repository import FieldHealthRepository
from app.db.repositories.satellite_repository import SatelliteRepository
from app.db.repositories.prediction_repository import PredictionRepository
from app.db.repositories.weather_repository import WeatherRepository
from app.db.repositories.other_repositories import MarketPriceRepository, BuyerRepository, ReportRepository
from app.models.model_loader import ModelLoader
from app.models.multimodal_model import MultimodalModelLoader
from app.schemas.field import FieldDetailResponse, FieldCreateRequest, FieldGpsExtractResponse
from app.schemas.prediction import PredictionRecordResponse, PredictionListResponse
from app.schemas.report import ReportResponse, ReportListResponse, ReportGenerateRequest
from app.schemas.market import (
    MarketPriceItem,
    MarketPriceListResponse,
    MarketSyncResponse,
    MarketSummaryResponse,
    MarketTrendsResponse,
    DistrictAnalyticsResponse,
    VarietyAnalyticsResponse,
)
from app.schemas.buyer import (
    BuyerItem,
    BuyerListResponse,
    BuyerNearbyItem,
    BuyerNearbyResponse,
    BuyerSendSMSRequest,
    BuyerSendSMSResponse,
)
from app.schemas.timeseries import SatelliteTimeSeriesResponse
from app.schemas.multimodal import MultimodalPredictionResponse
from app.schemas.field_health import (
    FieldHealthResponse,
    FieldHealthSummaryResponse,
    FieldAnalysisCreateRequest,
    FieldAnalysisRecordResponse,
    FieldAnalysisListResponse,
)
from app.db.models.field_health import FieldHealthAnalysis
from app.schemas.gradcam import GradCAMResponse
from app.schemas.shap import SHAPExplanationResponse
from app.schemas.weather import (
    CurrentWeatherResponse,
    CurrentWeatherObservation,
    WeatherForecastResponse,
    FieldWeatherResponse,
)
from app.services.prediction import PredictionService
from app.services.field_mapping import FieldMappingService
from app.services.multimodal_prediction import MultimodalPredictionService
from app.services.field_health import FieldHealthService
from app.services.gradcam import GradCAMService
from app.services.shap_service import SHAPService
from app.services.weather_service import weather_service
from app.services.market_service import MarketService
from app.services.report_service import ReportService
from app.services.ocr_gps_service import ocr_gps_service
from app.services.sms_service import (
    sms_service,
    is_valid_e164_phone,
    mask_phone_number,
    normalize_sms_language,
    SMS_LANGUAGE_LABELS,
)
from app.core.dependencies import get_current_user, get_optional_user, require_admin
from app.core.uploads import read_and_validate_uploaded_image
from app.db.models.farmer import Farmer


logger = logging.getLogger(__name__)
router = APIRouter()



@router.get("/health", summary="Service Health Check", tags=["System"])
async def health_check(response: Response):
    """
    Returns application operational health status.
    Fast and lightweight; does not perform heavyweight model loading.
    """
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return {
        "status": "healthy",
        "service": config.PROJECT_NAME,
        "version": config.API_VERSION,
    }


@router.get("/health/model", summary="Model In-Memory Status", tags=["System"])
async def model_health_check(response: Response):
    """
    Returns lightweight in-memory loading status of the AI models.
    Does not trigger heavyweight model loading or inference.
    """
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"

    model_status = ModelLoader.get_model_status()
    checkpoint_available = config.EFFICIENTNET_CHECKPOINT_PATH.exists()
    multimodal_status = MultimodalModelLoader.get_status()
    multimodal_checkpoint_available = config.MULTIMODAL_CHECKPOINT_PATH.exists()

    return {
        "status": model_status,
        "model_loaded": ModelLoader.is_model_loaded(),
        "device": config.DEVICE,
        "checkpoint_available": checkpoint_available,
        "multimodal_status": multimodal_status,
        "multimodal_model_loaded": MultimodalModelLoader.is_loaded(),
        "multimodal_checkpoint_available": multimodal_checkpoint_available,
    }


@router.get("/health/database", summary="Database Connectivity Status", tags=["System"])
async def database_health_check(response: Response):
    """
    Checks PostgreSQL connectivity and returns operational status using SQLAlchemy.
    Never exposes credentials, connection strings, or internal stack traces.
    Returns HTTP 200 with status='healthy' if connected, or HTTP 503 with status='unhealthy'.
    """
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"

    from app.db.session import check_db_connectivity
    db_status = await check_db_connectivity()

    if not db_status.get("connected"):
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return db_status


@router.get("/health/ready", summary="Service Readiness Check", tags=["System"])
async def readiness_check(response: Response):
    """
    Production readiness check verifying database connectivity AND required in-memory
    AI models + satellite field mappings. Returns HTTP 200 when ready or HTTP 503 otherwise.
    Separate from lightweight /health liveness probe.
    """
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"

    from app.db.session import check_db_connectivity
    db_status = await check_db_connectivity()
    db_ready = bool(db_status.get("connected"))
    eff_ready = ModelLoader.is_model_loaded()
    mm_ready = MultimodalModelLoader.is_loaded()
    field_map_ready = FieldMappingService.get_instance().is_loaded

    all_ready = db_ready and eff_ready and mm_ready and field_map_ready
    if not all_ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return {
        "status": "ready" if all_ready else "not_ready",
        "database": {"connected": db_ready, "status": db_status.get("status")},
        "models": {
            "efficientnet_b4": ModelLoader.get_model_status(),
            "multimodal_cross_attention": MultimodalModelLoader.get_status(),
            "field_mapping_loaded": field_map_ready,
        },
    }


@router.get("/classes", summary="Get Supported Paddy Disease Classes", tags=["Metadata"])
async def get_disease_classes():
    """
    Returns the list of supported 13 paddy disease classes.
    Matches frontend getClasses() expectation.
    """
    return {
        "classes": config.DISEASE_CLASSES,
        "total_classes": config.NUM_CLASSES,
    }


@router.get("/fields", summary="List All Catalog Fields", tags=["Fields"])
async def list_catalog_fields(
    skip: int = Query(0, ge=0, description="Number of items to skip"),
    limit: int = Query(100, ge=1, le=500, description="Maximum items to return"),
    user_only: Optional[bool] = Query(None, description="Filter only user-entered fields (True) or all (None)"),
    current_user: Optional[Farmer] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Returns verified agricultural fields with metadata and geographic coordinates.
    When authenticated as a farmer, strictly enforces farmer data isolation:
    only returns fields owned by the authenticated farmer, hiding all legacy, demo,
    and other farmers' records.
    """
    field_repo = FieldRepository(db)
    farmer_id = current_user.id if current_user else None

    if current_user:
        if current_user.role == "admin":
            db_fields, total_count = await field_repo.list_fields(
                skip=skip, limit=limit, active_only=True, user_only=user_only
            )
        else:
            # Strictly isolate to authenticated farmer's fields
            db_fields, total_count = await field_repo.list_fields(
                skip=skip, limit=limit, active_only=True, farmer_id=current_user.id
            )
    elif user_only is True:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required to access farmer-created fields.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    else:
        # Unauthenticated callers may ONLY see non-farmer master catalog benchmark fields
        db_fields, total_count = await field_repo.list_fields(
            skip=skip, limit=limit, active_only=True, public_catalog_only=True
        )

    # Active dataset image pairing lookup
    service = FieldMappingService.get_instance()
    active_fields = set()
    if service.is_loaded:
        active_fields = set(r["nearest_satellite_field"] for r in service._dataset_images.values())

    fields_list = []
    for f in db_fields:
        fid = f.external_field_id
        seq_idx = int(fid.split("_")[1]) - 1 if "_" in fid and fid.split("_")[1].isdigit() else 0
        fields_list.append({
            "field_id": fid,
            "external_field_id": fid,
            "clean_field_id": f.clean_field_id,
            "field_name": f.field_name,
            "latitude": float(f.latitude),
            "longitude": float(f.longitude),
            "area_hectares": float(f.area_hectares) if f.area_hectares is not None else None,
            "crop_variety": f.crop_variety,
            "is_active": f.is_active,
            "is_user_created": bool(f.is_user_created),
            "sentinel2_image_count": 10,
            "embedding_index": seq_idx,
            "sequence_index": seq_idx,
            "has_images": fid in active_fields,
        })

    return {
        "fields": fields_list,
        "total_fields": total_count,
    }


@router.post(
    "/fields",
    response_model=FieldDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create and Store New User Field in Database",
    tags=["Fields"],
)
async def create_user_field(
    payload: FieldCreateRequest,
    current_user: Farmer = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Creates a new agricultural field entered by the authenticated user and persists it in PostgreSQL.
    Associates the field strictly with current_user.id for multi-tenant isolation.
    Guarantees unique external_field_id using collision-safe UUID identifiers when omitted.
    """
    field_repo = FieldRepository(db)
    service = FieldMappingService.get_instance()

    # Generate or normalize external_field_id
    if payload.external_field_id and payload.external_field_id.strip():
        ext_id = payload.external_field_id.strip()
        existing = await field_repo.get_by_external_id(ext_id)
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Field with ID '{ext_id}' already exists in database.",
            )
    else:
        # Collision-safe UUID-based external identifier (prevents race conditions under concurrency)
        ext_id = f"FIELD_USER_{uuid.uuid4().hex[:8].upper()}"
        while await field_repo.get_by_external_id(ext_id):
            ext_id = f"FIELD_USER_{uuid.uuid4().hex[:8].upper()}"

    farmer_id = current_user.id

    field = await field_repo.create_field(
        external_field_id=ext_id,
        latitude=payload.latitude,
        longitude=payload.longitude,
        field_name=payload.field_name.strip(),
        area_hectares=payload.area_hectares,
        crop_variety=payload.crop_variety.strip() if payload.crop_variety else None,
        is_active=True,
        is_user_created=True,
        farmer_id=farmer_id,
    )
    await db.commit()
    await db.refresh(field)

    # Register in memory for satellite sequence analysis
    service.register_custom_field(
        field_id=ext_id,
        latitude=payload.latitude,
        longitude=payload.longitude,
        field_name=payload.field_name.strip(),
    )

    return {
        "id": field.id,
        "field_id": field.external_field_id,
        "external_field_id": field.external_field_id,
        "clean_field_id": field.clean_field_id,
        "field_name": field.field_name,
        "latitude": float(field.latitude),
        "longitude": float(field.longitude),
        "area_hectares": float(field.area_hectares) if field.area_hectares is not None else None,
        "crop_variety": field.crop_variety,
        "is_active": field.is_active,
        "has_images": False,
        "is_user_created": True,
        "observation_count": 0,
    }


@router.post(
    "/fields/extract-gps",
    response_model=FieldGpsExtractResponse,
    summary="Extract GPS Coordinates from Uploaded Photo (EXIF or OCR)",
    tags=["Fields"],
)
async def extract_gps_endpoint(
    file: UploadFile = File(..., description="Uploaded field leaf photo"),
):
    """
    Two-stage GPS extraction from uploaded image:
    1. EXIF GPS Metadata (Primary)
    2. Computer Vision + Tesseract OCR (Fallback for GPS Map Camera overlays)
    """
    try:
        contents = await read_and_validate_uploaded_image(
            file,
            route_label="GPS extraction",
            verify_image=True,
        )
    finally:
        if file is not None:
            await file.close()

    result = await run_in_threadpool(ocr_gps_service.extract_gps, contents)
    if result.get("found") and result.get("latitude") is not None and result.get("longitude") is not None:
        try:
            lat = float(result["latitude"])
            lon = float(result["longitude"])
            service = FieldHealthService()
            best_field_id = None
            best_field_name = None
            min_dist = float("inf")
            for fid, fmeta in service.field_mapping._master_fields.items():
                flat = float(fmeta.get("latitude", 0.0))
                flon = float(fmeta.get("longitude", 0.0))
                dist = (lat - flat) ** 2 + (lon - flon) ** 2
                if dist < min_dist:
                    min_dist = dist
                    best_field_id = fid
                    best_field_name = fmeta.get("name") or fid
            if best_field_id and min_dist < 0.25:
                result["matched_field_id"] = best_field_id
                if not result.get("location_name"):
                    result["location_name"] = best_field_name
        except Exception as e:
            logger.warning(f"Error matching nearest field to GPS coordinates: {e}")
    return result



def _serialize_analysis_record(record: FieldHealthAnalysis) -> FieldAnalysisRecordResponse:
    """Helper to serialize a FieldHealthAnalysis ORM record to Pydantic response."""
    return FieldAnalysisRecordResponse(
        id=str(record.id),
        farmer_id=str(record.farmer_id),
        field_id=record.field_id,
        field_name=record.field_name,
        latitude=float(record.latitude),
        longitude=float(record.longitude),
        ndvi=float(record.ndvi) if record.ndvi is not None else None,
        ndre=float(record.ndre) if record.ndre is not None else None,
        gndvi=float(record.gndvi) if record.gndvi is not None else None,
        overall_status=record.overall_status,
        health_data=record.health_data,
        time_series=record.time_series,
        created_at=record.created_at.isoformat() if record.created_at else datetime.now(timezone.utc).isoformat(),
    )


@router.get(
    "/fields/health-summary",
    response_model=FieldHealthSummaryResponse,
    summary="Get Aggregated Fields Health Summary",
    tags=["Field Health"],
)
async def get_fields_health_summary(
    current_user: Optional[Farmer] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Computes aggregate vegetation health classification across Sentinel-2 monitored fields
    using calibrated agronomic NDVI thresholds:
    - Healthy (High Vigor): NDVI >= 0.60
    - Needs Attention (Moderate): 0.35 <= NDVI < 0.60
    - High Risk (Vegetation Deficit): NDVI < 0.35

    Calculates strictly from the authenticated farmer's fields and persisted analyses at the database level.
    If unauthenticated or newly registered with 0 fields, returns 0 fields summary.
    Hides all legacy, demo, system-imported, and unassigned records.
    """
    service = FieldHealthService()
    if not current_user:
        return service.get_health_summary(farmer_analyses=[])

    analysis_repo = FieldHealthRepository(db)
    latest_analyses = await analysis_repo.get_latest_analyses_per_field(current_user.id)

    return service.get_health_summary(
        farmer_analyses=latest_analyses,
    )


@router.post(
    "/fields/analysis",
    response_model=FieldAnalysisRecordResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Save Field Health Analysis Record",
    tags=["Field Health"],
)
async def save_field_analysis(
    payload: FieldAnalysisCreateRequest,
    current_user: Farmer = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Persists a verified field health analysis record for the authenticated farmer.
    Enforces strict ownership: records are permanently associated with current_user.id.
    """
    analysis_repo = FieldHealthRepository(db)

    # Extract NDVI / NDRE / GNDVI from health_data if not directly provided
    ndvi = payload.ndvi
    ndre = payload.ndre
    gndvi = payload.gndvi
    overall_status = payload.overall_status

    if payload.health_data and isinstance(payload.health_data, dict):
        latest = payload.health_data.get("latest_indices", {})
        if ndvi is None and latest.get("ndvi") is not None:
            try:
                ndvi = float(latest["ndvi"])
            except (ValueError, TypeError):
                pass
        if ndre is None and latest.get("ndre") is not None:
            try:
                ndre = float(latest["ndre"])
            except (ValueError, TypeError):
                pass
        if gndvi is None and latest.get("gndvi") is not None:
            try:
                gndvi = float(latest["gndvi"])
            except (ValueError, TypeError):
                pass
        if not overall_status:
            overall_health = payload.health_data.get("overall_health", {})
            if isinstance(overall_health, dict):
                overall_status = overall_health.get("condition") or overall_health.get("status")

    record = await analysis_repo.create_analysis(
        farmer_id=current_user.id,
        field_id=payload.field_id,
        field_name=payload.field_name or payload.field_id,
        latitude=payload.latitude,
        longitude=payload.longitude,
        ndvi=ndvi,
        ndre=ndre,
        gndvi=gndvi,
        overall_status=overall_status,
        health_data=payload.health_data,
        time_series=payload.time_series,
    )
    await db.commit()
    await db.refresh(record)
    return _serialize_analysis_record(record)


@router.get(
    "/fields/analysis-history",
    response_model=FieldAnalysisListResponse,
    summary="Get Farmer Field Health Analysis History",
    tags=["Field Health"],
)
async def get_field_analysis_history(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    current_user: Farmer = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Lists persisted field health analysis records for the authenticated farmer.
    Orders newest first. Guarantees multi-tenant isolation.
    """
    analysis_repo = FieldHealthRepository(db)
    records, total_count = await analysis_repo.list_by_farmer(current_user.id, skip=skip, limit=limit)
    return FieldAnalysisListResponse(
        analyses=[_serialize_analysis_record(r) for r in records],
        total_analyses=total_count,
    )


@router.delete(
    "/fields/analysis-history/{analysis_id}",
    summary="Delete Field Health Analysis Record",
    tags=["Field Health"],
)
async def delete_field_analysis(
    analysis_id: str,
    current_user: Farmer = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Deletes an individual field health analysis record belonging to the authenticated farmer.
    """
    try:
        rec_uuid = uuid.UUID(analysis_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid analysis ID format. Must be a valid UUID.",
        )

    analysis_repo = FieldHealthRepository(db)
    deleted = await analysis_repo.delete_analysis(rec_uuid, current_user.id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Analysis record not found or does not belong to the authenticated farmer.",
        )
    await db.commit()
    return {"status": "deleted", "id": analysis_id}


@router.delete(
    "/fields/analysis-history",
    summary="Clear Farmer Field Health Analysis History",
    tags=["Field Health"],
)
async def clear_field_analysis_history(
    current_user: Farmer = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Clears all analysis history records belonging to the authenticated farmer.
    """
    analysis_repo = FieldHealthRepository(db)
    count = await analysis_repo.clear_farmer_analyses(current_user.id)
    await db.commit()
    return {"status": "cleared", "deleted_count": count}


@router.get(
    "/fields/threshold-config",
    summary="Get Field Vegetation Threshold Configuration",
    tags=["Field Health"],
)
async def get_field_threshold_config():
    """
    Returns configurable provisional thresholds, paddy growth-stage registry,
    boundary definitions, and scientific methodology metadata.
    """
    service = FieldHealthService()
    return service.get_threshold_config()



@router.get(
    "/fields/{field_id}",
    response_model=FieldDetailResponse,
    summary="Get Detailed Field Record",
    tags=["Fields"],
)
async def get_field_by_id_endpoint(
    field_id: str,
    current_user: Optional[Farmer] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Retrieves full details for a single field from PostgreSQL by its external ID (e.g. 'FIELD_01')
    or internal UUID primary key.
    Enforces multi-tenant isolation: user-created fields are strictly restricted to their owner.
    Returns HTTP 404 if the field does not exist.
    Returns HTTP 403 if attempting to access another farmer's custom field.
    """
    field_repo = FieldRepository(db)
    field = await field_repo.get_by_identifier(field_id)
    if not field:
        raise FieldNotFoundError(f"Field '{field_id}' was not found in the master field catalog.")

    # Multi-tenant farmer data isolation
    if field.farmer_id is not None or field.is_user_created:
        if current_user is None or (current_user.role != "admin" and field.farmer_id != current_user.id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: You do not have permission to view another farmer's field details.",
            )

    sat_repo = SatelliteRepository(db)
    obs = await sat_repo.get_observations_by_field_uuid(field.id)

    service = FieldMappingService.get_instance()
    active_fields = set()
    if service.is_loaded:
        active_fields = set(r["nearest_satellite_field"] for r in service._dataset_images.values())

    seq_idx = int(field.external_field_id.split("_")[1]) - 1 if "_" in field.external_field_id and field.external_field_id.split("_")[1].isdigit() else 0

    return FieldDetailResponse(
        id=field.id,
        field_id=field.external_field_id,
        external_field_id=field.external_field_id,
        clean_field_id=field.clean_field_id,
        field_name=field.field_name,
        latitude=float(field.latitude),
        longitude=float(field.longitude),
        area_hectares=float(field.area_hectares) if field.area_hectares is not None else None,
        crop_variety=field.crop_variety,
        elevation_m=float(field.elevation_m) if field.elevation_m is not None else None,
        sowing_date=field.sowing_date,
        is_active=field.is_active,
        has_images=field.external_field_id in active_fields,
        observation_count=len(obs),
    )


@router.get(
    "/fields/{field_id}/timeseries",
    response_model=SatelliteTimeSeriesResponse,
    summary="Get Satellite Time-Series for Field",
    tags=["Satellite Time-Series"],
)
async def get_field_timeseries(
    field_id: str,
    start_date: Optional[date] = Query(None, description="Optional start observation date (YYYY-MM-DD)"),
    end_date: Optional[date] = Query(None, description="Optional end observation date (YYYY-MM-DD)"),
    current_user: Optional[Farmer] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Retrieves the chronological Sentinel-2 satellite time-series observations from PostgreSQL.
    Features: NDVI, NDRE, GNDVI.
    Resolves the external field identifier or UUID against the 'fields' table and queries 'satellite_observations'.
    Enforces multi-tenant isolation: user-created fields are strictly restricted to their owner.
    Returns HTTP 404 if field_id is unknown.
    Returns HTTP 403 if attempting to access another farmer's custom field.
    Returns HTTP 503 if satellite sequence data is unavailable or missing.
    """
    sat_repo = SatelliteRepository(db)
    field, observations = await sat_repo.get_observations_by_external_id(
        field_id=field_id,
        start_date=start_date,
        end_date=end_date,
    )

    if field is None:
        raise FieldNotFoundError(f"Field '{field_id}' was not found in the master field catalog.")

    # Multi-tenant farmer data isolation
    if field.farmer_id is not None or field.is_user_created:
        if current_user is None or (current_user.role != "admin" and field.farmer_id != current_user.id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: You do not have permission to view another farmer's time-series data.",
            )

    if not observations:
        raise SatelliteDataUnavailableError(f"No satellite observations available for field '{field.external_field_id}'.")

    seq_idx = int(field.external_field_id.split("_")[1]) - 1 if "_" in field.external_field_id and field.external_field_id.split("_")[1].isdigit() else 0

    timesteps = []
    for i, obs in enumerate(observations):
        timesteps.append({
            "timestep": obs.time_step if obs.time_step is not None else (i + 1),
            "date": obs.observation_date.strftime("%Y-%m-%d") if obs.observation_date else None,
            "ndvi": float(obs.ndvi),
            "ndre": float(obs.ndre),
            "gndvi": float(obs.gndvi),
        })

    return {
        "field_id": field.external_field_id,
        "clean_field_id": field.clean_field_id,
        "sequence_index": seq_idx,
        "features": config.SATELLITE_FEATURES,
        "total_timesteps": len(timesteps),
        "coordinates": {
            "latitude": round(float(field.latitude), 6),
            "longitude": round(float(field.longitude), 6),
        },
        "has_dates": all(t["date"] is not None for t in timesteps),
        "timesteps": timesteps,
    }


@router.get(
    "/fields/{field_id}/health",
    response_model=FieldHealthResponse,
    summary="Get Field Vegetation Health and Trends",
    tags=["Field Health"],
)
async def get_field_health(
    field_id: str,
    growth_stage: Optional[str] = Query(None, description="Optional paddy growth stage (e.g. Tillering, Heading)"),
    current_user: Optional[Farmer] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Computes field-level vegetation health metrics and temporal trends
    from verified Sentinel-2 satellite time-series data.
    Features: NDVI, NDRE, GNDVI.
    Resolves the field against the database (by external_field_id or UUID primary key)
    and authoritative master catalog.
    Enforces multi-tenant isolation: user-created fields are strictly restricted to their owner.
    Returns HTTP 404 if field_id is unknown.
    Returns HTTP 403 if attempting to access another farmer's custom field.
    Returns HTTP 503 if satellite sequence data is unavailable or malformed.
    """
    service = FieldHealthService()
    field_repo = FieldRepository(db)
    db_f = await field_repo.get_by_identifier(field_id)

    if db_f:
        # Multi-tenant farmer data isolation
        if db_f.farmer_id is not None or db_f.is_user_created:
            if current_user is None or (current_user.role != "admin" and db_f.farmer_id != current_user.id):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied: You do not have permission to view another farmer's field health data.",
                )

        canonical_id = db_f.external_field_id
        # Register in FieldMappingService if not already present
        if canonical_id not in service.field_mapping._master_fields:
            service.field_mapping.register_custom_field(
                field_id=canonical_id,
                latitude=float(db_f.latitude),
                longitude=float(db_f.longitude),
                field_name=db_f.field_name,
            )
        # Also register the UUID string as an alias so lookups by UUID find the coordinates/mapping
        if field_id != canonical_id and field_id not in service.field_mapping._master_fields:
            service.field_mapping.register_custom_field(
                field_id=field_id,
                latitude=float(db_f.latitude),
                longitude=float(db_f.longitude),
                field_name=db_f.field_name,
            )
        lookup_id = canonical_id
    elif field_id in service.field_mapping._master_fields and not service.field_mapping._master_fields[field_id].get("is_user_created"):
        lookup_id = field_id
    else:
        # Check FieldHealthAnalysis with select
        fh_res = await db.execute(
            select(FieldHealthAnalysis)
            .where(FieldHealthAnalysis.field_id == field_id)
            .order_by(FieldHealthAnalysis.created_at.desc())
            .limit(1)
        )
        fh = fh_res.scalar_one_or_none()
        if fh:
            if current_user is None or (current_user.role != "admin" and fh.farmer_id != current_user.id):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied: You do not have permission to view another farmer's field health data.",
                )
            if fh.latitude and fh.longitude:
                service.field_mapping.register_custom_field(
                    field_id=fh.field_id,
                    latitude=float(fh.latitude),
                    longitude=float(fh.longitude),
                    field_name=fh.field_name or fh.field_id,
                )
            lookup_id = field_id
        else:
            raise FieldNotFoundError(f"Field '{field_id}' was not found in the master field catalog.")

    health_data = service.get_field_health(lookup_id, growth_stage=growth_stage)
    if health_data and isinstance(health_data, dict):
        health_data["field_id"] = field_id
        if db_f:
            health_data["clean_field_id"] = db_f.clean_field_id
    return health_data


# =====================================================================
# Weather Endpoints (STEP 11E.4)
# =====================================================================

@router.get(
    "/weather/current",
    response_model=CurrentWeatherResponse,
    summary="Get Current Weather Conditions",
    tags=["Weather"],
)
async def get_current_weather_endpoint(
    latitude: float = Query(..., description="WGS84 latitude coordinate (-90.0 to 90.0)"),
    longitude: float = Query(..., description="WGS84 longitude coordinate (-180.0 to 180.0)"),
    timezone: str = Query("Asia/Kolkata", description="IANA timezone identifier (e.g., Asia/Kolkata)"),
    db: AsyncSession = Depends(get_db),
):
    """
    Retrieves real-time atmospheric observations from Open-Meteo for specified coordinates.
    Metrics: Temperature, Relative Humidity, Precipitation, Rainfall, Wind Speed, Weather Condition.
    Caches genuine observations in PostgreSQL 'weather_records' table.
    Returns HTTP 400 if coordinates are out of valid geographic ranges.
    Returns HTTP 503 if the weather service is disabled or provider is unreachable.
    Returns HTTP 502 if upstream provider returns an error or malformed payload.
    """
    if not config.WEATHER_SERVICE_ENABLED:
        raise WeatherServiceDisabledError("Weather service is disabled by configuration.")
    weather_service.validate_coordinates(latitude, longitude)
    weather_repo = WeatherRepository(db)

    # 1. Check recent cached observation (max age 30 minutes)
    try:
        cached = await weather_repo.get_cached_current_weather(
            latitude=latitude,
            longitude=longitude,
            max_age_minutes=30,
        )
        if cached:
            from app.schemas.weather import WeatherCoordinates, WeatherUnits
            return CurrentWeatherResponse(
                provider="Open-Meteo",
                coordinates=WeatherCoordinates(
                    latitude=float(cached.latitude),
                    longitude=float(cached.longitude),
                    elevation=0.0,
                ),
                timezone=cached.timezone or timezone,
                current=CurrentWeatherObservation(
                    time=cached.observation_time.isoformat() if cached.observation_time else (cached.retrieval_time.isoformat() if cached.retrieval_time else None),
                    temperature=float(cached.temperature_c) if cached.temperature_c is not None else None,
                    relative_humidity=float(cached.relative_humidity_pct) if cached.relative_humidity_pct is not None else None,
                    precipitation=float(cached.precipitation_mm) if cached.precipitation_mm is not None else None,
                    rain=float(cached.rain_mm) if cached.rain_mm is not None else None,
                    wind_speed=float(cached.wind_speed_kmh) if cached.wind_speed_kmh is not None else None,
                    weather_code=cached.weather_code,
                    weather_condition=cached.weather_condition,
                ),
                units=WeatherUnits(),
            )
    except Exception as cache_err:
        logger.debug("Weather cache read bypass: %s", cache_err)

    # 2. Fetch fresh atmospheric observation
    weather_data = await run_in_threadpool(
        weather_service.get_current_weather,
        latitude=latitude,
        longitude=longitude,
        timezone=timezone,
    )

    # 3. Cache genuine response to PostgreSQL
    try:
        curr = weather_data.get("current") if isinstance(weather_data, dict) else getattr(weather_data, "current", None)
        if curr:
            temp = curr.get("temperature") if isinstance(curr, dict) else getattr(curr, "temperature", None)
            rh = curr.get("relative_humidity") if isinstance(curr, dict) else getattr(curr, "relative_humidity", None)
            precip = curr.get("precipitation") if isinstance(curr, dict) else getattr(curr, "precipitation", None)
            rain_val = curr.get("rain") if isinstance(curr, dict) else getattr(curr, "rain", None)
            wind = curr.get("wind_speed") if isinstance(curr, dict) else getattr(curr, "wind_speed", None)
            w_code = curr.get("weather_code") if isinstance(curr, dict) else getattr(curr, "weather_code", None)
            w_cond = curr.get("weather_condition") if isinstance(curr, dict) else getattr(curr, "weather_condition", None)

            await weather_repo.record_current_weather(
                latitude=latitude,
                longitude=longitude,
                temperature_c=temp,
                relative_humidity_pct=rh,
                precipitation_mm=precip,
                rain_mm=rain_val,
                wind_speed_kmh=wind,
                weather_code=w_code,
                weather_condition=w_cond,
                provider="Open-Meteo",
                timezone_str=timezone,
            )
            await db.commit()
    except Exception as db_err:
        await db.rollback()
        logger.warning("Could not persist current weather observation to database: %s", db_err)

    return weather_data


@router.get(
    "/weather/forecast",
    response_model=WeatherForecastResponse,
    summary="Get Multi-Day Weather Forecast",
    tags=["Weather"],
)
async def get_weather_forecast_endpoint(
    latitude: float = Query(..., description="WGS84 latitude coordinate (-90.0 to 90.0)"),
    longitude: float = Query(..., description="WGS84 longitude coordinate (-180.0 to 180.0)"),
    forecast_days: int = Query(7, description="Number of daily forecast steps (1 to 7)"),
    timezone: str = Query("Asia/Kolkata", description="IANA timezone identifier (e.g., Asia/Kolkata)"),
    db: AsyncSession = Depends(get_db),
):
    """
    Retrieves multi-day daily weather forecasts from Open-Meteo for specified coordinates.
    Metrics per day: Max/Min Temperature, Precipitation Sum, Rain Sum, Max Wind Speed, Weather Condition.
    Caches genuine forecast summaries into PostgreSQL 'weather_records'.
    Returns HTTP 400 if coordinates are out of bounds or forecast_days is not between 1 and 7.
    Returns HTTP 503 if the weather service is disabled or provider is unreachable.
    Returns HTTP 502 if upstream provider returns an error or malformed payload.
    """
    if not config.WEATHER_SERVICE_ENABLED:
        raise WeatherServiceDisabledError("Weather service is disabled by configuration.")
    weather_service.validate_coordinates(latitude, longitude)
    if forecast_days < 1 or forecast_days > 7:
        raise InvalidForecastDaysError(
            f"Invalid forecast_days '{forecast_days}': must be an integer between 1 and 7."
        )

    forecast_data = await run_in_threadpool(
        weather_service.get_forecast,
        latitude=latitude,
        longitude=longitude,
        forecast_days=forecast_days,
        timezone=timezone,
    )

    # Cache genuine forecast to PostgreSQL
    try:
        weather_repo = WeatherRepository(db)
        daily_items = (
            forecast_data.get("daily_forecast") or forecast_data.get("daily")
            if isinstance(forecast_data, dict)
            else getattr(forecast_data, "daily_forecast", getattr(forecast_data, "daily", []))
        ) or []
        items = []
        for d in daily_items:
            items.append(d if isinstance(d, dict) else d.model_dump())
        await weather_repo.record_forecast_days(
            latitude=latitude,
            longitude=longitude,
            forecast_items=items,
            provider="Open-Meteo",
            timezone_str=timezone,
        )
        await db.commit()
    except Exception as db_err:
        await db.rollback()
        logger.warning("Could not persist weather forecast days to database: %s", db_err)

    return forecast_data


@router.get(
    "/fields/{field_id}/weather",
    response_model=FieldWeatherResponse,
    summary="Get Current Weather and Forecast for Field",
    tags=["Weather"],
)
async def get_field_weather_endpoint(
    field_id: str,
    forecast_days: int = Query(7, description="Number of daily forecast steps (1 to 7)"),
    timezone: Optional[str] = Query(None, description="Optional IANA timezone name (defaults to Asia/Kolkata)"),
    current_user: Optional[Farmer] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Resolves authoritative centroid coordinates for a field from PostgreSQL / master field catalog,
    then retrieves both real-time atmospheric measurements and multi-day agro-forecasts in a
    single efficient Open-Meteo API query, caching records with field_id link.
    Enforces multi-tenant isolation: user-created fields are strictly restricted to their owner.
    Returns HTTP 404 if field_id is unknown.
    Returns HTTP 403 if attempting to access another farmer's custom field.
    Returns HTTP 400 if field coordinates or forecast_days are invalid.
    Returns HTTP 503 if the weather service is disabled or provider is unreachable.
    Returns HTTP 502 if upstream provider returns an error or malformed payload.
    """
    if not config.WEATHER_SERVICE_ENABLED:
        raise WeatherServiceDisabledError("Weather service is disabled by configuration.")
    if forecast_days < 1 or forecast_days > 7:
        raise InvalidForecastDaysError(
            f"Invalid forecast_days '{forecast_days}': must be an integer between 1 and 7."
        )

    field_repo = FieldRepository(db)
    field = await field_repo.get_by_identifier(field_id)

    # Multi-tenant farmer data isolation
    if field and (field.farmer_id is not None or field.is_user_created):
        if current_user is None or (current_user.role != "admin" and field.farmer_id != current_user.id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: You do not have permission to view weather data for this field.",
            )

    # Use canonical field_id if found, else original string for service resolution
    canonical_id = field.external_field_id if field else field_id

    try:
        field_weather_data = await run_in_threadpool(
            weather_service.get_weather_for_field,
            field_id=canonical_id,
            forecast_days=forecast_days,
            timezone=timezone,
        )
    except (WeatherServiceUnavailableError, WeatherProviderError) as upstream_err:
        if field:
            try:
                weather_repo = WeatherRepository(db)
                cached = await weather_repo.get_cached_current_weather(
                    latitude=float(field.latitude),
                    longitude=float(field.longitude),
                    max_age_minutes=180,
                )
                if cached:
                    cached_forecasts = await weather_repo.get_cached_forecast(
                        latitude=float(field.latitude),
                        longitude=float(field.longitude),
                        forecast_days=forecast_days,
                        max_age_hours=12,
                    )
                    from app.schemas.weather import WeatherCoordinates, WeatherUnits, CurrentWeatherObservation, DailyForecastItem
                    daily_items = []
                    for f in cached_forecasts:
                        daily_items.append(
                            DailyForecastItem(
                                date=f.forecast_date.strftime("%Y-%m-%d") if f.forecast_date else "",
                                temperature_max=float(f.temperature_max_c) if f.temperature_max_c is not None else None,
                                temperature_min=float(f.temperature_min_c) if f.temperature_min_c is not None else None,
                                precipitation_sum=float(f.precipitation_mm) if f.precipitation_mm is not None else None,
                                rain_sum=float(f.rain_mm) if f.rain_mm is not None else None,
                                wind_speed_max=float(f.wind_speed_max_kmh) if f.wind_speed_max_kmh is not None else None,
                                weather_code=f.weather_code,
                                weather_condition=f.weather_condition,
                            )
                        )
                    clean_id_val = getattr(field, "clean_field_id", None)
                    return FieldWeatherResponse(
                        field_id=canonical_id,
                        requested_field_id=field_id,
                        clean_field_id=clean_id_val,
                        provider="Open-Meteo (Cached)",
                        coordinates=WeatherCoordinates(
                            latitude=float(field.latitude),
                            longitude=float(field.longitude),
                            elevation=0.0,
                        ),
                        timezone=cached.timezone or timezone or "Asia/Kolkata",
                        current=CurrentWeatherObservation(
                            time=cached.observation_time.isoformat() if cached.observation_time else (cached.retrieval_time.isoformat() if cached.retrieval_time else None),
                            temperature=float(cached.temperature_c) if cached.temperature_c is not None else None,
                            relative_humidity=float(cached.relative_humidity_pct) if cached.relative_humidity_pct is not None else None,
                            precipitation=float(cached.precipitation_mm) if cached.precipitation_mm is not None else None,
                            rain=float(cached.rain_mm) if cached.rain_mm is not None else None,
                            wind_speed=float(cached.wind_speed_kmh) if cached.wind_speed_kmh is not None else None,
                            weather_code=cached.weather_code,
                            weather_condition=cached.weather_condition,
                        ),
                        daily_forecast=daily_items,
                        units=WeatherUnits(),
                    )
            except Exception as fb_err:
                logger.debug("Field weather cache fallback bypass: %s", fb_err)
        raise upstream_err

    if field:
        try:
            weather_repo = WeatherRepository(db)
            curr = field_weather_data.get("current") if isinstance(field_weather_data, dict) else getattr(field_weather_data, "current", None)
            if curr:
                temp = curr.get("temperature") if isinstance(curr, dict) else getattr(curr, "temperature", None)
                rh = curr.get("relative_humidity") if isinstance(curr, dict) else getattr(curr, "relative_humidity", None)
                precip = curr.get("precipitation") if isinstance(curr, dict) else getattr(curr, "precipitation", None)
                rain_val = curr.get("rain") if isinstance(curr, dict) else getattr(curr, "rain", None)
                wind = curr.get("wind_speed") if isinstance(curr, dict) else getattr(curr, "wind_speed", None)
                w_code = curr.get("weather_code") if isinstance(curr, dict) else getattr(curr, "weather_code", None)
                w_cond = curr.get("weather_condition") if isinstance(curr, dict) else getattr(curr, "weather_condition", None)

                await weather_repo.record_current_weather(
                    latitude=float(field.latitude),
                    longitude=float(field.longitude),
                    temperature_c=temp,
                    relative_humidity_pct=rh,
                    precipitation_mm=precip,
                    rain_mm=rain_val,
                    wind_speed_kmh=wind,
                    weather_code=w_code,
                    weather_condition=w_cond,
                    field_id=field.id,
                    provider="Open-Meteo",
                    timezone_str=timezone or "Asia/Kolkata",
                )

            # Also cache forecast days if present
            daily_items = (
                field_weather_data.get("daily_forecast") or field_weather_data.get("daily")
                if isinstance(field_weather_data, dict)
                else getattr(field_weather_data, "daily_forecast", getattr(field_weather_data, "daily", []))
            ) or []
            if daily_items:
                items = [d if isinstance(d, dict) else d.model_dump() for d in daily_items]
                await weather_repo.record_forecast_days(
                    latitude=float(field.latitude),
                    longitude=float(field.longitude),
                    forecast_items=items,
                    field_id=field.id,
                    provider="Open-Meteo",
                    timezone_str=timezone or "Asia/Kolkata",
                )
            await db.commit()
        except Exception as db_err:
            await db.rollback()
            logger.warning("Could not persist field weather observation to database: %s", db_err)

    return field_weather_data


# ============================================================
# FARMER Q&A & AGRICULTURAL ADVISORY ENDPOINTS (STEPS 9 & 10)
# ============================================================

from app.services.qa_service import answer_farmer_question, QAService
from app.services.advisory_service import get_disease_advisory, AdvisoryService


class QuestionRequest(BaseModel):
    question: str
    field_id: Optional[str] = None
    session_id: Optional[str] = None
    detected_disease: Optional[str] = None
    confidence: Optional[float] = None
    language: Optional[str] = "en"


class AdvisoryRequest(BaseModel):
    prediction_id: Optional[str] = None
    disease_name: Optional[str] = None
    confidence: Optional[float] = None
    session_id: Optional[str] = None


@router.post(
    "/qa",
    summary="Farmer Agricultural Q&A",
    tags=["Advisory & Q&A"],
)
@router.post(
    "/advisory/ask",
    summary="Farmer Agricultural Q&A (Alias)",
    tags=["Advisory & Q&A"],
    include_in_schema=False,
)
@router.post(
    "/api/v1/qa",
    summary="Farmer Agricultural Q&A (V1 Alias)",
    tags=["Advisory & Q&A"],
    include_in_schema=False,
)
async def ask_farmer_question(
    request: Request,
    question: Optional[str] = Form(None),
    field_id: Optional[str] = Form(None),
    session_id: Optional[str] = Form(None),
    detected_disease: Optional[str] = Form(None),
    confidence: Optional[float] = Form(None),
    language: Optional[str] = Form("en"),
):
    """
    Dedicated text-based Q&A endpoint for farmers (Step 10).
    Accepts natural language questions regarding paddy cultivation, diseases,
    fertilizer schedules, water management, pest control, and symptoms.
    Supports session-isolated conversation memory and follow-up query resolution.
    Does not require a leaf image. Accepts either JSON or Form data.
    """
    q_text = question
    f_id = field_id
    s_id = session_id or request.headers.get("x-session-id")
    d_disease = detected_disease
    conf = confidence
    lang = language or "en"

    # Support JSON payload if content-type is json
    if request.headers.get("content-type", "").startswith("application/json"):
        try:
            body = await request.json()
            if isinstance(body, dict):
                q_text = body.get("question") or q_text
                f_id = body.get("field_id") or f_id
                s_id = body.get("session_id") or s_id
                d_disease = body.get("detected_disease") or body.get("disease") or d_disease
                conf = body.get("confidence") or conf
                lang = body.get("language") or lang
        except Exception:
            pass

    if not q_text or not q_text.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing question parameter. Please provide a valid farmer question in English.",
        )

    result = await run_in_threadpool(
        answer_farmer_question,
        question=q_text.strip(),
        field_id=f_id.strip() if f_id else None,
        session_id=s_id.strip() if s_id else None,
        detected_disease=d_disease.strip() if d_disease else None,
        prediction_confidence=float(conf) if conf is not None else None,
        language=lang,
    )
    return result


@router.post(
    "/advisory/disease",
    summary="Generate Agricultural Disease Advisory (Multipart/Form)",
    tags=["Advisory & Q&A"],
    include_in_schema=False,
)
async def get_advisory_endpoint(
    request: Request,
    prediction_id: Optional[str] = Form(None),
    disease_name: Optional[str] = Form(None),
    confidence: Optional[float] = Form(None),
    session_id: Optional[str] = Form(None),
    file: Optional[UploadFile] = File(None),
    current_user: Optional[Farmer] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Generates a structured agronomic advisory based on a prediction record,
    detected disease, or uploaded leaf image (Step 10).
    """
    p_id = prediction_id
    d_name = disease_name
    conf = confidence
    s_id = session_id or request.headers.get("x-session-id")

    if request.headers.get("content-type", "").startswith("application/json"):
        try:
            body = await request.json()
            if isinstance(body, dict):
                p_id = body.get("prediction_id") or p_id
                d_name = body.get("disease_name") or body.get("disease") or d_name
                conf = body.get("confidence") or conf
                s_id = body.get("session_id") or s_id
        except Exception:
            pass

    # Option 1: File uploaded with strict size/extension/Pillow guards
    if file and file.filename:
        try:
            content = await read_and_validate_uploaded_image(file, route_label="Advisory disease")
        finally:
            await file.close()
        return await run_in_threadpool(get_disease_advisory, content, session_id=s_id)

    # Option 2: Lookup by prediction_id (strictly authorized)
    if p_id:
        try:
            p_uuid = uuid.UUID(str(p_id).strip())
        except ValueError as err:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid prediction_id UUID.") from err
        if current_user is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required to look up a prediction by ID.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        pred_repo = PredictionRepository(db)
        rec = await pred_repo.get_by_id(p_uuid)
        if not rec or (current_user.role != "admin" and rec.farmer_id != current_user.id):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Prediction record '{p_id}' was not found.",
            )
        input_data = {
            "disease_name": rec.predicted_disease,
            "confidence": rec.confidence,
            "top_3_predictions": rec.top_k_predictions or [],
            "is_healthy": rec.is_healthy,
        }
        return await run_in_threadpool(get_disease_advisory, input_data, session_id=s_id)

    # Option 3: Disease name and confidence provided
    if d_name:
        input_data = {
            "disease_name": d_name,
            "confidence": conf if conf is not None else 1.0,
            "top_3_predictions": [{"disease": d_name, "probability": conf or 1.0}],
        }
        return await run_in_threadpool(get_disease_advisory, input_data, session_id=s_id)

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Please provide a disease_name, prediction_id, or uploaded leaf image to generate an advisory.",
    )


@router.post("/predict", summary="Paddy Disease Prediction", tags=["Prediction"])
async def predict_disease(
    background_tasks: BackgroundTasks,
    file: Optional[UploadFile] = File(None, description="Paddy leaf image file"),
    latitude: Optional[float] = Form(None, description="Field latitude"),
    longitude: Optional[float] = Form(None, description="Field longitude"),
    field_id: Optional[str] = Form(None, description="Field identifier"),
    question: Optional[str] = Form(None, description="Farmer advisory query"),
    language: Optional[str] = Form("en", description="Preferred response language"),
    sms_consent: bool = Form(False, description="Farmer consent to receive SMS notifications about disease detection results"),
    current_user: Optional[Farmer] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Paddy disease classification with request validation:
    - 400: Missing image / empty file / corrupted image.
    - 415: Unsupported file extension.
    - 413: File larger than MAX_UPLOAD_SIZE_MB.
    - 503: Model checkpoint missing.
    - 500: Unexpected inference error.
    Persists successful predictions to PostgreSQL 'prediction_history' table.
    """
    # 1. Validate file presence
    if file is None or not file.filename:
        logger.warning("Prediction request rejected: No image file provided.")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing uploaded image. Please provide a valid paddy leaf image file.",
        )

    try:
        # 2-4. Validate extension, bounded size cap, and Pillow decode
        content = await read_and_validate_uploaded_image(file, route_label="Prediction")

        # Validate optional field_id ownership before inference or persistence
        field_uuid = None
        if field_id and isinstance(field_id, str) and field_id.strip():
            field_repo = FieldRepository(db)
            field_record = await field_repo.get_by_identifier(field_id.strip())
            if field_record:
                if (field_record.farmer_id is not None or field_record.is_user_created) and (
                    current_user is None or (current_user.role != "admin" and field_record.farmer_id != current_user.id)
                ):
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="Access denied: You do not have permission to associate predictions with another farmer's field.",
                    )
                field_uuid = field_record.id

        # 5. Model execution (runs in a worker thread so the server stays responsive)
        try:
            prediction_service = PredictionService()
            result = await run_in_threadpool(prediction_service.predict, content)

            if field_id and isinstance(field_id, str):
                result["field_id"] = field_id
            if isinstance(latitude, (int, float)) and isinstance(longitude, (int, float)):
                result["coordinates"] = {"latitude": latitude, "longitude": longitude}
            if question and isinstance(question, str):
                result["question"] = question
            if language and isinstance(language, str):
                result["language"] = language

            # Persist successful prediction to PostgreSQL prediction_history
            try:
                pred_repo = PredictionRepository(db)
                image_sha256 = hashlib.sha256(content).hexdigest()
                disease_name = result["disease"]
                pred_index = result["predicted_index"]
                conf = float(result["confidence"])
                is_healthy_flag = bool(result.get("is_healthy", False))
                top_k = result.get("top3") or result.get("top_3_predictions", [])

                pred_record = await pred_repo.create_prediction(
                    prediction_mode="image_only",
                    model_name="EfficientNet-B4",
                    model_version=config.MODEL_VERSION,
                    predicted_disease=disease_name,
                    predicted_class_index=pred_index,
                    confidence=conf,
                    is_healthy=is_healthy_flag,
                    top_k_predictions=top_k,
                    field_id=field_uuid,
                    farmer_id=current_user.id if current_user else None,
                    low_confidence=conf < 0.60,
                    image_sha256=image_sha256,
                    farmer_question=question,
                    response_language=language or "en",
                    inference_latency_ms=result.get("inference_time_ms"),
                    device=config.DEVICE,
                )
                await db.commit()
                result["prediction_id"] = str(pred_record.id)

                # Trigger non-blocking SMS notification via BackgroundTasks if consent, auth, and valid phone are present
                if current_user and current_user.normalized_mobile and sms_consent:
                    target_phone = current_user.normalized_mobile
                    if is_valid_e164_phone(target_phone):
                        sms_lang = normalize_sms_language(language)
                        background_tasks.add_task(
                            sms_service.send_prediction_notification,
                            target_phone,
                            disease_name,
                            conf,
                            current_user.full_name or current_user.username,
                            sms_lang,
                        )
                        logger.info(
                            "Enqueued background TextBee SMS notification (%s) for %s.",
                            sms_lang,
                            mask_phone_number(target_phone),
                        )
                    else:
                        logger.warning(
                            "Prediction SMS skipped: Farmer %s mobile '%s' is not valid E.164.",
                            current_user.username,
                            mask_phone_number(target_phone),
                        )
                elif current_user and not sms_consent:
                    logger.debug("Prediction SMS skipped: Farmer %s has not consented to SMS alerts.", current_user.username)
            except Exception as db_err:
                await db.rollback()
                logger.error("Failed to persist image-only prediction to database: %s", db_err, exc_info=True)
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="Inference succeeded but database persistence failed due to an internal database error.",
                ) from db_err

            return result
        except HTTPException:
            raise
        except FileNotFoundError as err:
            logger.error("AI Model checkpoint not found: %s", err)
            raise ModelUnavailableError("AI model checkpoint is currently unavailable.") from err
        except Exception as err:
            logger.error("Prediction inference failed: %s", err, exc_info=True)
            raise ModelInferenceError("An error occurred during model prediction.") from err

    finally:
        await file.close()


@router.post(
    "/predict/multimodal",
    response_model=MultimodalPredictionResponse,
    summary="Multimodal Paddy Disease Prediction",
    tags=["Prediction"],
)
async def predict_disease_multimodal(
    file: Optional[UploadFile] = File(None, description="Paddy leaf image file (parameter 'file')"),
    image: Optional[UploadFile] = File(None, description="Paddy leaf image file (parameter 'image')"),
    field_id: Optional[str] = Form(None, description="Valid field identifier (e.g. FIELD_01)"),
    current_user: Optional[Farmer] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Multimodal Paddy Disease Classification fusing:
    1. Uploaded paddy leaf image (EfficientNet-B4 visual backbone -> 1792-D).
    2. Field-specific Sentinel-2 satellite time-series sequence (10 timesteps x 3 features).
    3. TemporalCrossAttentionModel for classification across 11 disease classes.

    Validation rules:
    - 400: Missing image file, empty file, corrupted image, or missing field_id.
    - 404: Unknown field_id not found in master field catalog.
    - 413: Image exceeds MAX_UPLOAD_SIZE_MB.
    - 415: Unsupported image file format.
    - 503: Multimodal or image checkpoint missing / satellite data unavailable.
    - 500: Unexpected inference error.
    Persists successful predictions to PostgreSQL 'prediction_history' table.
    """
    # 1. Resolve image file input (supports either 'file' or 'image' form field)
    target_file = file or image
    if target_file is None or not target_file.filename:
        logger.warning("Multimodal prediction rejected: No image file provided.")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing uploaded image. Please provide a valid paddy leaf image file using 'file' or 'image'.",
        )

    # 2. Validate field_id presence
    if not field_id or not field_id.strip():
        logger.warning("Multimodal prediction rejected: Missing 'field_id' parameter.")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing required 'field_id' parameter. Please provide a valid field ID (e.g., 'FIELD_01').",
        )

    try:
        # 3-5. Validate extension, bounded size cap, and Pillow decode
        content = await read_and_validate_uploaded_image(target_file, route_label="Multimodal prediction")

        clean_field_id = field_id.strip()
        field_repo = FieldRepository(db)
        field_record = await field_repo.get_by_identifier(clean_field_id)
        if field_record and (field_record.farmer_id is not None or field_record.is_user_created):
            if current_user is None or (current_user.role != "admin" and field_record.farmer_id != current_user.id):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied: You do not have permission to run multimodal predictions on another farmer's field.",
                )

        # 6. Execute multimodal prediction in worker thread
        multimodal_service = MultimodalPredictionService()
        result = await run_in_threadpool(multimodal_service.predict, content, clean_field_id)

        # 7. Persist multimodal prediction to PostgreSQL
        try:
            field_uuid = field_record.id if field_record else None

            pred_repo = PredictionRepository(db)
            image_sha256 = hashlib.sha256(content).hexdigest()
            top_pred = result["top_3_predictions"][0]
            top_disease = top_pred["disease"]
            top_index = int(top_pred["index"])
            conf = float(result["confidence"])
            top_k = [dict(p) for p in result["top_3_predictions"]]
            attention_w = result.get("temporal_attention_weights")

            pred_record = await pred_repo.create_prediction(
                prediction_mode="multimodal",
                model_name="TemporalCrossAttention",
                model_version=config.MULTIMODAL_MODEL_VERSION,
                predicted_disease=top_disease,
                predicted_class_index=top_index,
                confidence=conf,
                is_healthy=False,  # Multimodal model excludes 'normal' and 'leaf_smut'
                top_k_predictions=top_k,
                field_id=field_uuid,
                farmer_id=current_user.id if current_user else None,
                low_confidence=conf < 0.60,
                attention_weights=attention_w,
                image_sha256=image_sha256,
                response_language="en",
                device=config.DEVICE,
            )
            await db.commit()
            result["prediction_id"] = str(pred_record.id)
        except Exception as db_err:
            await db.rollback()
            logger.error("Failed to persist multimodal prediction to database: %s", db_err, exc_info=True)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Multimodal inference succeeded but database persistence failed due to an internal database error.",
            ) from db_err

        return result

    finally:
        await target_file.close()


@router.get(
    "/predictions",
    response_model=PredictionListResponse,
    summary="List Prediction History",
    tags=["Prediction"],
)
async def list_predictions_endpoint(
    prediction_id: Optional[str] = Query(None, description="Filter by unique prediction ID (UUID)"),
    field_id: Optional[str] = Query(None, description="Filter by external field ID (e.g. FIELD_01) or UUID"),
    prediction_mode: Optional[str] = Query(None, description="Filter by mode ('image_only' or 'multimodal')"),
    disease: Optional[str] = Query(None, description="Filter by predicted disease name (e.g. 'tungro', 'sheath_blight')"),
    start_date: Optional[datetime] = Query(None, description="Filter inferences created on or after this UTC timestamp (ISO 8601)"),
    end_date: Optional[datetime] = Query(None, description="Filter inferences created on or before this UTC timestamp (ISO 8601)"),
    farmer_id: Optional[str] = Query(None, description="Filter by farmer UUID (administrative privilege only)"),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(50, ge=1, le=200, description="Items per page"),
    current_user: Optional[Farmer] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Retrieves historical disease classification inferences from PostgreSQL.
    Enforces authenticated farmer ownership at the backend/database query level.
    """
    if not current_user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required to access prediction history. Please provide a valid Bearer token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if prediction_mode and prediction_mode not in ("image_only", "multimodal"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid prediction_mode '{prediction_mode}'. Allowed values: 'image_only', 'multimodal'.",
        )

    if start_date and end_date and start_date > end_date:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid date range: 'start_date' cannot be later than 'end_date'.",
        )

    pred_uuid = None
    if prediction_id:
        try:
            pred_uuid = uuid.UUID(prediction_id)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid prediction_id '{prediction_id}': must be a valid UUID.",
            )

    field_uuid = None
    if field_id:
        try:
            field_uuid = uuid.UUID(field_id)
        except ValueError:
            field_repo = FieldRepository(db)
            f_rec = await field_repo.get_by_external_id(field_id)
            if f_rec:
                field_uuid = f_rec.id
            else:
                return PredictionListResponse(predictions=[], total_predictions=0, page=page, page_size=page_size)

    # Determine farmer isolation filter at backend query level
    target_farmer_id: Optional[uuid.UUID] = None
    if current_user.role != "admin":
        # Strictly enforce authenticated farmer ownership.
        # Ignores any client-supplied farmer_id parameter to prevent unauthorized data exposure.
        target_farmer_id = current_user.id
    else:
        # Admins can optionally filter by a specific farmer or view all
        if farmer_id:
            try:
                target_farmer_id = uuid.UUID(farmer_id)
            except ValueError:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Invalid farmer_id '{farmer_id}': must be a valid UUID.",
                )

    pred_repo = PredictionRepository(db)
    skip = (page - 1) * page_size
    records, total_count = await pred_repo.list_predictions(
        prediction_id=pred_uuid,
        field_id=field_uuid,
        prediction_mode=prediction_mode,
        disease=disease,
        start_date=start_date,
        end_date=end_date,
        skip=skip,
        limit=page_size,
        farmer_id=target_farmer_id,
    )

    items = []
    for r in records:
        items.append(
            PredictionRecordResponse(
                id=r.id,
                farmer_id=r.farmer_id,
                field_id=r.field_id,
                prediction_mode=r.prediction_mode,
                model_name=r.model_name,
                model_version=r.model_version,
                predicted_disease=r.predicted_disease,
                predicted_class_index=r.predicted_class_index,
                confidence=float(r.confidence),
                is_healthy=r.is_healthy,
                low_confidence=r.low_confidence,
                top_k_predictions=r.top_k_predictions,
                attention_weights=r.attention_weights,
                image_sha256=r.image_sha256,
                farmer_question=r.farmer_question,
                response_language=r.response_language,
                inference_latency_ms=float(r.inference_latency_ms) if r.inference_latency_ms is not None else None,
                device=r.device,
                created_at=r.created_at,
            )
        )

    return PredictionListResponse(
        predictions=items,
        total_predictions=total_count,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/predictions/{prediction_id}",
    response_model=PredictionRecordResponse,
    summary="Get Specific Prediction Record",
    tags=["Prediction"],
)
async def get_prediction_by_id_endpoint(
    prediction_id: uuid.UUID,
    current_user: Optional[Farmer] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Retrieves full details for a single diagnostic prediction inference log by UUID.
    Enforces authenticated farmer ownership.
    """
    if not current_user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required to access prediction record. Please provide a valid Bearer token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    pred_repo = PredictionRepository(db)
    record = await pred_repo.get_by_id(prediction_id)
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Prediction record '{prediction_id}' was not found.",
        )

    # Security: If not admin, farmer can ONLY view their own prediction records.
    # Legacy / unassigned records (farmer_id is None) or another farmer's records are inaccessible.
    if current_user.role != "admin" and record.farmer_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Prediction record '{prediction_id}' was not found.",
        )

    return PredictionRecordResponse(
        id=record.id,
        farmer_id=record.farmer_id,
        field_id=record.field_id,
        prediction_mode=record.prediction_mode,
        model_name=record.model_name,
        model_version=record.model_version,
        predicted_disease=record.predicted_disease,
        predicted_class_index=record.predicted_class_index,
        confidence=float(record.confidence),
        is_healthy=record.is_healthy,
        low_confidence=record.low_confidence,
        top_k_predictions=record.top_k_predictions,
        attention_weights=record.attention_weights,
        image_sha256=record.image_sha256,
        farmer_question=record.farmer_question,
        response_language=record.response_language,
        inference_latency_ms=float(record.inference_latency_ms) if record.inference_latency_ms is not None else None,
        device=record.device,
        created_at=record.created_at,
    )


@router.post(
    "/reports/generate/{prediction_id}",
    response_model=ReportResponse,
    summary="Generate Disease Detection Diagnostic Report",
    tags=["Reports"],
)
async def generate_disease_report_endpoint(
    prediction_id: uuid.UUID,
    force_regenerate: bool = Query(False, description="Whether to compile a fresh report if one already exists"),
    file_format: str = Query("json", description="Report artifact format ('json', 'pdf')"),
    response: Response = None,
    current_user: Farmer = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Generates and persists a disease detection diagnostic report compiled from an existing
    PostgreSQL prediction_history record belonging to the authenticated farmer (or Admin).
    """
    pred_repo = PredictionRepository(db)
    pred_record = await pred_repo.get_by_id(prediction_id)
    if not pred_record or (current_user.role != "admin" and pred_record.farmer_id != current_user.id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Prediction record '{prediction_id}' was not found.",
        )
    report_service = ReportService(db)
    report, is_new = await report_service.generate_diagnostic_report(
        prediction_id=prediction_id,
        force_regenerate=force_regenerate,
        file_format=file_format,
    )

    if response is not None:
        response.status_code = status.HTTP_201_CREATED if is_new else status.HTTP_200_OK

    return ReportResponse(
        id=report.id,
        prediction_id=report.prediction_id,
        field_id=report.field_id,
        report_type=report.report_type,
        title=report.title,
        summary=report.summary,
        status=report.status,
        file_format=report.file_format,
        file_size_bytes=report.file_size_bytes,
        report_metadata=report.report_metadata,
        generated_by=report.generated_by,
        created_at=report.created_at,
    )


@router.get(
    "/reports",
    response_model=ReportListResponse,
    summary="List Generated Reports",
    tags=["Reports"],
)
async def list_reports_endpoint(
    prediction_id: Optional[str] = Query(None, description="Filter by associated prediction UUID"),
    field_id: Optional[str] = Query(None, description="Filter by external field ID (e.g. FIELD_01) or field UUID"),
    report_type: Optional[str] = Query(None, description="Filter by category ('disease_diagnostic', 'field_health_summary', etc.)"),
    status_filter: Optional[str] = Query(None, alias="status", description="Filter by status ('completed', 'generating', 'failed')"),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(50, ge=1, le=200, description="Items per page"),
    current_user: Farmer = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Retrieves a paginated list of compiled reports with optional filters.
    """
    pred_uuid = None
    if prediction_id and prediction_id.strip():
        try:
            pred_uuid = uuid.UUID(prediction_id.strip())
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid prediction_id '{prediction_id}': must be a valid UUID.",
            )

    field_uuid = None
    if field_id and field_id.strip():
        f_val = field_id.strip()
        try:
            field_uuid = uuid.UUID(f_val)
        except ValueError:
            field_repo = FieldRepository(db)
            f_rec = await field_repo.get_by_external_id(f_val)
            if f_rec:
                field_uuid = f_rec.id
            else:
                return ReportListResponse(reports=[], total_reports=0, page=page, page_size=page_size)

    clean_report_type = report_type.strip() if report_type and report_type.strip() else None
    if clean_report_type and clean_report_type not in (
        "disease_diagnostic",
        "field_health_summary",
        "seasonal_advisory",
        "market_intelligence",
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid report_type '{report_type}'. Allowed values: 'disease_diagnostic', 'field_health_summary', 'seasonal_advisory', 'market_intelligence'.",
        )

    clean_status = status_filter.strip() if status_filter and status_filter.strip() else None
    if clean_status and clean_status not in ("generating", "completed", "failed"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid status '{status_filter}'. Allowed values: 'generating', 'completed', 'failed'.",
        )

    target_farmer_id = None if current_user.role == "admin" else current_user.id
    report_service = ReportService(db)
    skip = (page - 1) * page_size
    records, total_count = await report_service.list_reports(
        prediction_id=pred_uuid,
        field_id=field_uuid,
        report_type=clean_report_type,
        status_filter=clean_status,
        farmer_id=target_farmer_id,
        skip=skip,
        limit=page_size,
    )

    items = [
        ReportResponse(
            id=r.id,
            prediction_id=r.prediction_id,
            field_id=r.field_id,
            report_type=r.report_type,
            title=r.title,
            summary=r.summary,
            status=r.status,
            file_format=r.file_format,
            file_size_bytes=r.file_size_bytes,
            report_metadata=r.report_metadata,
            generated_by=r.generated_by,
            created_at=r.created_at,
        )
        for r in records
    ]

    return ReportListResponse(
        reports=items,
        total_reports=total_count,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/reports/{report_id}",
    response_model=ReportResponse,
    summary="Get Specific Report by ID",
    tags=["Reports"],
)
async def get_report_by_id_endpoint(
    report_id: uuid.UUID,
    current_user: Farmer = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Retrieves full details for a single report belonging to the authenticated farmer (or Admin).
    """
    report_service = ReportService(db)
    report = await report_service.get_report_by_id(
        report_id,
        farmer_id=current_user.id,
        is_admin=(current_user.role == "admin"),
    )

    return ReportResponse(
        id=report.id,
        prediction_id=report.prediction_id,
        field_id=report.field_id,
        report_type=report.report_type,
        title=report.title,
        summary=report.summary,
        status=report.status,
        file_format=report.file_format,
        file_size_bytes=report.file_size_bytes,
        report_metadata=report.report_metadata,
        generated_by=report.generated_by,
        created_at=report.created_at,
    )


@router.get(
    "/reports/{report_id}/download",
    summary="Download Diagnostic Report PDF",
    tags=["Reports"],
    responses={
        200: {
            "content": {"application/pdf": {}},
            "description": "Returns the compiled diagnostic report PDF document.",
        },
        404: {"description": "Report not found."},
        422: {"description": "Validation error (malformed report_id UUID)."},
    },
)
async def download_report_pdf_endpoint(
    report_id: uuid.UUID,
    regenerate: bool = Query(False, description="Whether to force re-compiling the PDF artifact in memory from database metadata"),
    current_user: Farmer = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Downloads the compiled PDF diagnostic report for a specific report UUID
    owned by the authenticated farmer (or Admin). Does not mutate DB or disk on GET.
    """
    report_service = ReportService(db)
    pdf_bytes, filename = await report_service.get_pdf_artifact_bytes(
        report_id,
        force_regenerate=regenerate,
        farmer_id=current_user.id,
        is_admin=(current_user.role == "admin"),
    )

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Content-Length": str(len(pdf_bytes)),
            "X-Report-Id": str(report_id),
        },
    )


@router.post(
    "/explain/gradcam",
    response_model=GradCAMResponse,
    summary="Generate Grad-CAM Visual Explanation",
    tags=["Explanation"],
)
async def explain_gradcam(
    file: Optional[UploadFile] = File(None, description="Paddy leaf image file (parameter 'file')"),
    image: Optional[UploadFile] = File(None, description="Paddy leaf image file (parameter 'image')"),
    target_class: Optional[str] = Form(None, description="Target disease class name to explain (defaults to top predicted class)"),
    target_index: Optional[int] = Form(None, description="Target disease class index (0-12) to explain"),
    alpha: Optional[float] = Form(0.5, description="Overlay blending opacity [0.1 - 0.9]"),
    response_format: Optional[str] = Form("json", description="Response format: 'json' (default) or 'image'"),
):
    """
    Computes Gradient-weighted Class Activation Mapping (Grad-CAM)
    on the final convolutional layer (features[8]) of the trained EfficientNet-B4 model.

    Highlights image regions that positively contributed to the target disease class score.
    Returns a structured JSON response containing the base64 data URI overlay,
    saved visualization URL, and scientific interpretation disclaimers.
    Optionally returns raw JPEG image when response_format='image'.
    """
    # 1. Resolve image file input
    target_file = file or image
    if target_file is None or not target_file.filename:
        logger.warning("Grad-CAM request rejected: No image file provided.")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing uploaded image. Please provide a valid paddy leaf image file using 'file' or 'image'.",
        )

    # 3. Validate target_class / target_index if provided
    gradcam_service = GradCAMService()
    try:
        gradcam_service.validate_target_class(target_class, target_index)
    except ValueError as val_err:
        logger.warning("Grad-CAM request rejected: %s", val_err)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(val_err)) from val_err

    try:
        # 4. Validate extension, bounded size guard, and Pillow decode
        content = await read_and_validate_uploaded_image(target_file, route_label="Grad-CAM")

        # 6. Execute Grad-CAM computation in worker thread
        result = await run_in_threadpool(
            gradcam_service.generate_gradcam,
            content,
            target_class=target_class,
            target_index=target_index,
            alpha=alpha or 0.5,
        )

        # 7. Return raw image if requested, otherwise JSON response
        if response_format and response_format.lower() == "image":
            return Response(
                content=result["raw_bytes"],
                media_type="image/jpeg",
                headers={
                    "X-Predicted-Class": result["predicted_class"],
                    "X-Target-Class": result["target_class"],
                    "X-Confidence": str(result["confidence"]),
                },
            )

        # Omit raw_bytes from JSON payload
        result.pop("raw_bytes", None)
        return result

    finally:
        await target_file.close()


@router.post(
    "/explain/shap",
    response_model=SHAPExplanationResponse,
    summary="Temporal Multimodal SHAP Explanation",
    tags=["Explainability"],
)
async def explain_shap(
    file: Optional[UploadFile] = File(None, description="Uploaded paddy leaf image (file field)"),
    image: Optional[UploadFile] = File(None, description="Uploaded paddy leaf image (alias parameter)"),
    field_id: str = Form(..., description="Canonical field identifier (e.g. FIELD_01)"),
    target_class: Optional[str] = Form(None, description="Optional target disease class to explain"),
    target_index: Optional[int] = Form(None, description="Optional target disease class index to explain"),
    nsamples: Optional[int] = Form(None, description="Optional background evaluation sample count (default 100)"),
    seed: Optional[int] = Form(42, description="Optional random seed for deterministic background evaluation (default 42)"),
    current_user: Optional[Farmer] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Computes class-specific SHAP feature attributions for the multimodal cross-attention classifier.
    Explains the temporal Sentinel-2 satellite time-series features (NDVI, NDRE, GNDVI across 10 timesteps)
    conditioned on the uploaded leaf image's deep visual embedding.
    """
    target_file = file or image
    if not target_file:
        logger.warning("SHAP explanation rejected: No image file provided.")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing uploaded image. Please provide a valid paddy leaf image file using 'file' or 'image'.",
        )

    # 2. Field ID parameter validation
    clean_field_id = str(field_id).strip().upper()
    if not clean_field_id:
        logger.warning("SHAP explanation rejected: Empty field_id.")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing required field_id parameter.",
        )

    try:
        # 3. Validate extension, bounded size cap, and Pillow decode
        content = await read_and_validate_uploaded_image(target_file, route_label="SHAP explanation")

        field_record = await FieldRepository(db).get_by_identifier(clean_field_id)
        if field_record and (field_record.farmer_id is not None or field_record.is_user_created):
            if current_user is None or (current_user.role != "admin" and field_record.farmer_id != current_user.id):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied: You do not have permission to explain predictions for another farmer's field.",
                )

        # 5. Compute SHAP explanations in threadpool
        try:
            result = await run_in_threadpool(
                SHAPService.get_instance().explain_multimodal,
                content,
                field_id=clean_field_id,
                target_class=target_class,
                target_index=target_index,
                nsamples=nsamples,
                seed=seed,
            )
            return result
        except ValueError as val_err:
            logger.warning("SHAP explanation validation error: %s", val_err)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(val_err),
            )
        except FieldNotFoundError as fnf_err:
            logger.warning("SHAP explanation field not found: %s", fnf_err)
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=str(fnf_err),
            )
        except SatelliteDataUnavailableError as sdu_err:
            logger.error("SHAP explanation satellite data unavailable: %s", sdu_err)
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=str(sdu_err),
            )
        except ModelUnavailableError as mu_err:
            logger.error("SHAP explanation model unavailable: %s", mu_err)
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=str(mu_err),
            )
        except Exception as exc:
            logger.exception("Unexpected error computing SHAP explanation: %s", exc)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="An internal server error occurred while computing the SHAP explanation.",
            )


    finally:
        await target_file.close()


# =====================================================================
# Market Prices Endpoints (STEP 11F.10)
# =====================================================================

@router.get(
    "/market/prices",
    response_model=MarketPriceListResponse,
    summary="List Agricultural Mandi Market Prices",
    tags=["Market Prices"],
)
async def list_market_prices(
    district: Optional[str] = Query(None, description="Filter by administrative district (case-insensitive)"),
    commodity: Optional[str] = Query(None, description="Filter by commodity name (e.g. 'Paddy (Dhan)')"),
    variety: Optional[str] = Query(None, description="Filter by crop variety (e.g. 'Common', 'BPT 5204')"),
    state: Optional[str] = Query(None, description="Filter by state (e.g. 'Andhra Pradesh')"),
    force_live: bool = Query(False, description="Bypass cache and attempt live upstream retrieval"),
    skip: int = Query(0, ge=0, description="Number of records to skip for pagination"),
    limit: int = Query(50, ge=1, le=200, description="Maximum number of records to return (1-200)"),
    db: AsyncSession = Depends(get_db),
):
    """
    Retrieves official wholesale mandi commodity spot prices with intelligent live/local fallback.
    - If fresh local records exist, returns them immediately (data_source='database_cache').
    - If local records are missing or stale, queries Data.gov.in (if API key is configured).
    - Caches upstream quotes atomically in PostgreSQL.
    - Falls back to available local records if upstream is unavailable (data_source='database_stale').
    - Returns valid empty response if no records match or the table is empty.
    """
    try:
        svc = MarketService.get_instance()
        result = await svc.get_prices_with_fallback(
            session=db,
            state=state,
            district=district,
            commodity=commodity,
            variety=variety,
            skip=skip,
            limit=limit,
            force_live=force_live,
        )
        return MarketPriceListResponse(
            items=[MarketPriceItem.model_validate(r) for r in result["items"]],
            total=result["total"],
            skip=result["skip"],
            limit=result["limit"],
            data_source=result["data_source"],
            is_stale=result["is_stale"],
            freshness_date=result["freshness_date"],
        )
    except Exception as exc:
        logger.error("Error retrieving market prices: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An internal database error occurred while querying market prices.",
        )


@router.get(
    "/market/prices/latest",
    response_model=MarketPriceListResponse,
    summary="Get Latest Agricultural Mandi Prices",
    tags=["Market Prices"],
)
async def get_latest_market_prices(
    district: Optional[str] = Query(None, description="Filter by administrative district"),
    commodity: Optional[str] = Query(None, description="Filter by commodity name"),
    state: Optional[str] = Query(None, description="Filter by state"),
    force_live: bool = Query(False, description="Bypass cache and attempt live upstream retrieval"),
    limit: int = Query(20, ge=1, le=100, description="Number of latest price quotations to return (1-100)"),
    db: AsyncSession = Depends(get_db),
):
    """
    Retrieves the most recent agricultural market spot prices with live/local fallback.
    Useful for dashboard feeds and farmer advisory benchmarks.
    """
    try:
        svc = MarketService.get_instance()
        result = await svc.get_prices_with_fallback(
            session=db,
            state=state,
            district=district,
            commodity=commodity,
            variety=None,
            skip=0,
            limit=limit,
            force_live=force_live,
        )
        return MarketPriceListResponse(
            items=[MarketPriceItem.model_validate(r) for r in result["items"]],
            total=result["total"],
            skip=0,
            limit=limit,
            data_source=result["data_source"],
            is_stale=result["is_stale"],
            freshness_date=result["freshness_date"],
        )
    except Exception as exc:
        logger.error("Error retrieving latest market prices: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An internal database error occurred while querying latest market prices.",
        )


@router.post(
    "/market/sync",
    response_model=MarketSyncResponse,
    summary="Synchronize Live Agricultural Mandi Prices",
    tags=["Market Prices"],
)
async def sync_live_market_prices(
    state: str = Query("Andhra Pradesh", description="Administrative state name"),
    district: Optional[str] = Query(None, description="Optional administrative district filter (e.g. 'Chittoor', 'Nellore')"),
    limit: int = Query(50, ge=1, le=200, description="Maximum number of upstream records to sync (1-200)"),
    offset: int = Query(0, ge=0, description="Offset for upstream records"),
    current_admin: Farmer = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """
    Synchronizes genuine live agricultural mandi spot prices from the official Data.gov.in (Agmarknet) API.
    - Requires DATAGOVIN_API_KEY configured in backend environment.
    - Validates schema, price constraints, and arrival dates.
    - Atomically upserts valid records into PostgreSQL via MarketPriceRepository.
    - Never fabricates synthetic prices if credentials or service is unavailable.
    """
    if not config.MARKET_SERVICE_ENABLED:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Market price synchronization is disabled in configuration.",
        )

    if not config.DATAGOVIN_API_KEY:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Live market synchronization is unavailable: Data.gov.in API key is not configured. Please set DATAGOVIN_API_KEY in the backend environment.",
        )

    market_svc = MarketService.get_instance()
    try:
        sync_result = await run_in_threadpool(
            market_svc.fetch_live_paddy_prices_detailed,
            district=district,
            state=state,
            limit=limit,
            offset=offset,
        )
    except MarketApiKeyMissingError as key_err:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Live market synchronization is unavailable: {key_err.message}",
        )
    except MarketServiceUnavailableError as unavail_err:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Upstream market price provider unavailable: {unavail_err.message}",
        )
    except MarketProviderError as prov_err:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Upstream market price provider error: {prov_err.message}",
        )
    except MarketParsingError as parse_err:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to parse upstream market response: {parse_err.message}",
        )
    except Exception as exc:
        logger.exception("Unexpected error during live market sync: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred during market price synchronization.",
        )

    try:
        repo = MarketPriceRepository(db)
        persisted = await repo.upsert_prices(sync_result["valid_prices"])
        await db.commit()
    except Exception as db_exc:
        await db.rollback()
        logger.error("Failed to persist synced market prices to database: %s", db_exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An internal database error occurred while saving synchronized market prices.",
        )

    return MarketSyncResponse(
        status="success",
        provider="Data.gov.in (Agmarknet)",
        upstream_status_code=sync_result.get("upstream_status_code", 200),
        records_retrieved=sync_result["raw_retrieved"],
        records_accepted=sync_result["records_accepted"],
        records_rejected=sync_result["records_rejected"],
        records_persisted=persisted,
        state=state,
        district=district,
        synced_at=datetime.now(timezone.utc),
        detail=f"Successfully synced {persisted} authentic market price quotations into database.",
    )


# =====================================================================
# Market Price Analytics & Trends Endpoints (STEP 11G.4)
# =====================================================================

@router.get(
    "/market/analytics/summary",
    response_model=MarketSummaryResponse,
    summary="Get Mandi Price Statistical Summary",
    tags=["Market Prices", "Market Analytics"],
)
async def get_market_summary(
    state: Optional[str] = Query(None, description="Administrative state filter (e.g. 'Andhra Pradesh')"),
    district: Optional[str] = Query(None, description="Administrative district filter (e.g. 'Chittoor')"),
    commodity: Optional[str] = Query("Paddy (Dhan)", description="Standardized commodity name"),
    variety: Optional[str] = Query(None, description="Crop variety or cultivar filter"),
    db: AsyncSession = Depends(get_db),
):
    """
    Computes statistical aggregate indicators (average, min, max modal prices,
    transaction range, observation count, and latest quotation date) across genuine
    persisted database records.
    Never fabricates missing data; clearly distinguishes no data from zero.
    """
    try:
        repo = MarketPriceRepository(db)
        data = await repo.get_market_summary(
            state=state,
            district=district,
            commodity=commodity,
            variety=variety,
        )
        return MarketSummaryResponse.model_validate(data)
    except Exception as exc:
        logger.error("Error computing market summary analytics: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An internal database error occurred while computing market summary analytics.",
        )


@router.get(
    "/market/analytics/trends",
    response_model=MarketTrendsResponse,
    summary="Get Mandi Price Historical Trends",
    tags=["Market Prices", "Market Analytics"],
)
async def get_market_trends(
    days: int = Query(7, ge=1, le=90, description="Analysis historical window in days (1-90, default 7)"),
    state: Optional[str] = Query(None, description="Administrative state filter"),
    district: Optional[str] = Query(None, description="Administrative district filter"),
    commodity: Optional[str] = Query("Paddy (Dhan)", description="Standardized commodity name"),
    variety: Optional[str] = Query(None, description="Crop variety filter"),
    db: AsyncSession = Depends(get_db),
):
    """
    Calculates historical daily price points and net trend trajectory over the requested window.
    Strictly returns trend_direction='insufficient_data' if fewer than 2 distinct observation dates exist.
    Never fabricates synthetic price points.
    """
    try:
        repo = MarketPriceRepository(db)
        data = await repo.get_daily_trends(
            days=days,
            state=state,
            district=district,
            commodity=commodity,
            variety=variety,
        )
        return MarketTrendsResponse.model_validate(data)
    except Exception as exc:
        logger.error("Error computing market trends: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An internal database error occurred while computing market trends.",
        )


@router.get(
    "/market/analytics/districts",
    response_model=DistrictAnalyticsResponse,
    summary="Get District-Level Mandi Price Benchmarks",
    tags=["Market Prices", "Market Analytics"],
)
async def get_district_analytics(
    days: int = Query(30, ge=1, le=90, description="Analysis time window in days (1-90, default 30)"),
    state: Optional[str] = Query("Andhra Pradesh", description="Administrative state name"),
    commodity: Optional[str] = Query("Paddy (Dhan)", description="Standardized commodity name"),
    variety: Optional[str] = Query(None, description="Crop variety filter"),
    db: AsyncSession = Depends(get_db),
):
    """
    Aggregates district-level modal prices and calculates differentials against state averages.
    Ranks districts from highest to lowest price and computes the regional price spread.
    """
    try:
        repo = MarketPriceRepository(db)
        data = await repo.get_district_benchmarks(
            days=days,
            state=state,
            commodity=commodity,
            variety=variety,
        )
        return DistrictAnalyticsResponse.model_validate(data)
    except Exception as exc:
        logger.error("Error computing district benchmarks: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An internal database error occurred while computing district benchmarks.",
        )


@router.get(
    "/market/analytics/varieties",
    response_model=VarietyAnalyticsResponse,
    summary="Get Variety-Level Mandi Price Benchmarks",
    tags=["Market Prices", "Market Analytics"],
)
async def get_variety_analytics(
    days: int = Query(30, ge=1, le=90, description="Analysis time window in days (1-90, default 30)"),
    state: Optional[str] = Query("Andhra Pradesh", description="Administrative state name"),
    district: Optional[str] = Query(None, description="Administrative district filter"),
    commodity: Optional[str] = Query("Paddy (Dhan)", description="Standardized commodity name"),
    db: AsyncSession = Depends(get_db),
):
    """
    Aggregates cultivar/variety modal prices and identifies premium and standard benchmark varieties.
    Rankings are ordered by average modal price descending.
    """
    try:
        repo = MarketPriceRepository(db)
        data = await repo.get_variety_benchmarks(
            days=days,
            state=state,
            district=district,
            commodity=commodity,
        )
        return VarietyAnalyticsResponse.model_validate(data)
    except Exception as exc:
        logger.error("Error computing variety benchmarks: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An internal database error occurred while computing variety benchmarks.",
        )


# =====================================================================
# Buyers & Millers Endpoints (STEP 11F.10)
# =====================================================================

@router.get(
    "/buyers",
    response_model=BuyerListResponse,
    summary="List Verified Grain Buyers and Millers",
    tags=["Buyers"],
)
async def list_buyers(
    district: Optional[str] = Query(None, description="Filter by district (case-insensitive)"),
    buyer_type: Optional[str] = Query(None, description="Filter by buyer category: 'mill', 'fpo', 'government_agency', 'wholesaler', 'trader'"),
    state: Optional[str] = Query(None, description="Filter by state (case-insensitive)"),
    verification_status: Optional[str] = Query(None, description="Filter by status: 'verified', 'pending', 'unverified'"),
    skip: int = Query(0, ge=0, description="Number of records to skip for pagination"),
    limit: int = Query(50, ge=1, le=200, description="Maximum number of records to return (1-200)"),
    db: AsyncSession = Depends(get_db),
):
    """
    Retrieves verified wholesale grain buyers, custom milling rice (CMR) millers,
    Farmer Producer Organizations (FPOs), and government procurement agencies.
    Results are deterministically ordered by business name ascending and ID ascending.
    Returns valid empty response if no records match or the table is empty.
    """
    try:
        repo = BuyerRepository(db)
        records, total = await repo.list_buyers(
            district=district,
            buyer_type=buyer_type,
            state=state,
            verification_status=verification_status,
            skip=skip,
            limit=limit,
        )
        return BuyerListResponse(
            items=[BuyerItem.model_validate(r) for r in records],
            total=total,
            skip=skip,
            limit=limit,
        )
    except Exception as exc:
        logger.error("Error retrieving buyers: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An internal database error occurred while querying buyers directory.",
        )


@router.get(
    "/buyers/nearby",
    response_model=BuyerNearbyResponse,
    summary="Find Nearest Grain Buyers by GPS Coordinates",
    tags=["Buyers"],
)
async def list_nearby_buyers(
    lat: float = Query(..., ge=-90.0, le=90.0, description="Farmer latitude coordinate in WGS84 decimal degrees (-90 to +90)"),
    lon: float = Query(..., ge=-180.0, le=180.0, description="Farmer longitude coordinate in WGS84 decimal degrees (-180 to +180)"),
    radius_km: Optional[float] = Query(None, gt=0.0, le=500.0, description="Optional maximum search radius in kilometers (positive, max 500km)"),
    district: Optional[str] = Query(None, description="Filter by district (case-insensitive)"),
    buyer_type: Optional[str] = Query(None, description="Filter by buyer category: 'mill', 'fpo', 'government_agency', 'wholesaler', 'trader'"),
    state: Optional[str] = Query(None, description="Filter by state (case-insensitive)"),
    verification_status: Optional[str] = Query(None, description="Filter by status: 'verified', 'pending', 'unverified'"),
    skip: int = Query(0, ge=0, description="Number of records to skip for pagination"),
    limit: int = Query(50, ge=1, le=200, description="Maximum number of records to return (1-200)"),
    db: AsyncSession = Depends(get_db),
):
    """
    Ranks verified grain buyers, rice mills, and procurement agencies by straight-line geographical
    distance (great-circle Haversine formula) from the provided farmer GPS coordinates.
    Only active buyers with verified non-null coordinates are included in proximity ranking.
    Buyers without coordinates are excluded.
    Results are deterministically ordered by distance ascending, then business name, then buyer ID.
    """
    try:
        repo = BuyerRepository(db)
        scored_records, total = await repo.list_nearby_buyers(
            farmer_lat=lat,
            farmer_lon=lon,
            radius_km=radius_km,
            district=district,
            buyer_type=buyer_type,
            state=state,
            verification_status=verification_status,
            skip=skip,
            limit=limit,
        )

        nearby_items = []
        for buyer, dist in scored_records:
            item_dict = BuyerItem.model_validate(buyer).model_dump()
            item_dict["distance_km"] = dist
            nearby_items.append(BuyerNearbyItem(**item_dict))

        return BuyerNearbyResponse(
            items=nearby_items,
            total=total,
            skip=skip,
            limit=limit,
            farmer_latitude=lat,
            farmer_longitude=lon,
            search_radius_km=radius_km,
        )
    except Exception as exc:
        logger.error("Error retrieving nearby buyers: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An internal database error occurred while calculating nearby buyers.",
        )


@router.get(
    "/buyers/{buyer_id}",
    response_model=BuyerItem,
    summary="Get Specific Buyer Details",
    tags=["Buyers"],
)
async def get_buyer_by_id(
    buyer_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
):
    """
    Retrieves verified profile details for a specific agricultural buyer or miller by UUID.
    Returns HTTP 404 if the buyer is not found in the directory.
    Returns HTTP 422 if an invalid UUID format is provided.
    """
    try:
        repo = BuyerRepository(db)
        buyer = await repo.get_by_id(buyer_id)
        if not buyer or not buyer.is_active:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Buyer '{buyer_id}' was not found in the directory.",
            )
        return BuyerItem.model_validate(buyer)
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Error retrieving buyer '%s': %s", buyer_id, exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An internal database error occurred while retrieving buyer profile.",
        )


_last_buyer_sms_dispatch: Dict[uuid.UUID, float] = {}


@router.post(
    "/buyers/{buyer_id}/send-sms",
    response_model=BuyerSendSMSResponse,
    summary="Dispatch Buyer Procurement Details via SMS to Authenticated Farmer",
    tags=["Buyers"],
)
async def send_buyer_details_sms(
    buyer_id: str,
    payload: Optional[BuyerSendSMSRequest] = None,
    current_user: Farmer = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Sends an authentic SMS notification with verified buyer procurement details
    strictly to the authenticated farmer's verified mobile number.
    
    Guarantees:
    - Never accepts destination mobile from client input.
    - Validates strict E.164 phone identity of the authenticated farmer.
    - Rejects unverified, dummy, or missing mobile numbers.
    - Rate-limits repeat requests to avoid accidental duplicate dispatches.
    - Uses configured SMS gateway (TextBee) and reports authentic delivery errors.
    - Masks phone numbers in all log outputs.
    """
    if not current_user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required to receive buyer details via SMS.",
        )

    # 1. Verify farmer has a valid, non-dummy E.164 mobile number
    farmer_mobile = current_user.normalized_mobile or current_user.mobile_number
    if not farmer_mobile or not is_valid_e164_phone(farmer_mobile):
        logger.warning(
            "Buyer SMS rejected: Farmer '%s' (ID: %s) has no verified E.164 mobile.",
            current_user.username,
            current_user.id,
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No verified mobile number registered for your farmer account. Please update your profile.",
        )

    # 2. Rate-limiting check to prevent accidental repeated submissions
    now = time.time()
    last_sent = _last_buyer_sms_dispatch.get(current_user.id, 0.0)
    if (now - last_sent) < 15.0:
        remaining = int(15.0 - (now - last_sent))
        logger.info(
            "Buyer SMS rate-limited for farmer '%s' (cooldown: %ds remaining)",
            current_user.username,
            remaining,
        )
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Please wait {remaining} seconds before requesting another SMS.",
        )

    # 3. Resolve buyer details
    buyer_name = None
    buyer_type = None
    district = None
    address = None
    min_lot = None
    rate = None

    try:
        buyer_uuid = uuid.UUID(buyer_id)
        repo = BuyerRepository(db)
        buyer_record = await repo.get_by_id(buyer_uuid)
        if buyer_record and buyer_record.is_active:
            buyer_name = buyer_record.business_name
            buyer_type = buyer_record.buyer_type
            district = buyer_record.district
            address = buyer_record.address_summary or f"{district}, Andhra Pradesh"
            if buyer_record.min_procurement_quintals:
                min_lot = f"{buyer_record.min_procurement_quintals} Quintals"
    except (ValueError, TypeError):
        pass

    if not buyer_name:
        if payload and payload.business_name:
            buyer_name = payload.business_name
            buyer_type = payload.buyer_type or "Procurement Center"
            district = payload.district or "Andhra Pradesh"
            address = payload.address_summary or f"{district}, Andhra Pradesh"
            if payload.min_lot:
                min_lot = payload.min_lot
        else:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Buyer '{buyer_id}' was not found in the directory.",
            )

    if payload and payload.rate:
        rate = payload.rate
    if payload and payload.min_lot and not min_lot:
        min_lot = payload.min_lot

    # 4. Format SMS message according to specification:
    # 1. Buyer/company name
    # 2. Buyer type
    # 3. District and location
    # 4. Full procurement center address
    # 5. Procurement rate, if available
    # 6. Minimum lot size, if available
    type_display_map = {
        "mill": "Rice Mill & Processing",
        "fpo": "Farmer Producer Org (FPO)",
        "government_agency": "Govt Procurement (MSP)",
        "wholesaler": "Wholesale Merchant",
        "trader": "Commodity Trader",
    }
    type_str = type_display_map.get(str(buyer_type).lower(), str(buyer_type).title())

    lines = [
        "🌾 PADDY FARMING ASSISTANT",
        f"Buyer: {buyer_name}",
        f"Type: {type_str}",
        f"District: {district}",
        f"Address: {address}",
    ]
    if rate:
        lines.append(f"Rate: {rate}")
    if min_lot:
        lines.append(f"Min Lot: {min_lot}")
    lines.append("\nCoordinate procurement via local APMC Mandi.")
    sms_message = "\n".join(lines)
    sms_lang = normalize_sms_language(payload.language if payload else "en")
    if sms_lang != "en":
        sms_message = await sms_service.translate_sms_text(sms_message, sms_lang)

    # 5. Check provider configuration and dispatch
    sms_service.reload_config()
    provider_name = sms_service.get_active_provider_name()
    if provider_name == "none" or (not sms_service.textbee_api_key and provider_name not in ("msg91", "generic")):
        logger.error("Buyer SMS blocked: No valid SMS provider credentials configured.")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="SMS service is not configured on the server. Please check environment variables.",
        )

    masked_mobile = mask_phone_number(farmer_mobile)
    logger.info(
        "Dispatching buyer SMS (%s) for farmer '%s' to %s via provider '%s'...",
        sms_lang,
        current_user.username,
        masked_mobile,
        provider_name,
    )

    if provider_name == "textbee" or sms_service.textbee_api_key:
        result = await asyncio.to_thread(sms_service.send_textbee_sms, farmer_mobile, sms_message)
    elif provider_name == "generic":
        result = await asyncio.to_thread(sms_service._send_via_generic, farmer_mobile, sms_message, "")
    else:
        result = await asyncio.to_thread(sms_service.send_textbee_sms, farmer_mobile, sms_message)

    if not result.success:
        logger.error(
            "Buyer SMS dispatch failed for farmer '%s' (%s): %s",
            current_user.username,
            masked_mobile,
            result.detail,
        )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"SMS delivery failed ({result.detail or 'Gateway unreachable'}).",
        )

    # Mark rate-limit timestamp on successful dispatch
    _last_buyer_sms_dispatch[current_user.id] = now
    logger.info(
        "Buyer SMS (%s) successfully dispatched for farmer '%s' to %s (ID: %s)",
        sms_lang,
        current_user.username,
        masked_mobile,
        result.message_id,
    )

    lang_label = SMS_LANGUAGE_LABELS.get(sms_lang, "English")
    return BuyerSendSMSResponse(
        success=True,
        message=f"Procurement details sent in {lang_label} to your registered mobile ({masked_mobile}).",
        recipient_mobile_masked=masked_mobile,
        message_id=result.message_id,
    )


@router.post(
    "/api/v1/buyers/{buyer_id}/send-sms",
    response_model=BuyerSendSMSResponse,
    include_in_schema=False,
)
async def send_buyer_details_sms_v1_alias(
    buyer_id: str,
    payload: Optional[BuyerSendSMSRequest] = None,
    current_user: Farmer = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await send_buyer_details_sms(buyer_id, payload, current_user, db)

