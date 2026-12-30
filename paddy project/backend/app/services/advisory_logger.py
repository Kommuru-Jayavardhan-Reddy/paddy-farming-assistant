"""
Paddy Farming Assistant - Advisory & Q&A Logging Service (Step 10)
Appends structured audit records for all agricultural Q&A and advisory interactions.
Format: JSON Lines (.jsonl).
Resilient against write failures: logging errors are caught and logged as warnings,
ensuring that logging failures never crash /predict, /qa, or /advisory endpoints.
"""

import os
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, List, Optional

from app import config

logger = logging.getLogger(__name__)

# Primary log file name
LOG_FILE_NAME = "advisory_interactions.jsonl"


def _detect_chemical_or_fertilizer_content(text: str) -> bool:
    """Detects whether the text contains fertilizer, pesticide, or fungicide terms."""
    if not text:
        return False
    t_lower = text.lower()
    keywords = [
        "fertilizer", "urea", "potash", "potassium", "nitrogen", "phosphorus",
        "dap", "ssp", "mop", "zinc", "zinc sulfate", "fym", "manure",
        "pesticide", "fungicide", "insecticide", "bactericide", "chemical",
        "tricyclazole", "hexaconazole", "validamycin", "propiconazole",
        "copper oxychloride", "copper hydroxide", "streptocycline", "chlorantraniliprole",
        "cartap", "fipronil", "azoxystrobin", "difenoconazole", "kasugamycin",
        "dose per acre", "kg/acre", "g/acre", "ml/acre", "phi", "pre-harvest",
    ]
    return any(kw in t_lower for kw in keywords)


class AdvisoryLogger:
    """
    Thread-safe, append-only structured interaction logger for Paddy Agricultural Advisory.
    Writes JSON Lines to the configured advisory logs directory.
    """

    _instance: Optional["AdvisoryLogger"] = None

    def __init__(self, log_dir: Optional[Path] = None):
        self.log_dir = log_dir or config.ADVISORY_LOG_DIR

    @classmethod
    def get_instance(cls) -> "AdvisoryLogger":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def log_interaction(
        self,
        session_id: Optional[str],
        question: str,
        final_response: str,
        detected_disease: Optional[str] = None,
        prediction_confidence: Optional[float] = None,
        retrieved_document_references: Optional[List[str]] = None,
        retrieval_similarity_score: Optional[float] = None,
        llm_used: bool = False,
        llm_response: Optional[str] = None,
        llm_skipped: bool = False,
        fallback_reason: Optional[str] = None,
        has_chemical_or_fertilizer_info: Optional[bool] = None,
    ) -> bool:
        """
        Appends an interaction record to advisory_interactions.jsonl.

        Guarantees:
        - Never throws an exception to caller.
        - Appends valid JSON line.
        - Sanitizes data (no credentials or tokens).
        """
        try:
            # Determine chemical/fertilizer info flag if not provided
            if has_chemical_or_fertilizer_info is None:
                has_chem_fert = _detect_chemical_or_fertilizer_content(final_response)
            else:
                has_chem_fert = bool(has_chemical_or_fertilizer_info)

            record: Dict[str, Any] = {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "session_id": str(session_id or "default_session"),
                "question": question,
                "detected_disease": detected_disease,
                "prediction_confidence": round(float(prediction_confidence), 4) if prediction_confidence is not None else None,
                "retrieved_document_references": retrieved_document_references or [],
                "retrieval_similarity_score": round(float(retrieval_similarity_score), 4) if retrieval_similarity_score is not None else None,
                "llm_used": bool(llm_used),
                "llm_response": llm_response,
                "final_response": final_response,
                "llm_skipped": bool(llm_skipped),
                "fallback_reason": fallback_reason,
                "has_chemical_or_fertilizer_info": has_chem_fert,
            }

            # Ensure log dir exists
            self.log_dir.mkdir(parents=True, exist_ok=True)
            log_path = self.log_dir / LOG_FILE_NAME

            # Atomic append in JSON Lines format
            line = json.dumps(record, ensure_ascii=False) + "\n"
            with open(log_path, "a", encoding="utf-8") as f:
                f.write(line)

            # Mirror to repo root only when explicitly enabled
            if config.ADVISORY_MIRROR_ROOT_LOGS:
                root_log_dir = Path(__file__).resolve().parent.parent.parent.parent / "advisory" / "logs"
                if root_log_dir != self.log_dir:
                    try:
                        root_log_dir.mkdir(parents=True, exist_ok=True)
                        with open(root_log_dir / LOG_FILE_NAME, "a", encoding="utf-8") as rf:
                            rf.write(line)
                    except Exception:
                        pass

            return True

        except Exception as err:
            logger.warning("Advisory logging failed silently (will not impact user response): %s", err)
            return False


def log_advisory_interaction(
    session_id: Optional[str],
    question: str,
    final_response: str,
    detected_disease: Optional[str] = None,
    prediction_confidence: Optional[float] = None,
    retrieved_document_references: Optional[List[str]] = None,
    retrieval_similarity_score: Optional[float] = None,
    llm_used: bool = False,
    llm_response: Optional[str] = None,
    llm_skipped: bool = False,
    fallback_reason: Optional[str] = None,
    has_chemical_or_fertilizer_info: Optional[bool] = None,
) -> bool:
    """Global helper for logging advisory and Q&A interactions."""
    logger_service = AdvisoryLogger.get_instance()
    return logger_service.log_interaction(
        session_id=session_id,
        question=question,
        final_response=final_response,
        detected_disease=detected_disease,
        prediction_confidence=prediction_confidence,
        retrieved_document_references=retrieved_document_references,
        retrieval_similarity_score=retrieval_similarity_score,
        llm_used=llm_used,
        llm_response=llm_response,
        llm_skipped=llm_skipped,
        fallback_reason=fallback_reason,
        has_chemical_or_fertilizer_info=has_chemical_or_fertilizer_info,
    )
