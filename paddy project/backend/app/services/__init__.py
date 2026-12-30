"""
Service Layer for Business and Prediction Logic
"""

from app.services.prediction import (
    PredictionService,
    predict_leaf_disease,
    get_prediction_for_advisory,
    predict_leaf,
    get_leaf_disease_prediction,
)
from app.services.field_mapping import FieldMappingService
from app.services.multimodal_prediction import MultimodalPredictionService
from app.services.field_health import FieldHealthService
from app.services.gradcam import GradCAMService, gradcam_service
from app.services.shap_service import SHAPService, get_shap_service
from app.services.weather_service import (
    WeatherService,
    weather_service,
    get_weather_for_field,
    get_current_weather_for_field,
    get_forecast_for_field,
)

from app.services.sms_service import (
    SMSService,
    sms_service,
    is_valid_e164_phone,
    mask_phone_number,
    format_prediction_sms,
    SAFE_DISEASE_PRECAUTIONS,
)
from app.services.knowledge_base import (
    KnowledgeBaseService,
    retrieve_disease_knowledge,
)
from app.services.advisory_service import (
    AdvisoryService,
    get_disease_advisory,
)
from app.services.qa_service import (
    QAService,
    answer_farmer_question,
)

__all__ = [
    "PredictionService",
    "predict_leaf_disease",
    "get_prediction_for_advisory",
    "predict_leaf",
    "get_leaf_disease_prediction",
    "FieldMappingService",
    "MultimodalPredictionService",
    "FieldHealthService",
    "GradCAMService",
    "gradcam_service",
    "SHAPService",
    "get_shap_service",
    "shap_service",
    "WeatherService",
    "weather_service",
    "get_weather_for_field",
    "get_current_weather_for_field",
    "get_forecast_for_field",
    "SMSService",
    "sms_service",
    "is_valid_e164_phone",
    "mask_phone_number",
    "format_prediction_sms",
    "SAFE_DISEASE_PRECAUTIONS",
    "KnowledgeBaseService",
    "retrieve_disease_knowledge",
    "AdvisoryService",
    "get_disease_advisory",
    "QAService",
    "answer_farmer_question",
]


def __getattr__(name: str):
    if name == "shap_service":
        return get_shap_service()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")



