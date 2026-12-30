"""
Paddy Farming Assistant - Step 11 Advisory & Question Schemas
Implements strict Pydantic v2 validation for:
- Supported 13 disease categories
- Confidence normalization (0.0 to 1.0)
- Separate structured sections (Prevention, Treatment, Nutrients, Purchase, Safety, Sources, Disclaimer)
- Safe fallback and knowledge record validation
"""

import uuid
from typing import Dict, Any, List, Optional, Union
from pydantic import AliasChoices, BaseModel, Field, field_validator, model_validator

from app.services.knowledge_base import normalize_disease_name

# Canonical 13 supported disease categories
SUPPORTED_DISEASE_KEYS = {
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
}

SUPPORTED_TRANSLATION_LANGUAGES = ("en", "te", "ta", "hi")
TRANSLATION_LANGUAGE_LABELS = {
    "en": "English",
    "te": "తెలుగు",
    "ta": "தமிழ்",
    "hi": "हिन्दी",
}


# =========================================================================
# 1. ADVISORY REQUEST & RESPONSE SCHEMAS (POST /advisory)
# =========================================================================

class AdvisoryRequestSchema(BaseModel):
    """
    Step 11 Pydantic Request for Agricultural Advisory.
    Validates disease category and confidence.
    """
    disease: str = Field(
        ...,
        validation_alias=AliasChoices("disease", "disease_name"),
        description="Detected paddy disease name (e.g. blast, bacterial_leaf_blight, normal)",
    )
    confidence: float = Field(1.0, description="Prediction confidence between 0.0 and 1.0 (or percentage 0 to 100)")
    crop_stage: Optional[str] = Field(None, description="Current growth stage (e.g. active tillering, panicle initiation)")
    location: Optional[str] = Field(None, description="Field location or agro-climatic region")
    session_id: Optional[str] = Field(None, description="Optional session tracking identifier")
    prediction_id: Optional[str] = Field(None, description="Optional UUID of existing prediction record")

    @field_validator("disease", mode="before")
    @classmethod
    def validate_disease_name(cls, v: Any) -> str:
        if not v or not str(v).strip():
            raise ValueError("Disease name cannot be empty.")
        normalized = normalize_disease_name(str(v).strip())
        if normalized not in SUPPORTED_DISEASE_KEYS:
            raise ValueError(
                f"Invalid disease category '{v}'. Must be one of the 13 supported categories: "
                f"{sorted(SUPPORTED_DISEASE_KEYS)}"
            )
        return normalized

    @field_validator("confidence", mode="before")
    @classmethod
    def validate_confidence_value(cls, v: Any) -> float:
        try:
            val = float(v)
        except (ValueError, TypeError):
            raise ValueError("Confidence must be a numeric value.")

        if val < 0.0 or val > 100.0:
            raise ValueError(f"Confidence value {val} out of bounds. Must be between 0.0 and 1.0 (or 0 to 100).")

        # Normalize percentage values (e.g. 95.0 -> 0.95)
        if val > 1.0:
            val = val / 100.0

        return round(val, 4)

    @field_validator("session_id", mode="before")
    @classmethod
    def default_session_id(cls, v: Any) -> str:
        if not v or not str(v).strip():
            return f"session_{uuid.uuid4().hex[:12]}"
        return str(v).strip()


class AdvisoryResponseSchema(BaseModel):
    """
    Step 11 Structured Response for Agricultural Advisory.
    Guarantees strict separation of prevention, treatment, nutrients, safety, sources, and disclaimer.
    """
    disease: str = Field(..., description="Normalized canonical disease name")
    disease_name: Optional[str] = Field(None, description="Human-readable display disease name")
    causal_organism: Optional[str] = Field(None, description="Scientific pathogen/causal organism name")
    summary: Optional[str] = Field(None, description="Verified disease summary & symptoms description")
    confidence: float = Field(..., description="Prediction confidence (0.0 to 1.0)")
    diagnosis_status: Optional[str] = Field("Disease detected", description="Status of the diagnosis")
    is_healthy: bool = Field(False, description="True if no disease detected (normal class)")
    low_confidence: bool = Field(False, description="True if confidence is below 70% threshold")
    warning: Optional[str] = Field(None, description="Uncertainty warning if confidence < 70%")
    top_3_predictions: Optional[List[Dict[str, Any]]] = Field(default_factory=list, description="Alternative diagnoses")
    prevention: List[str] = Field(default_factory=list, description="Cultural, varietal, and non-chemical preventive measures")
    treatment: List[Union[str, Dict[str, Any]]] = Field(default_factory=list, description="CIBRC-registered chemical or curative treatment formulations")
    nutrients: List[str] = Field(default_factory=list, description="Fertilizer and nutrient management practices")
    purchase_information: List[str] = Field(default_factory=list, description="Verified procurement and dealer information")
    safety_precautions: List[str] = Field(default_factory=list, description="PPE, REI, and environmental precautions")
    sources: List[str] = Field(default_factory=list, description="Citations to authoritative agricultural source records")
    disclaimer: str = Field("This is guidance, not a substitute for expert advice.", description="Mandatory expert advice disclaimer")
    chemical_management: Optional[Dict[str, Any]] = None
    fertilizer_management: Optional[Dict[str, Any]] = None
    status: Optional[str] = "success"


