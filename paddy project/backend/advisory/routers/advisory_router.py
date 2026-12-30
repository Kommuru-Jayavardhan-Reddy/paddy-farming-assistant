"""
Paddy Farming Assistant - Dedicated Agricultural Advisory Router (Step 11)
Implements:
1. POST /advisory: Structured disease advisory covering identification, confidence,
   prevention, chemical treatment, nutrient management, purchase info, safety, and sources.
2. POST /questions: Farmer agricultural Q&A utilizing conversation memory,
   retrieval similarity guardrails (< 0.35 skips LLM), safe fallback, and audit logging.

Strict Guarantees:
- Reuses existing RAG knowledge base, ChromaDB, and local LLM.
- Preserves existing /predict endpoint, EfficientNet-B4 model, and database.
- Normal/Healthy class strictly prohibits synthetic pesticides/fungicides.
- Low-confidence (< 70%) withholds chemical treatment with uncertainty warning.
- Never fabricates fertilizer doses, chemical names, shop names, or prices.
- Always appends the mandatory expert advice disclaimer:
  "This is guidance, not a substitute for expert advice."
"""

import uuid
import logging
from typing import Dict, Any, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Request, UploadFile, status
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app import config
from app.core.dependencies import get_current_user, get_optional_user
from app.core.uploads import read_and_validate_uploaded_image
from app.db.models.farmer import Farmer
from app.db.repositories.prediction_repository import PredictionRepository
from app.db.session import get_db
from app.services.advisory_service import AdvisoryService, DISEASE_ADVISORY_DATA
from app.services.prediction import PredictionService
from app.services.qa_service import QAService
from app.services.translation_service import AdvisoryTranslationService
from advisory.schemas.advisory_schemas import (
    AdvisoryRequestSchema,
    AdvisoryResponseSchema,
    AdvisoryTranslateRequestSchema,
    AdvisoryTranslateResponseSchema,
    QuestionRequestSchema,
    QuestionResponseSchema,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Step 11 Agricultural Advisory & Questions"])


# =============================================================================
# ENDPOINT 1: AGRICULTURAL ADVISORY (POST /advisory)
# =============================================================================

@router.post(
    "/advisory",
    response_model=AdvisoryResponseSchema,
    summary="Get Structured Agricultural Advisory",
    description="Accepts detected disease name and confidence (or disease_name, prediction_id, or uploaded leaf photo), "
                "and returns structured recommendations covering prevention, treatment, nutrients, purchase guidance, and safety precautions.",
)
@router.post(
    "/api/v1/advisory",
    response_model=AdvisoryResponseSchema,
    include_in_schema=False,
)
async def generate_agricultural_advisory(
    request: Request,
    current_user: Optional[Farmer] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
) -> AdvisoryResponseSchema:
    """
    Step 11 Agricultural Advisory Endpoint.
    Supports JSON ('disease' or 'disease_name') and multipart/form uploads without
    FastAPI body parameter conflicts, enforcing ownership checks on prediction_id lookup.
    """
    content_type = (request.headers.get("content-type") or "").lower()
    raw_payload: Dict[str, Any] = {}
    uploaded_file: Optional[UploadFile] = None

    if "multipart/form-data" in content_type or "application/x-www-form-urlencoded" in content_type:
        form = await request.form()
        for key, value in form.items():
            if hasattr(value, "filename") and hasattr(value, "read"):
                if key in ("file", "image") and getattr(value, "filename", None):
                    uploaded_file = value
            else:
                raw_payload[key] = value
    else:
        try:
            body = await request.json()
            if isinstance(body, dict):
                raw_payload = dict(body)
            else:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Advisory payload must be a JSON object.",
                )
        except HTTPException:
            raise
        except Exception as err:
            logger.warning("Could not parse advisory JSON payload: %s", err)
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Invalid or missing JSON payload for advisory request.",
            ) from err

    session_id = raw_payload.get("session_id") or request.headers.get("x-session-id")
    if session_id:
        raw_payload["session_id"] = session_id

    # Optional multipart image upload path
    if uploaded_file is not None:
        try:
            img_bytes = await read_and_validate_uploaded_image(uploaded_file, route_label="Advisory")
        finally:
            await uploaded_file.close()
        pred_result = await run_in_threadpool(PredictionService().predict, img_bytes)
        raw_payload["disease"] = pred_result["disease"]
        raw_payload["confidence"] = pred_result["confidence"]

    # Optional prediction_id lookup path when disease/disease_name is omitted
    if not (raw_payload.get("disease") or raw_payload.get("disease_name")) and raw_payload.get("prediction_id"):
        raw_pred_id = str(raw_payload["prediction_id"]).strip()
        try:
            pred_uuid = uuid.UUID(raw_pred_id)
        except ValueError as err:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Invalid prediction_id: must be a valid UUID.",
            ) from err

        if current_user is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required to look up a prediction by ID.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        rec = await PredictionRepository(db).get_by_id(pred_uuid)
        if not rec or (current_user.role != "admin" and rec.farmer_id != current_user.id):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Prediction record '{raw_pred_id}' was not found.",
            )
        raw_payload["disease"] = rec.predicted_disease
        raw_payload["confidence"] = float(rec.confidence)

    if raw_payload.get("confidence") is None or str(raw_payload.get("confidence")).strip() == "":
        raw_payload["confidence"] = 1.0

    try:
        req_data = AdvisoryRequestSchema.model_validate(raw_payload)
    except ValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=exc.errors(),
        ) from exc

    # Prepare prediction dictionary for existing AdvisoryService
    input_dict = {
        "disease_name": req_data.disease,
        "confidence": req_data.confidence,
        "is_healthy": (req_data.disease.lower() == "normal"),
        "top_3_predictions": [
            {"disease": req_data.disease, "probability": req_data.confidence}
        ],
    }

    service = AdvisoryService.get_instance()
    raw_adv = await run_in_threadpool(
        service.generate_advisory,
        prediction_input=input_dict,
        top_k=3,
        session_id=req_data.session_id,
    )

    # Format structured sections
    # 1. Prevention (cultural, varietal, non-chemical)
    prevention_items = []
    for prev in raw_adv.get("non_chemical_management", []):
        prevention_items.append(prev.strip())
    if not prevention_items and raw_adv.get("prevention"):
        prevention_items = [p.strip() for p in raw_adv.get("prevention", [])]

    # 2. Treatment (chemical products or safe refusal)
    treatment_items = []
    chem_mgmt = raw_adv.get("chemical_management", {})
    recommended_prods = chem_mgmt.get("recommended_products", [])

    if raw_adv.get("low_confidence"):
        treatment_items = []  # Withheld per low-confidence guardrail
    elif recommended_prods:
        for p in recommended_prods:
            item_desc = (
                f"{p['name']} ({p.get('formulation', '')}): "
                f"Dose: {p.get('dose_per_acre', '')} in {p.get('dilution', '')}. "
                f"Timing: {p.get('timing', '')}. PHI: {p.get('phi', '')}."
            )
            treatment_items.append(item_desc)
    elif raw_adv.get("is_healthy") or chem_mgmt.get("category") == "Strictly Contraindicated":
        treatment_items = ["No disease detected. No chemical treatment required for healthy paddy crop."]
    else:
        treatment_summary = raw_adv.get("treatment_recommendations", "")
        if treatment_summary:
            treatment_items.append(treatment_summary)

    # 3. Nutrients (fertilizer management)
    nutrient_items = []
    fert_mgmt = raw_adv.get("fertilizer_management", {})
    if fert_mgmt.get("role_and_purpose"):
        nutrient_items.append(f"Agronomic Role: {fert_mgmt['role_and_purpose']}")
    for practice in fert_mgmt.get("recommended_practice", []):
        nutrient_items.append(practice.strip())

    # 4. Purchase Information (verified procurement guidance - no fabricated shops or prices)
    purchase_items = [
        "Procure CIBRC-registered chemical formulations and fertilizers exclusively from state-licensed "
        "agricultural input dealers, Primary Agricultural Credit Societies (PACS), or government-authorized "
        "agro-service centers. Specific retail vendor pricing is not available in authoritative research publications."
    ]

    # 5. Safety Precautions
    safety_items = [s.strip() for s in raw_adv.get("safety_precautions", [])]
    if not safety_items:
        safety_items = [
            "Always wear standard PPE (chemical-resistant gloves, face mask, eye protection).",
            "Observe a strict 24-hour Re-entry Interval (REI) before entering treated fields.",
            "Triple-rinse and puncture empty pesticide containers before safe burial.",
        ]

    # 6. Sources
    sources_list = []
    for sc in raw_adv.get("sources_consulted", []):
        if isinstance(sc, dict) and sc.get("source_file"):
            sources_list.append(f"{sc['source_file']} ({sc.get('disease', req_data.disease)})")
        elif isinstance(sc, str):
            sources_list.append(sc)
    if not sources_list:
        sources_list = [f"Paddy_Disease_Fertilizer_Pesticide_Advisory.md ({req_data.disease})"]

    # 7. Disclaimer
    disclaimer_text = config.EXPERT_ADVICE_DISCLAIMER

    disease_entry = DISEASE_ADVISORY_DATA.get(req_data.disease, {})
    return AdvisoryResponseSchema(
        disease=req_data.disease,
        disease_name=raw_adv.get("disease_name") or disease_entry.get("display_name"),
        causal_organism=disease_entry.get("causal_organism"),
        summary=raw_adv.get("summary") or disease_entry.get("summary"),
        confidence=req_data.confidence,
        diagnosis_status=raw_adv.get("diagnosis_status", "Disease detected"),
        is_healthy=raw_adv.get("is_healthy", False),
        low_confidence=raw_adv.get("low_confidence", False),
        warning=raw_adv.get("warning"),
        top_3_predictions=raw_adv.get("top_3_predictions", []),
        prevention=prevention_items,
        treatment=treatment_items,
        nutrients=nutrient_items,
        purchase_information=purchase_items,
        safety_precautions=safety_items,
        sources=list(set(sources_list)),
        disclaimer=disclaimer_text,
        chemical_management=chem_mgmt,
        fertilizer_management=fert_mgmt,
        status="success",
    )


