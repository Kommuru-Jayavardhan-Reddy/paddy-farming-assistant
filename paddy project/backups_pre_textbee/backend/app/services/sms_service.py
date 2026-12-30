"""
Paddy Farming Assistant - SMS OTP Delivery Service
Provides SMS gateway integration (MSG91, Generic HTTP Gateway, and Local Development Sandbox Simulation)
with strict separation between Production and Development/Testing modes.

Guarantees:
- Production Mode requires real, verified SMS credentials via environment variables.
- Missing credentials in Production fail securely without bypassing verification.
- Test/Dev OTPs are strictly prohibited in Production.
- In Development Mode, configurable mock/test dispatch enables automated testing.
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


def mask_phone_number(phone: str) -> str:
    """Masks phone number for privacy-compliant logging and UI display (e.g. +91 938****129)."""
    if not phone:
        return "Unknown"
    digits = re.sub(r"[^\d+]", "", phone)
    if len(digits) >= 10:
        return f"{digits[:6]}****{digits[-3:]}"
    return f"{digits[:2]}****"


class SMSService:
    """
    Central SMS Dispatch Service supporting multiple real gateways
    and safe development simulation.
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

        # Provider selection ('auto', 'msg91', 'generic', 'mock')
        self.configured_provider = os.getenv("SMS_PROVIDER", "auto").lower()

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

        if self.msg91_auth_key and self.msg91_template_id:
            return "msg91"
        if self.sms_gateway_url:
            return "generic"

        return "mock" if not self.is_production else "none"

    def is_real_provider_configured(self) -> bool:
        """Returns True if valid production SMS gateway credentials are present."""
        return self.get_active_provider_name() in ("msg91", "generic")

    async def send_otp(self, normalized_mobile: str, otp: str) -> SMSDispatchResult:
        """
        Dispatches a 6-digit OTP to the recipient's phone number.
        Enforces strict production safeguards.
        """
        masked = mask_phone_number(normalized_mobile)
        message_text = (
            f"Your Paddy Farming Assistant verification code is {otp}. "
            "Valid for 5 minutes. Do not share this OTP with anyone."
        )

        provider = self.get_active_provider_name()

        # Production Mode Validation
        if self.is_production:
            if provider in ("mock", "none"):
                logger.critical(
                    "Production SMS dispatch blocked: No real SMS provider credentials configured for %s",
                    masked
                )
                raise SMSConfigurationError(
                    "Production SMS service is unconfigured. Please configure SMS credentials in environment variables."
                )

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
            provider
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