# =========================================================================
# 2. QUESTIONS REQUEST & RESPONSE SCHEMAS (POST /questions)
# =========================================================================

class QuestionRequestSchema(BaseModel):
    """
    Step 11 Pydantic Request for Agricultural Questions.
    Validates disease context, confidence, question text, and session ID.
    """
    question: str = Field(..., description="Farmer's natural language agricultural question")
    disease: Optional[str] = Field(
        None,
        validation_alias=AliasChoices("disease", "detected_disease"),
        description="Optional detected disease context",
    )
    confidence: Optional[float] = Field(None, description="Optional prediction confidence (0.0 to 1.0)")
    session_id: Optional[str] = Field(None, description="Conversation session identifier for multi-turn memory")
    crop_stage: Optional[str] = Field(None, description="Optional crop growth stage")
    field_id: Optional[str] = Field(None, description="Optional associated field ID")
    language: Optional[str] = Field("en", description="Preferred response language ('en')")

    @field_validator("question", mode="before")
    @classmethod
    def validate_question_text(cls, v: Any) -> str:
        if not v or not str(v).strip():
            raise ValueError("Question text cannot be empty. Please ask an agricultural question.")
        return str(v).strip()

    @field_validator("disease", mode="before")
    @classmethod
    def validate_disease_if_present(cls, v: Any) -> Optional[str]:
        if not v or not str(v).strip():
            return None
        normalized = normalize_disease_name(str(v).strip())
        if normalized not in SUPPORTED_DISEASE_KEYS and normalized != "unknown":
            raise ValueError(
                f"Invalid disease category '{v}'. Must be one of: {sorted(SUPPORTED_DISEASE_KEYS)}"
            )
        return normalized

    @field_validator("confidence", mode="before")
    @classmethod
    def validate_confidence_if_present(cls, v: Any) -> Optional[float]:
        if v is None:
            return None
        try:
            val = float(v)
        except (ValueError, TypeError):
            raise ValueError("Confidence must be a numeric value.")

        if val < 0.0 or val > 100.0:
            raise ValueError(f"Confidence value {val} out of bounds.")
        if val > 1.0:
            val = val / 100.0
        return round(val, 4)

    @field_validator("session_id", mode="before")
    @classmethod
    def default_session_id(cls, v: Any) -> str:
        if not v or not str(v).strip():
            return f"session_{uuid.uuid4().hex[:12]}"
        return str(v).strip()


class QuestionResponseSchema(BaseModel):
    """
    Step 11 Structured Response for Farmer Questions.
    """
    answer: str = Field(..., description="Generated agronomic answer or safe fallback")
    sources: List[str] = Field(default_factory=list, description="Authoritative agricultural source references")
    disease: Optional[str] = Field(None, description="Canonical disease context used")
    confidence: Optional[float] = Field(None, description="Prediction confidence score used")
    session_id: str = Field(..., description="Session identifier for multi-turn conversation memory")
    disclaimer: str = Field("This is guidance, not a substitute for expert advice.", description="Mandatory expert advice disclaimer")
    category: Optional[str] = Field("disease_guidance", description="Classified intent or category")
    resolved_question: Optional[str] = Field(None, description="Anaphora-resolved question from conversation memory")
    is_grounded: bool = Field(True, description="True if answer is grounded in verified retrieved sources")
    llm_used: bool = Field(False, description="True if local LLM synthesized the response")
    llm_status: Optional[str] = Field("fallback", description="Execution status of the local LLM call")
    llm_skipped: bool = Field(False, description="True if LLM was skipped due to safety guardrails")
    fallback_reason: Optional[str] = Field(None, description="Reason for fallback if LLM was skipped")
    status: Optional[str] = "success"


# =========================================================================
# 3. KNOWLEDGE RECORD VALIDATION (Phase 4)
# =========================================================================

def validate_knowledge_record(record: Dict[str, Any]) -> Dict[str, Any]:
    """
    Validates a knowledge-base record against required fields.
    If a required field is missing or malformed, raises ValueError so caller
    can catch it, log it, and safely skip the invalid record without crashing the API.
    """
    required_fields = ["disease", "text", "file_name"]
    for f in required_fields:
        if f not in record or not record[f]:
            raise ValueError(f"Knowledge record missing required field: '{f}'")

    disease_key = record["disease"]
    if disease_key not in SUPPORTED_DISEASE_KEYS and disease_key != "general_cultivation":
        raise ValueError(f"Knowledge record contains invalid disease key: '{disease_key}'")

    if not isinstance(record["text"], str) or len(record["text"].strip()) < 10:
        raise ValueError("Knowledge record text must be a non-empty string of at least 10 characters.")

    return record


# =========================================================================
# 4. MULTILINGUAL ADVISORY TRANSLATION SCHEMAS (POST /api/advisory/translate)
# =========================================================================