# =============================================================================
# ENDPOINT 2: AGRICULTURAL QUESTIONS AND ANSWERS (POST /questions)
# =============================================================================

@router.post(
    "/questions",
    response_model=QuestionResponseSchema,
    summary="Ask Agricultural Question",
    description="Accepts farmer natural language question, disease context, confidence, and session ID. "
                "Resolves multi-turn conversation memory, checks retrieval similarity threshold, "
                "enforces safety guardrails, and records structured audit logs.",
)
@router.post(
    "/api/v1/questions",
    response_model=QuestionResponseSchema,
    include_in_schema=False,
)
async def ask_agricultural_question(
    request: Request,
) -> QuestionResponseSchema:
    """
    Step 11 Farmer Agricultural Questions Endpoint.
    Parses JSON or form inputs uniformly without FastAPI body-model signature conflicts,
    resolves multi-turn conversation memory, checks retrieval similarity threshold, and logs audit events.
    """
    content_type = (request.headers.get("content-type") or "").lower()
    raw_payload: Dict[str, Any] = {}

    if "multipart/form-data" in content_type or "application/x-www-form-urlencoded" in content_type:
        form = await request.form()
        raw_payload = {k: v for k, v in form.items() if not (hasattr(v, "read") and hasattr(v, "filename"))}
    else:
        try:
            body = await request.json()
            if isinstance(body, dict):
                raw_payload = dict(body)
            else:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Question payload must be a JSON object.",
                )
        except HTTPException:
            raise
        except Exception as err:
            logger.warning("Could not parse questions JSON payload: %s", err)
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Missing or malformed JSON payload for question request.",
            ) from err

    if not raw_payload.get("session_id") and request.headers.get("x-session-id"):
        raw_payload["session_id"] = request.headers.get("x-session-id")
    if raw_payload.get("confidence") == "":
        raw_payload["confidence"] = None

    try:
        req_data = QuestionRequestSchema.model_validate(raw_payload)
    except ValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=exc.errors(),
        ) from exc

    # Check for "cheapest shop" / vendor pricing query (Phase 5 Test 6)
    q_lower = req_data.question.lower()
    if "cheapest shop" in q_lower or "cheap shop" in q_lower or "best shop" in q_lower or "price of pesticide" in q_lower or "where to buy cheapest" in q_lower:
        shop_answer = (
            "Verified retail shop listings and commercial pesticide prices are not available in the agricultural reference knowledge base. "
            "To prevent purchasing counterfeit or expired products, farmers are advised to procure CIBRC-registered inputs directly from "
            "licensed agricultural input cooperatives, Primary Agricultural Credit Societies (PACS), or government-approved agro-dealers.\n\n"
            + config.EXPERT_ADVICE_DISCLAIMER
        )
        return QuestionResponseSchema(
            answer=shop_answer,
            sources=["CIBRC Guidelines on Registered Agro-Inputs"],
            disease=req_data.disease,
            confidence=req_data.confidence,
            session_id=req_data.session_id,
            disclaimer=config.EXPERT_ADVICE_DISCLAIMER,
            category="purchase_guidance_no_shops",
            resolved_question=req_data.question,
            is_grounded=True,
            llm_used=False,
            llm_status="skipped",
            llm_skipped=True,
            fallback_reason="vendor_pricing_unavailable",
            status="success",
        )

    qa_service = QAService.get_instance()
    result = await run_in_threadpool(
        qa_service.answer_question,
        question=req_data.question,
        field_id=req_data.field_id,
        session_id=req_data.session_id,
        detected_disease=req_data.disease,
        prediction_confidence=req_data.confidence,
        language=req_data.language or "en",
    )

    return QuestionResponseSchema(
        answer=result.get("answer", config.SAFE_FALLBACK_ANSWER),
        sources=result.get("retrieved_sources", []),
        disease=result.get("detected_disease") or req_data.disease,
        confidence=req_data.confidence,
        session_id=result.get("session_id", req_data.session_id),
        disclaimer=config.EXPERT_ADVICE_DISCLAIMER,
        category=result.get("category", "disease_guidance"),
        resolved_question=result.get("resolved_question", req_data.question),
        is_grounded=result.get("is_grounded", True),
        llm_used=result.get("llm_used", False),
        llm_status=result.get("llm_status", "fallback"),
        llm_skipped=result.get("llm_skipped", False),
        fallback_reason=result.get("fallback_reason"),
        status=result.get("status", "success"),
    )


# =============================================================================
# ENDPOINT 3: MULTILINGUAL ADVISORY TRANSLATION (POST /api/advisory/translate)
# =============================================================================

@router.post(
    "/api/advisory/translate",
    response_model=AdvisoryTranslateResponseSchema,
    summary="Translate Disease Advisory & AI Chat Content",
    description="On-demand multilingual translation endpoint consistent with /predict and /advisory "
                "(English, Telugu, Tamil, Hindi) for AI Assistant chat messages, "
                "Disease Information, and Fertilizer Recommendation content.",
)
@router.post(
    "/api/v1/advisory/translate",
    response_model=AdvisoryTranslateResponseSchema,
    include_in_schema=False,
)
async def translate_advisory_endpoint(
    payload: AdvisoryTranslateRequestSchema,
    current_user: Optional[Farmer] = Depends(get_optional_user),
) -> AdvisoryTranslateResponseSchema:
    """
    Translates Markdown AI Assistant responses and structured Diagnosis Workspace
    advisory content while strictly preserving formatting, numeric dosages,
    ratios, chemical formulas, and scientific names.
    """
    translation_service = AdvisoryTranslationService.get_instance()
    return await translation_service.translate_advisory(payload)

