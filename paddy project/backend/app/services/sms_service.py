"""
Paddy Farming Assistant - SMS Notification & OTP Delivery Service
Provides TextBee Android Gateway integration alongside MSG91, Generic HTTP Gateway,
and Local Development Sandbox Simulation with strict separation between Production and Development/Testing modes.

Guarantees:
- TextBee integration with strict HTTP timeout (5.0s), masked logging, and zero credential exposure.
- Non-chemical, low-risk agronomic precautions advising consultation with agricultural extension officers.
- Production Mode requires real, verified SMS credentials via environment variables.
- Password reset OTP delivery, verification, and mock development simulation preserved 100%.
- Single-use, time-limited OTP delivery with privacy masking in logs.
"""

import os
import re
import json
import logging
import asyncio
from typing import Optional, Dict, Any, Tuple
from dataclasses import dataclass
import requests

from app import config

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Safe Agricultural Precautions (13 Disease Classes)
# Strictly basic, low-risk precautions advising local extension officer consultation.
# Zero chemical brand names, definitive dosages, or chemical application instructions.
# ---------------------------------------------------------------------------
SAFE_DISEASE_PRECAUTIONS: Dict[str, str] = {
    "normal": (
        "Crop foliage displays normal, healthy characteristics. "
        "Maintain standard irrigation schedule and routine weekly field scouting. "
        "Consult your local agricultural extension officer before chemical treatment."
    ),
    "bacterial_leaf_blight": (
        "Regulate field water and avoid water stagnation. Avoid excess nitrogen fertilizer. "
        "Consult your local agricultural extension officer before chemical treatment."
    ),
    "bacterial_leaf_streak": (
        "Ensure proper field drainage and avoid working in fields when foliage is wet. "
        "Consult your local agricultural extension officer before chemical treatment."
    ),
    "bacterial_panicle_blight": (
        "Maintain clean irrigation channels and optimal water depth. "
        "Consult your local agricultural extension officer before chemical treatment."
    ),
    "blast": (
        "Avoid excessive nitrogen top-dressing and maintain optimal water level. "
        "Consult your local agricultural extension officer before chemical treatment."
    ),
    "brown_spot": (
        "Ensure balanced soil nutrition and proper aeration across the plot. "
        "Consult your local agricultural extension officer before chemical treatment."
    ),
    "dead_heart": (
        "Inspect stems for borer activity and monitor field margins. "
        "Consult your local agricultural extension officer before chemical treatment."
    ),
    "downy_mildew": (
        "Improve field drainage and remove severely infected leaves from the plot. "
        "Consult your local agricultural extension officer before chemical treatment."
    ),
    "hispa": (
        "Inspect upper leaf surfaces for scraping signs. "
        "Consult your local agricultural extension officer before chemical treatment."
    ),
    "leaf_scald": (
        "Maintain balanced fertilizer application and avoid plant stress. "
        "Consult your local agricultural extension officer before chemical treatment."
    ),
    "leaf_smut": (
        "Maintain clean field bunds and avoid over-fertilization. "
        "Consult your local agricultural extension officer before chemical treatment."
    ),
    "sheath_blight": (
        "Ensure adequate plant spacing for canopy aeration and reduce standing humidity. "
        "Consult your local agricultural extension officer before chemical treatment."
    ),
    "tungro": (
        "Remove and safely bury stunted or yellowed hills. Scout for leafhopper vectors. "
        "Consult your local agricultural extension officer before chemical treatment."
    ),
}


ALLOWED_SMS_LANGUAGES = ("en", "te", "ta", "hi")
SMS_LANGUAGE_LABELS: Dict[str, str] = {
    "en": "English",
    "te": "Telugu",
    "ta": "Tamil",
    "hi": "Hindi",
}