class AdvisoryTranslateRequestSchema(BaseModel):
    """
    Structured request payload for on-demand multilingual advisory and chat translation.
    Strictly enforces target_language in {'en', 'te', 'ta', 'hi'}.
    Accepts Markdown/plain chat 'text' and/or structured Diagnosis Workspace fields.
    """
    target_language: str = Field(..., description="Target language code ('en', 'te', 'ta', 'hi')")
    message_id: Optional[str] = Field(None, max_length=120, description="Optional chat message identifier")
    prediction_id: Optional[str] = Field(None, description="Optional associated prediction identifier")
    text: Optional[str] = Field(None, max_length=12000, description="AI Assistant Markdown or plain text to translate")
    disease_name: Optional[str] = Field(None, max_length=300, description="Detected disease display title")
    status_label: Optional[str] = Field(None, max_length=200, description="Diagnosis badge status label")
    causal_organism: Optional[str] = Field(None, max_length=400, description="Causal organism name")
    summary: Optional[str] = Field(None, max_length=4000, description="Disease Information description and symptoms")
    warning: Optional[str] = Field(None, max_length=2000, description="Low-confidence advisory warning if present")
    fertilizer_role: Optional[str] = Field(None, max_length=2000, description="Optional fertilizer role and purpose text")
    fertilizer_items: List[str] = Field(
        default_factory=list,
        max_length=25,
        description="Ordered Fertilizer Recommendation bullet points",
    )
    headings: Dict[str, str] = Field(
        default_factory=dict,
        description="Optional section headings/labels to translate",
    )

    @field_validator("target_language", mode="before")
    @classmethod
    def validate_target_language(cls, v: Any) -> str:
        if not isinstance(v, str) or not v.strip():
            raise ValueError(
                f"target_language is required and must be one of: {list(SUPPORTED_TRANSLATION_LANGUAGES)}."
            )
        normalized = v.strip().lower()
        if normalized not in SUPPORTED_TRANSLATION_LANGUAGES:
            raise ValueError(
                f"Unsupported target_language '{v}'. Allowed language codes: {list(SUPPORTED_TRANSLATION_LANGUAGES)}."
            )
        return normalized

    @field_validator(
        "message_id",
        "prediction_id",
        "text",
        "disease_name",
        "status_label",
        "causal_organism",
        "summary",
        "warning",
        "fertilizer_role",
        mode="before",
    )
    @classmethod
    def normalize_optional_text(cls, v: Any) -> Optional[str]:
        if v is None:
            return None
        cleaned = str(v).replace("\r\n", "\n").strip()
        return cleaned if cleaned else None

    @field_validator("fertilizer_items", mode="before")
    @classmethod
    def normalize_fertilizer_items(cls, v: Any) -> List[str]:
        if v is None:
            return []
        if not isinstance(v, list):
            raise ValueError("fertilizer_items must be a list of strings.")
        return [str(item).strip() for item in v if item is not None and str(item).strip()]

    @field_validator("headings", mode="before")
    @classmethod
    def normalize_headings(cls, v: Any) -> Dict[str, str]:
        if v is None:
            return {}
        if not isinstance(v, dict):
            raise ValueError("headings must be a mapping of key -> string.")
        out: Dict[str, str] = {}
        for k, val in v.items():
            key_str = str(k).strip()
            val_str = str(val).strip() if val is not None else ""
            if key_str and val_str:
                out[key_str] = val_str
        return out

    @model_validator(mode="after")
    def validate_has_translatable_content(self) -> "AdvisoryTranslateRequestSchema":
        has_scalar = any(
            getattr(self, field)
            for field in (
                "text",
                "disease_name",
                "status_label",
                "causal_organism",
                "summary",
                "warning",
                "fertilizer_role",
            )
        )
        if not has_scalar and not self.fertilizer_items and not self.headings:
            raise ValueError("At least one non-empty advisory text field must be provided for translation.")
        return self


class AdvisoryTranslateResponseSchema(BaseModel):
    """
    Structured translated advisory and chat payload matching input field shapes.
    """
    status: str = Field("success", description="Translation request status")
    target_language: str = Field(..., description="Target language code ('en', 'te', 'ta', 'hi')")
    language_label: str = Field(..., description="Display name of target language")
    provider: str = Field(..., description="Backend translation provider used")
    cached: bool = Field(False, description="True if returned from backend cache")
    message_id: Optional[str] = Field(None, description="Optional echoed chat message identifier")
    translated_text: Optional[str] = Field(None, description="Translated Markdown/plain AI chat response text")
    text: Optional[str] = Field(None, description="Alias of translated_text matching input text field")
    disease_name: Optional[str] = Field(None, description="Translated disease title/display name")
    status_label: Optional[str] = Field(None, description="Translated diagnosis badge label")
    causal_organism: Optional[str] = Field(None, description="Translated causal organism text")
    summary: Optional[str] = Field(None, description="Translated Disease Information summary")
    warning: Optional[str] = Field(None, description="Translated low-confidence warning")
    fertilizer_role: Optional[str] = Field(None, description="Translated fertilizer role and purpose")
    fertilizer_items: List[str] = Field(default_factory=list, description="Translated Fertilizer Recommendation bullets")
    headings: Dict[str, str] = Field(default_factory=dict, description="Translated section headings/labels")


