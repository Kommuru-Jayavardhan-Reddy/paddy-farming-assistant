"""
Paddy Farming Assistant - Conversation Memory & Context Resolution Service (Step 10)
Maintains session-isolated conversational memory to resolve multi-turn follow-up questions
(e.g., pronouns like "it", "of it", "this disease", "how much should I apply", "precautions").

Strict Guarantees:
1. Session Isolation: Each session_id maintains its own independent history. No cross-session leakage.
2. Sliding Window: Retains up to CONVERSATION_HISTORY_LIMIT turns per session.
3. No Self-Grounding: Previous AI answers are NEVER treated as verified agricultural facts.
   Verified agricultural information is always retrieved fresh for the resolved question.
4. Immunity of Prediction: History never overrides a freshly detected disease or prediction confidence.
"""

import re
import time
import logging
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, field

from app import config

logger = logging.getLogger(__name__)

# Pronoun and anaphora patterns indicative of follow-up questions
PRONOUN_PATTERNS = [
    r"\b(it|of it|about it|for it)\b",
    r"\b(this|this disease|that disease|the disease|the problem)\b",
    r"\b(how much should i (apply|use|put))\b",
    r"\b(how much to (apply|use|put))\b",
    r"\b(what (is the )?(dosage|dose|quantity))\b",
    r"\b(what precautions|any precautions|safety precautions)\b",
    r"\b(which (pesticide|fungicide|chemical|medicine) (is recommended|to spray|should i spray))\b",
    r"\b(what if the recommended dosage is not available)\b",
    r"\b(can fertilizer cure (it|this))\b",
]


@dataclass
class ConversationTurn:
    question: str
    resolved_question: str
    disease: Optional[str]
    topic: Optional[str]  # e.g., "fertilizer", "chemical", "water", "general"
    answer: str
    timestamp: float = field(default_factory=time.time)