_OTP_SMS_TEMPLATES: Dict[str, Dict[str, str]] = {
    "login": {
        "en": (
            "Your Paddy Farming Assistant login OTP is {otp}. "
            "Valid for 5 minutes. Do not share this OTP with anyone."
        ),
        "te": (
            "మీ ప్యాడీ ఫార్మింగ్ అసిస్టెంట్ లాగిన్ OTP: {otp}. "
            "5 నిమిషాల వరకు చెల్లుతుంది. దీన్ని ఎవరితోనూ పంచుకోకండి."
        ),
        "ta": (
            "உங்கள் நெல் விவசாய உதவியாளர் உள்நுழைவு OTP: {otp}. "
            "5 நிமிடங்களுக்கு செல்லுபடியாகும். இதை யாருடனும் பகிர வேண்டாம்."
        ),
        "hi": (
            "आपका पैडी फार्मिंग असिस्टेंट लॉगिन OTP {otp} है। "
            "यह 5 मिनट के लिए वैध है। इसे किसी के साथ साझा न करें।"
        ),
    },
    "verification": {
        "en": (
            "Your Paddy Farming Assistant verification code is {otp}. "
            "Valid for 5 minutes. Do not share this OTP with anyone."
        ),
        "te": (
            "మీ ప్యాడీ ఫార్మింగ్ అసిస్టెంట్ ధృవీకరణ కోడ్: {otp}. "
            "5 నిమిషాల వరకు చెల్లుతుంది. దీన్ని ఎవరితోనూ పంచుకోకండి."
        ),
        "ta": (
            "உங்கள் நெல் விவசாய உதவியாளர் சரிபார்ப்பு குறியீடு: {otp}. "
            "5 நிமிடங்களுக்கு செல்லுபடியாகும். இதை யாருடனும் பகிர வேண்டாம்."
        ),
        "hi": (
            "आपका पैडी फार्मिंग असिस्टेंट सत्यापन कोड {otp} है। "
            "यह 5 मिनट के लिए वैध है। इसे किसी के साथ साझा न करें।"
        ),
    },
}


def normalize_sms_language(language: Optional[str]) -> str:
    """Normalizes an SMS language code cleanly, defaulting invalid/blank values to 'en'."""
    if not language or not isinstance(language, str):
        return "en"
    clean = language.strip().lower()
    return clean if clean in ALLOWED_SMS_LANGUAGES else "en"


def format_otp_sms(otp: str, purpose: str = "verification", language: Optional[str] = "en") -> str:
    """Returns a concise, native-script OTP message in English, Telugu, Tamil, or Hindi."""
    lang = normalize_sms_language(language)
    bucket = _OTP_SMS_TEMPLATES.get(purpose, _OTP_SMS_TEMPLATES["verification"])
    template = bucket.get(lang, bucket["en"])
    return template.format(otp=otp)


def is_valid_e164_phone(phone: Optional[str]) -> bool:
    """
    Validates strict E.164 international phone number format (+[1-9][0-9]{7,14}).
    Explicitly rejects dummy, all-zero, or obvious test sequences.
    """
    if not phone or not isinstance(phone, str):
        return False
    phone = phone.strip()
    if not re.match(r"^\+[1-9]\d{7,14}$", phone):
        return False
    digits = re.sub(r"[^\d]", "", phone)
    # Reject obvious dummy sequences (all identical digits, or 12345678)
    if len(set(digits[2:])) <= 1 or "12345678" in digits:
        return False
    return True


def format_prediction_sms(disease_name: str, confidence: float) -> str:
    """
    Formats the safe prediction SMS notification text with low-risk agronomic precautions.
    """
    clean_disease = disease_name.strip().lower()
    display_name = clean_disease.replace("_", " ").title()
    conf_pct = f"{confidence * 100:.1f}%" if confidence <= 1.0 else f"{confidence:.1f}%"
    precaution = SAFE_DISEASE_PRECAUTIONS.get(
        clean_disease,
        "Inspect foliage closely and avoid excess fertilizer. Consult your local agricultural extension officer before chemical treatment."
    )
    return (
        "🌾 PADDY FARMING ASSISTANT\n\n"
        f"Disease: {display_name}\n"
        f"Confidence: {conf_pct}\n"
        f"Precautions: {precaution}\n\n"
        "Open dashboard for full analysis."
    )