class ConversationMemoryService:
    """
    Session-isolated memory manager. Keeps recent turns and resolves follow-up queries.
    """

    _instance: Optional["ConversationMemoryService"] = None

    def __init__(self, history_limit: Optional[int] = None):
        self.history_limit = history_limit or config.CONVERSATION_HISTORY_LIMIT
        # Memory store: session_id -> List[ConversationTurn]
        self._sessions: Dict[str, List[ConversationTurn]] = {}

    @classmethod
    def get_instance(cls) -> "ConversationMemoryService":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def clear_session(self, session_id: str) -> None:
        """Clears memory for a specific session."""
        if session_id in self._sessions:
            del self._sessions[session_id]

    def clear_all(self) -> None:
        """Clears all session memories (used in testing)."""
        self._sessions.clear()

    def get_history(self, session_id: Optional[str]) -> List[ConversationTurn]:
        """Returns the conversation history for a given session."""
        if not session_id or session_id not in self._sessions:
            return []
        return list(self._sessions[session_id])

    def add_turn(
        self,
        session_id: Optional[str],
        question: str,
        resolved_question: str,
        answer: str,
        disease: Optional[str] = None,
        topic: Optional[str] = None,
    ) -> None:
        """
        Records a completed question-answer turn for the session.
        Enforces sliding window limit.
        """
        if not session_id:
            return

        sid = str(session_id).strip()
        if not sid:
            return

        if sid not in self._sessions:
            self._sessions[sid] = []

        turn = ConversationTurn(
            question=question.strip(),
            resolved_question=resolved_question.strip(),
            disease=disease,
            topic=topic,
            answer=answer.strip(),
        )

        self._sessions[sid].append(turn)

        # Enforce sliding window history limit
        if len(self._sessions[sid]) > self.history_limit:
            self._sessions[sid] = self._sessions[sid][-self.history_limit:]

    def resolve_followup(
        self,
        session_id: Optional[str],
        current_question: str,
        detected_disease: Optional[str] = None,
    ) -> Tuple[str, Optional[str], Optional[str]]:
        """
        Resolves anaphora and missing context in a follow-up question.

        Args:
            session_id: Unique farmer session identifier.
            current_question: Current natural language question.
            detected_disease: Optional newly detected disease from classifier.

        Returns:
            Tuple of:
                - resolved_question: Expanded self-contained query string.
                - active_disease: Resolved canonical disease name.
                - active_topic: Inferred topic ("fertilizer", "chemical", "water", etc.).
        """
        clean_q = current_question.strip()
        q_lower = clean_q.lower()

        # If a fresh image prediction provided a detected disease, respect it immediately
        if detected_disease and detected_disease.lower() not in ("none", "unknown", "all"):
            inferred_disease = detected_disease
        else:
            inferred_disease = None

        if not session_id or session_id not in self._sessions or not self._sessions[session_id]:
            # No prior session history
            return clean_q, inferred_disease, None

        history = self._sessions[session_id]
        last_turn = history[-1]
        prior_disease = last_turn.disease
        prior_topic = last_turn.topic

        # Effective disease: detected disease takes precedence, otherwise use prior disease
        effective_disease = inferred_disease or prior_disease

        # Check if the query is a follow-up question
        is_followup = False
        for pat in PRONOUN_PATTERNS:
            if re.search(pat, q_lower):
                is_followup = True
                break

        # Also check short questions that lack subject or disease
        short_patterns = [
            "how much", "what dose", "what dosage", "how many bags",
            "what precautions", "application timing", "when to spray",
            "which pesticide", "which fungicide", "what chemical",
        ]
        if any(sp in q_lower for sp in short_patterns) and not any(
            d_term in q_lower for d_term in [
                "blast", "blight", "spot", "smut", "borer", "streak",
                "tungro", "scald", "hispa", "mildew"
            ]
        ):
            is_followup = True

        if not is_followup:
            # Query is already self-contained or explicitly mentions a subject
            return clean_q, inferred_disease, None

        # Build resolved question using prior context
        resolved = clean_q
        resolved_topic = None

        # 1. Determine active topic
        is_fert_inquiry = any(w in q_lower for w in ["fertilizer", "nutrient", "urea", "potash", "apply per acre"])
        is_chem_inquiry = any(w in q_lower for w in ["pesticide", "fungicide", "chemical", "spray", "phi", "dosage", "dose"])
        is_precaution_inquiry = "precaution" in q_lower or "safety" in q_lower

        if is_fert_inquiry:
            resolved_topic = "fertilizer"
        elif is_chem_inquiry:
            resolved_topic = "chemical"
        elif is_precaution_inquiry:
            resolved_topic = prior_topic or "chemical"
        else:
            resolved_topic = prior_topic

        # 2. Disease label for replacement
        disease_label = effective_disease.replace("_", " ").title() if effective_disease else "paddy"

        # 3. Handle specific follow-up phrasing templates
        if "what precautions" in q_lower or "precaution" in q_lower:
            if prior_topic == "fertilizer":
                resolved = f"What precautions should I follow for fertilizer management in {disease_label}?"
            else:
                resolved = f"What safety precautions should I follow when treating {disease_label}?"

        elif ("how much" in q_lower or "dose" in q_lower or "quantity" in q_lower) and effective_disease:
            if prior_topic == "fertilizer" or is_fert_inquiry:
                resolved = f"How much fertilizer should I apply per acre for paddy affected by {disease_label}?"
                resolved_topic = "fertilizer"
            else:
                resolved = f"What is the recommended chemical fungicide or pesticide dosage per acre for {disease_label}?"
                resolved_topic = "chemical"

        elif ("which pesticide" in q_lower or "which fungicide" in q_lower or "what chemical" in q_lower) and effective_disease:
            resolved = f"Which fungicide or pesticide is recommended for {disease_label}?"
            resolved_topic = "chemical"

        elif "what if the recommended dosage is not available" in q_lower and effective_disease:
            resolved = f"What should be done if the recommended dosage or chemical is not available for {disease_label}?"

        else:
            # General pronoun substitution
            if effective_disease:
                resolved = re.sub(r"\b(it|this disease|that disease|the disease)\b", disease_label, resolved, flags=re.IGNORECASE)
                if disease_label.lower() not in resolved.lower():
                    resolved = f"{resolved} for {disease_label}"

        logger.info(
            "Conversation memory resolved follow-up '%s' -> '%s' (disease: %s, topic: %s)",
            clean_q, resolved, effective_disease, resolved_topic
        )

        return resolved, effective_disease, resolved_topic