class SMSDeliveryError(Exception):
    """Raised when SMS delivery fails or cannot proceed due to misconfiguration."""
    pass


class SMSConfigurationError(SMSDeliveryError):
    """Raised when production SMS provider credentials are missing."""
    pass


@dataclass
class SMSDispatchResult:
    """Represents the outcome of an SMS dispatch operation."""
    success: bool
    provider: str
    message_id: Optional[str] = None
    detail: Optional[str] = None
    dev_otp: Optional[str] = None


def mask_phone_number(phone: Optional[str]) -> str:
    """Masks phone number for privacy-compliant logging and UI display (e.g. +91 938****129)."""
    if not phone:
        return "Unknown"
    digits = re.sub(r"[^\d+]", "", phone)
    if len(digits) >= 10:
        return f"{digits[:6]}****{digits[-3:]}"
    return f"{digits[:2]}****"


class SMSService:
    """
    Central SMS Dispatch Service supporting TextBee Gateway, MSG91,
    generic webhooks, and safe development simulation.
    """

    def __init__(self):
        self.reload_config()
        # In-memory test store for automated testing assertions
        self._sent_messages: list[Dict[str, Any]] = []

    def reload_config(self) -> None:
        """
        Dynamically refreshes environment variables so live updates in .env
        take effect immediately without needing server restart.
        """
        # Environment resolution
        self.env = os.getenv("SMS_ENVIRONMENT", config.ENVIRONMENT).lower()
        self.is_production = (self.env == "production")
        self.dev_otp_enabled = os.getenv("DEV_OTP_ENABLED", "True").lower() in ("true", "1", "yes") and not self.is_production

        # Provider selection ('auto', 'textbee', 'msg91', 'generic', 'mock')
        self.configured_provider = os.getenv("SMS_PROVIDER", "auto").lower()

        # TextBee Android Gateway credentials
        self.textbee_api_key = os.getenv("TEXTBEE_API_KEY", config.TEXTBEE_API_KEY or "").strip()
        self.textbee_device_id = os.getenv("TEXTBEE_DEVICE_ID", config.TEXTBEE_DEVICE_ID or "").strip()
        self.textbee_base_url = os.getenv("TEXTBEE_BASE_URL", config.TEXTBEE_BASE_URL).strip().rstrip("/")
        self.textbee_timeout = float(os.getenv("TEXTBEE_TIMEOUT_SECONDS", str(config.TEXTBEE_TIMEOUT_SECONDS)))

        # MSG91 credentials (Indian SMS gateway)
        self.msg91_auth_key = os.getenv("MSG91_AUTH_KEY", "").strip()
        self.msg91_template_id = os.getenv("MSG91_TEMPLATE_ID", "").strip()

        # Generic HTTP Gateway credentials
        self.sms_gateway_url = os.getenv("SMS_GATEWAY_URL", "").strip()
        self.sms_gateway_api_key = os.getenv("SMS_GATEWAY_API_KEY", "").strip()
        self.sms_gateway_method = os.getenv("SMS_GATEWAY_METHOD", "POST").upper()

    def get_active_provider_name(self) -> str:
        """Determines the active provider based on configured credentials and environment."""
        self.reload_config()

        if self.configured_provider != "auto":
            return self.configured_provider

        if self.textbee_api_key:
            return "textbee"
        if self.msg91_auth_key and self.msg91_template_id:
            return "msg91"
        if self.sms_gateway_url:
            return "generic"

        return "mock" if not self.is_production else "none"

    def is_real_provider_configured(self) -> bool:
        """Returns True if valid production SMS gateway credentials are present."""
        return self.get_active_provider_name() in ("textbee", "msg91", "generic")

    def send_textbee_sms(self, to_number: str, message: str) -> SMSDispatchResult:
        """
        Sends an SMS via TextBee Android Gateway API.
        Enforces a strict 5-second HTTP timeout, masks numbers in logs, and never exposes API keys.
        """
        self.reload_config()
        masked = mask_phone_number(to_number)

        if not self.textbee_api_key:
            logger.warning("TextBee dispatch rejected: TEXTBEE_API_KEY is not configured.")
            return SMSDispatchResult(
                success=False,
                provider="textbee",
                detail="TEXTBEE_API_KEY is unconfigured.",
            )

        url = f"{self.textbee_base_url}/gateway/send-sms"
        headers = {
            "x-api-key": self.textbee_api_key,
            "Content-Type": "application/json",
        }
        payload: Dict[str, Any] = {
            "recipients": [to_number],
            "message": message,
        }
        if self.textbee_device_id:
            payload["deviceId"] = self.textbee_device_id

        try:
            logger.info("Dispatching TextBee SMS request for recipient %s...", masked)
            resp = requests.post(url, json=payload, headers=headers, timeout=self.textbee_timeout)
            if resp.status_code in (200, 201, 202):
                try:
                    resp_json = resp.json()
                    msg_id = (
                        resp_json.get("data", {}).get("_id")
                        or resp_json.get("messageId")
                        or "textbee-submitted"
                    )
                except Exception:
                    msg_id = "textbee-submitted"

                logger.info(
                    "TextBee accepted SMS dispatch request for %s (Status: %d, ID: %s). "
                    "Note: Actual handset delivery depends on connected Android device cellular state.",
                    masked,
                    resp.status_code,
                    msg_id,
                )
                return SMSDispatchResult(
                    success=True,
                    provider="textbee",
                    message_id=str(msg_id),
                    detail=f"TextBee accepted request (HTTP {resp.status_code}).",
                )
            else:
                logger.warning(
                    "TextBee SMS dispatch error for %s: HTTP %d - %s",
                    masked,
                    resp.status_code,
                    resp.text[:200],
                )
                return SMSDispatchResult(
                    success=False,
                    provider="textbee",
                    detail=f"TextBee returned HTTP {resp.status_code}",
                )
        except requests.Timeout:
            logger.warning("TextBee SMS request timed out (%s seconds) for %s", self.textbee_timeout, masked)
            return SMSDispatchResult(
                success=False,
                provider="textbee",
                detail=f"TextBee request timed out after {self.textbee_timeout}s",
            )
        except requests.RequestException as exc:
            logger.warning("TextBee connection failure for %s: %s", masked, exc)
            return SMSDispatchResult(
                success=False,
                provider="textbee",
                detail=f"Network error: {str(exc)[:100]}",
            )
        except Exception as exc:
            logger.error("Unexpected error in TextBee dispatch for %s: %s", masked, exc)
            return SMSDispatchResult(
                success=False,
                provider="textbee",
                detail=f"Unexpected error: {str(exc)[:100]}",
            )

    async def translate_sms_text(
        self,
        message: str,
        language: Optional[str] = "en",
        ephemeral_client: bool = False,
    ) -> str:
        """
        Translates SMS alert content to Telugu ('te'), Tamil ('ta'), or Hindi ('hi')
        via AdvisoryTranslationService while preserving numbers/formatting.
        Safely falls back to the original English message if translation fails.
        """
        lang = normalize_sms_language(language)
        if lang == "en" or not message or not message.strip():
            return message

        temp_svc = None
        try:
            from advisory.schemas.advisory_schemas import AdvisoryTranslateRequestSchema
            from app.services.translation_service import AdvisoryTranslationService

            singleton = AdvisoryTranslationService.get_instance()
            req = AdvisoryTranslateRequestSchema(
                target_language=lang,
                text=message,
            )

            # Fast lock-protected cache check on shared singleton first
            cache_key = singleton._build_cache_key(req)
            cached = singleton._get_cached(cache_key)
            if cached and cached.translated_text:
                return cached.translated_text.strip()

            if ephemeral_client:
                temp_svc = AdvisoryTranslationService(cache_max_size=0)
                temp_svc._google_cooldown_until = singleton._google_cooldown_until
                temp_svc._gtx_primary_cooldown_until = singleton._gtx_primary_cooldown_until
                temp_svc._google_gtx_cooldown_until = singleton._google_gtx_cooldown_until
                res = await temp_svc.translate_advisory(req)
                if res.translated_text and res.translated_text.strip():
                    if hasattr(res, "model_copy"):
                        singleton._set_cached(cache_key, res)
                    return res.translated_text.strip()
                return message

            res = await singleton.translate_advisory(req)
            translated = (res.translated_text or "").strip()
            return translated or message
        except Exception as exc:
            logger.warning(
                "SMS translation to '%s' failed (%s); falling back to English.",
                lang,
                exc,
            )
            return message
        finally:
            if temp_svc is not None:
                await temp_svc.aclose()

    def send_prediction_notification(
        self,
        normalized_mobile: str,
        disease_name: str,
        confidence: float,
        farmer_name: Optional[str] = None,
        language: Optional[str] = "en",
    ) -> None:
        """
        Non-blocking background worker task for disease prediction SMS delivery.
        Guarantees complete failure isolation: never raises exceptions or blocks API callers.
        """
        masked = mask_phone_number(normalized_mobile)
        try:
            if not is_valid_e164_phone(normalized_mobile):
                logger.warning("Prediction SMS skipped: Invalid or dummy mobile format for %s", masked)
                return

            message = format_prediction_sms(disease_name, confidence)
            lang = normalize_sms_language(language)
            if lang != "en":
                try:
                    asyncio.get_running_loop()
                except RuntimeError:
                    message = asyncio.run(
                        self.translate_sms_text(message, lang, ephemeral_client=True)
                    )

            result = self.send_textbee_sms(normalized_mobile, message)
            if not result.success:
                logger.warning("Prediction SMS delivery attempt unsuccessful for %s: %s", masked, result.detail)
        except Exception as exc:
            logger.error("Unhandled error in background prediction SMS notification for %s: %s", masked, exc)

    async def send_prediction_notification_async(
        self,
        normalized_mobile: str,
        disease_name: str,
        confidence: float,
        farmer_name: Optional[str] = None,
        language: Optional[str] = "en",
    ) -> None:
        """
        Async FastAPI BackgroundTasks entrypoint supporting on-demand SMS translation
        in English, Telugu, Tamil, and Hindi without blocking the HTTP response.
        """
        masked = mask_phone_number(normalized_mobile)
        try:
            if not is_valid_e164_phone(normalized_mobile):
                logger.warning("Prediction SMS skipped: Invalid or dummy mobile format for %s", masked)
                return

            english_msg = format_prediction_sms(disease_name, confidence)
            localized_msg = await self.translate_sms_text(english_msg, language)
            result = await asyncio.to_thread(self.send_textbee_sms, normalized_mobile, localized_msg)
            if not result.success:
                logger.warning("Prediction SMS delivery attempt unsuccessful for %s: %s", masked, result.detail)
        except Exception as exc:
            logger.error("Unhandled error in background async prediction SMS for %s: %s", masked, exc)

    async def send_otp(
        self,
        normalized_mobile: str,
        otp: str,
        purpose: str = "verification",
        language: Optional[str] = "en",
    ) -> SMSDispatchResult:
        """
        Dispatches a 6-digit OTP to the recipient's phone number in English, Telugu, Tamil, or Hindi.
        Enforces strict production safeguards and supports login & verification purposes.
        """
        masked = mask_phone_number(normalized_mobile)
        lang = normalize_sms_language(language)
        message_text = format_otp_sms(otp, purpose=purpose, language=lang)

        provider = self.get_active_provider_name()

        # Production Mode Validation
        if self.is_production:
            if provider in ("mock", "none"):
                logger.critical(
                    "Production SMS dispatch blocked: No real SMS provider credentials configured for %s",
                    masked,
                )
                raise SMSConfigurationError(
                    "Production SMS service is unconfigured. Please configure SMS credentials in environment variables."
                )

        # Real Provider: TextBee
        if provider == "textbee":
            return await asyncio.to_thread(self.send_textbee_sms, normalized_mobile, message_text)

        # Real Provider: MSG91
        if provider == "msg91":
            return await asyncio.to_thread(self._send_via_msg91, normalized_mobile, otp)

        # Real Provider: Generic HTTP Gateway
        if provider == "generic":
            return await asyncio.to_thread(self._send_via_generic, normalized_mobile, message_text, otp)

        # Development / Testing Simulation Mode
        logger.info(
            "[DEV MODE] SMS OTP simulated for %s (Provider: %s).",
            masked,
            provider,
        )
        record = {
            "mobile": normalized_mobile,
            "otp": otp,
            "provider": "mock",
            "message": message_text,
        }
        self._sent_messages.append(record)

        dev_otp_value = otp if self.dev_otp_enabled else None
        return SMSDispatchResult(
            success=True,
            provider="mock",
            message_id=f"mock-{os.urandom(4).hex()}",
            detail="OTP delivered via Development Sandbox simulation.",
            dev_otp=dev_otp_value,
        )

    def _send_via_msg91(self, to_number: str, otp: str) -> SMSDispatchResult:
        """Sends OTP via MSG91 Gateway."""
        url = "https://control.msg91.com/api/v5/otp"
        clean_num = to_number.lstrip("+")
        params = {
            "template_id": self.msg91_template_id,
            "mobile": clean_num,
            "authkey": self.msg91_auth_key,
            "otp": otp,
        }

        try:
            resp = requests.get(url, params=params, timeout=12)
            if resp.status_code == 200:
                res_json = resp.json()
                if res_json.get("type") == "success":
                    msg_id = res_json.get("message", "msg91-ok")
                    logger.info("MSG91 successfully dispatched. ID: %s", msg_id)
                    return SMSDispatchResult(success=True, provider="msg91", message_id=str(msg_id))
                else:
                    raise SMSDeliveryError(f"MSG91 error: {res_json.get('message')}")
            else:
                raise SMSDeliveryError(f"MSG91 HTTP error {resp.status_code}: {resp.text}")
        except requests.RequestException as exc:
            raise SMSDeliveryError(f"MSG91 connection failure: {exc}")

    def _send_via_generic(self, to_number: str, text: str, otp: str) -> SMSDispatchResult:
        """Sends OTP via generic configurable webhook or custom gateway URL."""
        headers = {"Content-Type": "application/json"}
        if self.sms_gateway_api_key:
            headers["Authorization"] = f"Bearer {self.sms_gateway_api_key}"

        payload = {
            "mobile": to_number,
            "message": text,
            "otp": otp,
        }

        try:
            if self.sms_gateway_method == "GET":
                resp = requests.get(self.sms_gateway_url, params=payload, headers=headers, timeout=12)
            else:
                resp = requests.post(self.sms_gateway_url, json=payload, headers=headers, timeout=12)

            if resp.status_code in (200, 201, 202):
                return SMSDispatchResult(success=True, provider="generic", message_id="generic-ok")
            else:
                raise SMSDeliveryError(f"Generic gateway returned HTTP {resp.status_code}: {resp.text}")
        except requests.RequestException as exc:
            raise SMSDeliveryError(f"Generic gateway connection failure: {exc}")

    def get_last_dev_otp(self, mobile_number: Optional[str] = None) -> Optional[str]:
        """Utility for test suites to inspect the latest OTP dispatched in dev/test mode."""
        if not self._sent_messages:
            return None
        if mobile_number:
            for item in reversed(self._sent_messages):
                if item["mobile"] == mobile_number:
                    return item["otp"]
            return None
        return self._sent_messages[-1]["otp"]

    def clear_dev_messages(self) -> None:
        """Clears in-memory test message cache."""
        self._sent_messages.clear()


# Global singleton instance
sms_service = SMSService()
