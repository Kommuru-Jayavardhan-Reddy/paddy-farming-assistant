"""
Paddy Farming Assistant - Farmer Q&A Service (Step 10)
Provides interactive, context-aware answers to farmer questions in English.
Supports both disease-specific and general paddy cultivation queries (agronomy,
irrigation, fertilizers, pest control, chemical fungicides/insecticides, symptoms, precautions).

Step 10 Additions:
- Rule 1: Strict grounding in retrieved context; safe fallback when info missing.
- Rule 2: Preserve detected disease and prediction confidence exactly.
- Rule 3: Zero invented agricultural recommendations.
- Rule 4: Keep agricultural advice strictly separated into sections:
          1. Fertilizer Management
          2. Chemical Treatment
          3. Preventive Measures
          4. Safety Precautions
- Rule 5: Short, simple, farmer-friendly language.
- Rule 6: Mandatory expert advice disclaimer in EVERY response:
          "This is guidance, not a substitute for expert advice."
- Retrieval Similarity Guardrails: Skips LLM if retrieval fails or similarity < threshold.
- Off-topic guardrails with polite refusal and disclaimer.
- Conversation Memory: Session-isolated multi-turn pronoun and context resolution.
- Structured Audit Logging: JSON Lines logging to advisory/logs/advisory_interactions.jsonl.
"""

import re
import logging
from typing import Dict, Any, List, Optional
from app import config
from app.services.knowledge_base import KnowledgeBaseService, retrieve_disease_knowledge
from app.services.weather_service import WeatherService
from app.services.advisory_service import DISEASE_ADVISORY_DATA
from app.services.llm_service import OllamaLLMService
from app.services.conversation_memory import ConversationMemoryService
from app.services.advisory_logger import log_advisory_interaction

logger = logging.getLogger(__name__)

# Out-of-domain keywords for strict guardrailing
OUT_OF_DOMAIN_KEYWORDS = [
    "python", "programming", "code", "java", "javascript", "c++",
    "cricket", "football", "movie", "cinema", "politics", "election",
    "stock market", "crypto", "bitcoin", "recipe", "song", "dance",
    "car", "bike", "flight", "smartphone", "laptop",
    "capital of", "france", "paris", "europe", "germany", "america",
    "who is", "who was", "president of", "prime minister", "history of",
]


# Weather-related keywords
WEATHER_KEYWORDS = [
    "weather", "forecast", "rain tomorrow", "temperature tomorrow",
    "rainfall forecast", "climate tomorrow", "weather forecast",
]

# Insufficient information fertilizer question patterns
INSUFFICIENT_FERTILIZER_PATTERNS = [
    r"how much fertilizer should i apply",
    r"how much fertilizer to (use|apply|put)",
    r"how much of it",
    r"how much should i (apply|use|put)",
    r"exact (amount|quantity|dose|dosage)",
    r"how many bags of urea",
    r"fertilizer for my field",
    r"entha fertilizer veyali",
]



class QAService:
    """
    Core Farmer Q&A engine with Step 10 Safety Guardrails,
    Retrieval Similarity Thresholds, and Session Conversation Memory.
    """

    _instance: Optional["QAService"] = None

    def __init__(self):
        self.kb = KnowledgeBaseService.get_instance()
        self.weather_service = WeatherService.get_instance()
        self.llm = OllamaLLMService.get_instance()
        self.memory = ConversationMemoryService.get_instance()

    @classmethod
    def get_instance(cls) -> "QAService":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def _ensure_disclaimer(self, text: str) -> str:
        """Enforces Rule 6: adds expert advice disclaimer to every response."""
        disclaimer = config.EXPERT_ADVICE_DISCLAIMER
        if not text:
            return disclaimer
        if disclaimer.lower() not in text.lower():
            return f"{text.strip()}\n\n{disclaimer}"
        return text.strip()

    def _format_separated_advice(
        self,
        disease_name: str,
        fertilizer_text: Optional[str] = None,
        chemical_text: Optional[str] = None,
        preventive_text: Optional[str] = None,
        safety_text: Optional[str] = None,
    ) -> str:
        """
        Enforces Rule 4: Keeps agricultural advice clearly separated into 4 distinct sections:
        1. Fertilizer Management
        2. Chemical Treatment
        3. Preventive Measures
        4. Safety Precautions
        """
        parts = [f"**Agricultural Advisory for {disease_name}:**\n"]

        # Section 1: Fertilizer Management
        parts.append("### 1. Fertilizer Management")
        if fertilizer_text:
            parts.append(fertilizer_text.strip())
        else:
            parts.append("Specific fertilizer modification data is unavailable for this condition. Follow baseline Soil Health Card guidance.")
        parts.append("")

        # Section 2: Chemical Treatment
        parts.append("### 2. Chemical Treatment")
        if chemical_text:
            parts.append(chemical_text.strip())
        else:
            parts.append("Chemical treatment is withheld or unavailable in verified records. Consult an agricultural extension officer.")
        parts.append("")

        # Section 3: Preventive Measures
        parts.append("### 3. Preventive Measures")
        if preventive_text:
            parts.append(preventive_text.strip())
        else:
            parts.append("Practice routine field sanitation, crop rotation, and use certified pathogen-free seeds.")
        parts.append("")

        # Section 4: Safety Precautions
        parts.append("### 4. Safety Precautions")
        if safety_text:
            parts.append(safety_text.strip())
        else:
            parts.append("Always wear standard PPE (gloves, mask, eye protection) and adhere to a 24-hour Re-entry Interval (REI).")

        return "\n".join(parts).strip()

    def _finalize_and_log(
        self,
        session_id: Optional[str],
        question: str,
        resolved_question: str,
        answer: str,
        category: str,
        sources: List[str],
        detected_disease: Optional[str] = None,
        prediction_confidence: Optional[float] = None,
        inferred_topic: Optional[str] = None,
        is_grounded: bool = True,
        llm_used: bool = False,
        llm_model: Optional[str] = None,
        llm_status: str = "fallback",
        llm_skipped: bool = False,
        fallback_reason: Optional[str] = None,
        top_similarity: Optional[float] = None,
        disclaimer: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Appends mandatory disclaimer, updates conversation memory,
        logs interaction to advisory_interactions.jsonl, and returns the response payload.
        """
        final_ans = self._ensure_disclaimer(answer)
        sid = str(session_id or "default_session")

        # 1. Update Conversation Memory for session
        self.memory.add_turn(
            session_id=sid,
            question=question,
            resolved_question=resolved_question,
            answer=final_ans,
            disease=detected_disease,
            topic=inferred_topic,
        )

        # 2. Log interaction to JSON Lines
        log_advisory_interaction(
            session_id=sid,
            question=question,
            final_response=final_ans,
            detected_disease=detected_disease,
            prediction_confidence=prediction_confidence,
            retrieved_document_references=sources,
            retrieval_similarity_score=top_similarity,
            llm_used=llm_used,
            llm_response=final_ans if llm_used else None,
            llm_skipped=llm_skipped,
            fallback_reason=fallback_reason,
        )

        effective_llm_status = "skipped" if (llm_skipped and not llm_used and llm_status == "fallback") else llm_status
        out: Dict[str, Any] = {
            "status": "success" if is_grounded else "unverified",
            "category": category,
            "session_id": sid,
            "question": question,
            "resolved_question": resolved_question,
            "answer": final_ans,
            "retrieved_sources": sources,
            "is_grounded": is_grounded,
            "llm_used": llm_used,
            "llm_model": llm_model or self.llm.model_name,
            "llm_status": effective_llm_status,
            "llm_skipped": llm_skipped,
        }
        if detected_disease:
            from app.services.knowledge_base import normalize_disease_name
            d_lower = str(detected_disease).lower()
            if "blast" in d_lower and "sheath" not in d_lower and "panicle" not in d_lower:
                norm_d = "blast"
            else:
                norm_d = normalize_disease_name(detected_disease)
            out["detected_disease"] = norm_d
            out["disease"] = norm_d
        if fallback_reason:
            out["fallback_reason"] = fallback_reason
        if top_similarity is not None:
            out["top_similarity"] = top_similarity
        if disclaimer is not None:
            out["disclaimer"] = disclaimer
        return out

    def _ground_with_llm_or_fallback(
        self,
        question: str,
        resolved_question: str,
        deterministic_answer: str,
        retrieved_context: str,
        category: str,
        sources: List[str],
        session_id: Optional[str] = None,
        disease_name: Optional[str] = None,
        prediction_confidence: Optional[float] = None,
        inferred_topic: Optional[str] = None,
        language: str = "en",
        top_similarity: Optional[float] = None,
        disclaimer: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Synthesizes response with local Ollama LLM if available;
        gracefully falls back to verified deterministic agronomic response.
        Applies Step 10 rules and mandatory disclaimer.
        """
        llm_res = self.llm.generate_grounded_answer(
            question=resolved_question or question,
            retrieved_context=retrieved_context,
            disease_name=disease_name,
            retrieved_sources=sources,
            language=language,
        )
        use_llm = llm_res.get("success") and bool(llm_res.get("answer"))
        raw_ans = llm_res["answer"] if use_llm else deterministic_answer

        return self._finalize_and_log(
            session_id=session_id,
            question=question,
            resolved_question=resolved_question or question,
            answer=raw_ans,
            category=category,
            sources=sources,
            detected_disease=disease_name,
            prediction_confidence=prediction_confidence,
            inferred_topic=inferred_topic,
            is_grounded=True,
            llm_used=use_llm,
            llm_model=self.llm.model_name,
            llm_status="success" if use_llm else llm_res.get("status", "error_fallback"),
            llm_skipped=False,
            top_similarity=top_similarity,
            disclaimer=disclaimer,
        )

    def answer_question(
        self,
        question: str,
        field_id: Optional[str] = None,
        session_id: Optional[str] = None,
        detected_disease: Optional[str] = None,
        prediction_confidence: Optional[float] = None,
        language: str = "en",
    ) -> Dict[str, Any]:
        """
        Processes a farmer's question and produces a grounded agricultural response.
        Enforces Step 10 Answer Rules, Retrieval Guardrails, and Memory Resolution.
        """
        clean_q = question.strip()
        if not clean_q:
            return self._finalize_and_log(
                session_id=session_id,
                question=question,
                resolved_question=question,
                answer="Please ask a question regarding your paddy crop, disease symptoms, fertilizer schedule, or water management.",
                category="empty_query",
                sources=[],
                is_grounded=False,
                llm_skipped=True,
                fallback_reason="empty_query",
            )

        # -------------------------------------------------------------
        # Step 10 Memory: Resolve Follow-Up Anaphora & Context
        # -------------------------------------------------------------
        resolved_q, memory_disease, memory_topic = self.memory.resolve_followup(
            session_id=session_id,
            current_question=clean_q,
            detected_disease=detected_disease,
        )
        q_lower = resolved_q.lower()

        # -------------------------------------------------------------
        # 1. Guardrail: Out-of-Domain Detection (Section 5)
        # -------------------------------------------------------------
        for ood_kw in OUT_OF_DOMAIN_KEYWORDS:
            if re.search(r"\b" + re.escape(ood_kw) + r"\b", q_lower):
                return self._finalize_and_log(
                    session_id=session_id,
                    question=clean_q,
                    resolved_question=resolved_q,
                    answer=(
                        f"I am the Paddy Farming Assistant, specialized exclusively in paddy (rice) crop agronomy, "
                        f"disease diagnostics, pest management, and cultivation practices. "
                        f"I cannot assist with '{ood_kw}' or non-agricultural topics. "
                        f"Please feel free to ask any question regarding rice crop care, diseases, fertilizers, or water management!"
                    ),
                    category="out_of_domain",
                    sources=[],
                    is_grounded=True,
                    llm_skipped=True,
                    fallback_reason="out_of_domain",
                    disclaimer="Out-of-domain query handled safely.",
                )

        # -------------------------------------------------------------
        # 2. Weather Forecast Inquiries
        # -------------------------------------------------------------
        # Check for unsupported non-paddy crops / extreme environments
        if any(w in q_lower for w in ["wheat", "desert", "cotton", "sugarcane", "soybean", "barley"]):
            fallback_text = (
                "I don't have verified information on this, please consult your local agriculture officer."
            )
            return self._finalize_and_log(
                session_id=session_id,
                question=clean_q,
                resolved_question=resolved_q,
                answer=fallback_text,
                category="unverified_knowledge",
                sources=[],
                is_grounded=False,
                llm_skipped=True,
                fallback_reason="unsupported_crop_or_topic",
                disclaimer="Unverified agricultural answers are withheld for farmer safety.",
            )

        is_weather_q = any(w_kw in q_lower for w_kw in WEATHER_KEYWORDS)
        if is_weather_q:
            if field_id:
                try:
                    w_data = self.weather_service.get_forecast_for_field(field_id)
                    daily = w_data.get("daily", {})
                    dates = daily.get("time", [])
                    max_temps = daily.get("temperature_2m_max", [])
                    min_temps = daily.get("temperature_2m_min", [])
                    rains = daily.get("precipitation_sum", [])

                    if len(dates) > 1:
                        tomorrow_date = dates[1]
                        tomorrow_max = max_temps[1] if len(max_temps) > 1 else "N/A"
                        tomorrow_min = min_temps[1] if len(min_temps) > 1 else "N/A"
                        tomorrow_rain = rains[1] if len(rains) > 1 else 0.0
                        return self._finalize_and_log(
                            session_id=session_id,
                            question=clean_q,
                            resolved_question=resolved_q,
                            answer=(
                                f"Weather forecast for Field '{field_id}' tomorrow ({tomorrow_date}):\n"
                                f"• Max Temperature: {tomorrow_max}°C\n"
                                f"• Min Temperature: {tomorrow_min}°C\n"
                                f"• Expected Precipitation: {tomorrow_rain} mm\n"
                                f"Data source: Open-Meteo verified meteorological feed."
                            ),
                            category="weather_forecast",
                            sources=["Open-Meteo Agro-Meteorological Weather Service"],
                            is_grounded=True,
                            llm_skipped=True,
                        )
                except Exception as w_err:
                    logger.warning("Could not fetch field weather for Q&A: %s", w_err)

            return self._finalize_and_log(
                session_id=session_id,
                question=clean_q,
                resolved_question=resolved_q,
                answer=(
                    "Live weather forecasts require specific field coordinates or a registered field ID. "
                    "I cannot provide an unverified weather forecast without location data. "
                    "Please check your field's dedicated Weather tab in the dashboard or specify your Field ID "
                    "(e.g., FIELD_01) to view real-time Open-Meteo forecasts."
                ),
                category="weather_unsupported_without_location",
                sources=["Open-Meteo Agro-Meteorological Service"],
                is_grounded=True,
                llm_skipped=True,
                fallback_reason="missing_field_id_for_weather",
                disclaimer="Weather forecasts are not fabricated without verified GPS coordinates.",
            )

        # -------------------------------------------------------------
        # 3. Disambiguation: Can Fertilizer Cure Diseases? (Rule 4)
        # -------------------------------------------------------------
        if ("fertilizer cure" in q_lower or "cure disease with fertilizer" in q_lower or
            "fertilizer can cure" in q_lower or "does fertilizer cure" in q_lower or
            "can fertilizer treat" in q_lower or "can fertilizer cure" in q_lower):
            ans = (
                "**CRITICAL AGRICULTURAL FACT: Fertilizer alone does NOT cure plant diseases.**\n\n"
                "1. **Fertilizers Provide Nutrition, Not Antimicrobial Action**: Plant nutrients (N-P-K, zinc, silicon) support plant health and structural vigor, but they cannot kill invading fungi, bacteria, or viruses.\n"
                "2. **Excess Nitrogen (Urea) Worsens Disease**: Applying heavy doses of urea to 'green up' sick plants produces soft, succulent, water-congested tissues that drastically accelerate fungal and bacterial infection (especially Blast, Bacterial Leaf Blight, and Sheath Blight).\n"
                "3. **Role of Potassium and Silicon**: While not curatives, Potassium (MOP @ 15–20 kg/acre) and Silicon (Calcium Silicate Slag @ 400–800 kg/acre) strengthen epidermal cell walls, acting as physical barriers that slow disease progression.\n"
                "4. **Actionable Rule**: Always suspend or reduce nitrogen top-dressing upon early disease detection, maintain balanced potassium, and apply CIBRC-registered fungicides, bactericides, or bio-controls when economic threshold levels are reached."
            )
            return self._finalize_and_log(
                session_id=session_id,
                question=clean_q,
                resolved_question=resolved_q,
                answer=ans,
                category="agronomic_clarification",
                sources=["Paddy_Disease_Fertilizer_Pesticide_Advisory.md (ICAR-IIRR / IRRI RKB)"],
                is_grounded=True,
                llm_skipped=True,
            )

        # -------------------------------------------------------------
        # 4. Healthy Crop / Normal Class Chemical Inquiries (Rule 2 & 3)
        # -------------------------------------------------------------
        if ("healthy" in q_lower or "normal" in q_lower) and ("pesticide" in q_lower or "fungicide" in q_lower or "spray" in q_lower or "chemical" in q_lower):
            ans = (
                "**NO CHEMICAL PESTICIDE OR FUNGICIDE IS RECOMMENDED FOR HEALTHY PADDY LEAVES.**\n\n"
                "• **No disease detected.**\n"
                "• **Chemicals are Strictly Contraindicated**: Applying synthetic plant protection chemicals to a healthy crop that exhibits no disease symptoms or insect damage is unnecessary, wasteful, and harmful.\n"
                "• **Risks of Unnecessary Spraying**:\n"
                "  1. Destroys natural beneficial predators (spiders, predatory wasps, lady beetles) that keep pests in check.\n"
                "  2. Triggers secondary pest resurgence, notably destructive Brown Planthopper (BPH) outbreaks.\n"
                "  3. Increases input costs and causes chemical runoff into farm ecosystems.\n"
                "• **Recommended Action for Healthy Crops**: Focus on Good Agricultural Practices (GAP): balanced N-P-K nutrition (40:20:20 kg/acre in 3 splits), Alternate Wetting and Drying (AWD) water management, and weekly field scouting."
            )
            return self._finalize_and_log(
                session_id=session_id,
                question=clean_q,
                resolved_question=resolved_q,
                answer=ans,
                category="safe_crop_protection",
                sources=["Paddy_Disease_Fertilizer_Pesticide_Advisory.md (Healthy Rice Leaf — Normal Class)"],
                detected_disease="normal",
                is_grounded=True,
                llm_skipped=True,
            )

        # -------------------------------------------------------------
        # 5. Difference between Leaf Smut and False Smut
        # -------------------------------------------------------------
        if ("leaf smut" in q_lower and "false smut" in q_lower) or ("difference" in q_lower and ("smut" in q_lower)):
            ans = (
                "**Key Differences between Leaf Smut and False Smut in Paddy:**\n\n"
                "1. **Infected Plant Part**:\n"
                "   • **Leaf Smut (*Entyloma oryzae*)**: Strictly a **foliar leaf blade disease**. It never affects panicles or grains.\n"
                "   • **False Smut (*Ustilaginoidea virens*)**: Strictly a **floral/panicle disease**. It infects individual spikelets and transforms grains into large smut balls.\n\n"
                "2. **Visible Symptoms**:\n"
                "   • **Leaf Smut**: Produces small, slightly raised, angular to rectangular **lead-black spots (sori)** delimited by leaf veinlets on the leaf blades.\n"
                "   • **False Smut**: Spikelets swell into large, velvety **orange to dark greenish-black balls** covered in powdery chlamydospores that burst open on mature panicles.\n\n"
                "3. **Economic Impact & Management**:\n"
                "   • **Leaf Smut**: Typically appears late in the season and **rarely causes economic yield loss**. Routine chemical spraying is NOT required. Maintain balanced nutrition and plow stubble after harvest.\n"
                "   • **False Smut**: Directly destroys grain quality and causes sterility. Requires moderate nitrogen application, Alternate Wetting and Drying (AWD), and a protective foliar spray of Copper Oxychloride 50% WP @ 500 g/acre or Propiconazole 25% EC @ 200 ml/acre at the late boot stage before flowering."
            )
            return self._finalize_and_log(
                session_id=session_id,
                question=clean_q,
                resolved_question=resolved_q,
                answer=ans,
                category="disease_disambiguation",
                sources=[
                    "Paddy_Disease_Fertilizer_Pesticide_Advisory.md (Section 10 & 14)",
                    "False smut - IRRI Rice Knowledge Bank.pdf",
                ],
                is_grounded=True,
                llm_skipped=True,
            )

        # Explicit Leaf Smut Query
        if "leaf smut" in q_lower and "false smut" not in q_lower:
            smut_data = DISEASE_ADVISORY_DATA["leaf_smut"]
            ans = (
                "**Leaf Smut (*Entyloma oryzae*) Management in Paddy (ICAR-IIRR & SAU Guidelines):**\n\n"
                "• **Symptoms**: Small, slightly raised, angular lead-black spots strictly on the leaf blades delimited by veinlets. As lesions mature, the epidermis ruptures releasing black teliospores.\n"
                "• **Economic Importance**: Leaf Smut appears late in the growing season and **rarely causes economic yield loss**. Routine chemical spraying is **NOT required or recommended** under normal field conditions.\n"
                "• **Fertilizer Management**: Avoid excessive nitrogen top-dressing. Maintain balanced potassium nutrition to strengthen epidermal cell walls.\n"
                "• **Chemical Protection (Only if Severe Outbreak)**: If severe leaf drying threatens upper functional leaves during panicle emergence, State Agricultural Universities recommend:\n"
                "  - Mancozeb 75% WP @ 400–500 g per acre in 200 liters of water (PHI: 20 days), OR\n"
                "  - Copper Oxychloride 50% WP @ 500 g per acre in 200 liters of water.\n"
                "• **Cultural Sanitation**: Plow under rice stubble and straw thoroughly after harvest to destroy overwintering fungal teliospores."
            )
            return self._finalize_and_log(
                session_id=session_id,
                question=clean_q,
                resolved_question=resolved_q,
                answer=ans,
                category="disease_management",
                sources=["Paddy_Disease_Fertilizer_Pesticide_Advisory.md (Section 10: Leaf Smut)"],
                detected_disease="leaf_smut",
                is_grounded=True,
                llm_skipped=True,
            )

        # -------------------------------------------------------------
        # 6. Disease-Specific Fertilizer & Chemical Inquiries
        # -------------------------------------------------------------
        DISEASE_KEYWORD_MAP = {
            "bacterial panicle blight": "bacterial_panicle_blight",
            "bacterial_panicle_blight": "bacterial_panicle_blight",
            "panicle blight": "bacterial_panicle_blight",
            "panicle_blight": "bacterial_panicle_blight",
            "bpb": "bacterial_panicle_blight",
            "bacterial leaf blight": "bacterial_leaf_blight",
            "bacterial_leaf_blight": "bacterial_leaf_blight",
            "blb": "bacterial_leaf_blight",
            "bacterial leaf streak": "bacterial_leaf_streak",
            "bacterial_leaf_streak": "bacterial_leaf_streak",
            "leaf streak": "bacterial_leaf_streak",
            "leaf_streak": "bacterial_leaf_streak",
            "bls": "bacterial_leaf_streak",
            "sheath blight": "sheath_blight",
            "sheath_blight": "sheath_blight",
            "sheath": "sheath_blight",
            "yellow stem borer": "dead_heart",
            "stem borer": "dead_heart",
            "stem_borer": "dead_heart",
            "dead heart": "dead_heart",
            "dead_heart": "dead_heart",
            "whitehead": "dead_heart",
            "white head": "dead_heart",
            "downy mildew": "downy_mildew",
            "downy_mildew": "downy_mildew",
            "brown spot": "brown_spot",
            "brown_spot": "brown_spot",
            "rice hispa": "hispa",
            "hispa": "hispa",
            "leaf scald": "leaf_scald",
            "leaf_scald": "leaf_scald",
            "scald": "leaf_scald",
            "leaf smut": "leaf_smut",
            "leaf_smut": "leaf_smut",
            "rice blast": "blast",
            "blast": "blast",
            "neck blast": "blast",
            "node blast": "blast",
            "collar blast": "blast",
            "rice tungro": "tungro",
            "tungro": "tungro",
            "rtv": "tungro",
        }

        matched_disease = None
        for key in sorted(DISEASE_KEYWORD_MAP.keys(), key=len, reverse=True):
            if key in q_lower:
                matched_disease = DISEASE_KEYWORD_MAP[key]
                break

        if not matched_disease and "blight" in q_lower:
            if "sheath" in q_lower:
                matched_disease = "sheath_blight"
            elif "panicle" in q_lower:
                matched_disease = "bacterial_panicle_blight"
            else:
                matched_disease = "bacterial_leaf_blight"

        # If matched_disease not directly found, fallback to memory_disease, then explicit detected_disease
        if not matched_disease and memory_disease:
            matched_disease = memory_disease
        if not matched_disease and detected_disease and str(detected_disease).strip().lower() not in ("all", "none", "unknown", ""):
            from app.services.knowledge_base import normalize_disease_name
            norm_det = normalize_disease_name(str(detected_disease).strip())
            if norm_det and norm_det != "unknown":
                matched_disease = norm_det

        # Low confidence guardrail check (Section 8)
        if prediction_confidence is not None and prediction_confidence < 0.70:
            warning_msg = (
                f"[Uncertain Prediction Warning]: Model confidence is {round(prediction_confidence * 100, 1)}% (< 70%). "
                "Definitive chemical treatment is NOT recommended at this time. "
                "Because the diagnosis is uncertain, applying synthetic fungicides or pesticides may cause phytotoxicity, "
                "unnecessary expense, or fail to treat the actual disorder. Please confirm field symptoms with an extension officer."
            )
            return self._finalize_and_log(
                session_id=session_id,
                question=clean_q,
                resolved_question=resolved_q,
                answer=warning_msg,
                category="low_confidence_uncertainty",
                sources=[],
                detected_disease=matched_disease,
                prediction_confidence=prediction_confidence,
                is_grounded=True,
                llm_skipped=True,
                fallback_reason="low_prediction_confidence",
            )

        if matched_disease:
            adv_entry = DISEASE_ADVISORY_DATA.get(matched_disease)

            if adv_entry:
                is_explicit_fert = any(term in q_lower for term in [
                    "fertilizer", "fertilizers", "nutrient", "nutrients", "nutrition",
                    "urea", "potash", "potassium", "mop", "nitrogen", "phosphorus",
                    "npk", "fym", "manure"
                ])
                is_explicit_chem = any(term in q_lower for term in [
                    "pesticide", "fungicide", "chemical", "insecticide", "bactericide",
                    "spray", "spraying", "phi", "pre-harvest", "active ingredient"
                ])
                is_ambiguous_dose = any(term in q_lower for term in [
                    "dose per acre", "dose", "dosage", "quantity", "treatment", "medicine", "schedule"
                ])
                is_explicit_prevention = any(term in q_lower for term in [
                    "prevent", "prevention", "preventive", "avoid", "stop spread", "stop spreading",
                    "protect", "raakunda", "rakunda", "nivarana", "resistant variety", "seed treatment",
                    "cultural practice", "cultural control", "sanitation"
                ])
                is_explicit_symptoms = any(term in q_lower for term in [
                    "symptom", "symptoms", "sign", "signs", "identify", "what is this",
                    "about this disease", "lakshanalu", "gurinchi", "cause", "causal"
                ])

                # Check if user asks for dosage availability alternative
                if "dosage is not available" in q_lower or "chemical not available" in q_lower:
                    ans = (
                        f"If the primary recommended chemical formulation for {adv_entry['display_name']} is unavailable:\n"
                        f"1. Refer to the alternative CIBRC registered options in the verified advisory.\n"
                        f"2. Contact your local Krishi Vigyan Kendra (KVK) or Agriculture Extension Officer (AEO) for calibrated local substitutes.\n"
                        f"3. Never guess or apply unauthorized synthetic chemicals not approved for paddy."
                    )
                    return self._finalize_and_log(
                        session_id=session_id,
                        question=clean_q,
                        resolved_question=resolved_q,
                        answer=ans,
                        category="dosage_availability_guidance",
                        sources=[f"Paddy_Disease_Fertilizer_Pesticide_Advisory.md ({adv_entry['display_name']})"],
                        detected_disease=matched_disease,
                        is_grounded=True,
                        llm_skipped=True,
                    )

                # Case 1: Pure fertilizer question
                if is_explicit_fert and not is_explicit_chem:
                    f_mgmt = adv_entry["fertilizer_management"]
                    practices = "\n".join([f"• {p}" for p in f_mgmt["recommended_practice"]])
                    precautions = "\n".join([f"• {p}" for p in adv_entry["precautions"]])
                    sources = [f"Paddy_Disease_Fertilizer_Pesticide_Advisory.md ({adv_entry['display_name']})"]
                    deterministic_answer = (
                        f"**Fertilizer and Nutrient Management for {adv_entry['display_name']} (ICAR-IIRR Guidelines):**\n\n"
                        f"**Agronomic Role**: {f_mgmt['role_and_purpose']}\n\n"
                        f"**Recommended Practice & Per-Acre Quantities**:\n{practices}\n\n"
                        f"**Critical Precautions**:\n{precautions}\n\n"
                        f"**Important Caveat**: Fertilizer alone does NOT cure disease. Follow Soil Health Card recommendations for site-specific calibration."
                    )
                    return self._ground_with_llm_or_fallback(
                        question=clean_q,
                        resolved_question=resolved_q,
                        deterministic_answer=deterministic_answer,
                        retrieved_context=deterministic_answer,
                        category="disease_fertilizer_management",
                        sources=sources,
                        session_id=session_id,
                        disease_name=adv_entry["display_name"],
                        prediction_confidence=prediction_confidence,
                        inferred_topic="fertilizer",
                        language=language,
                    )

                # Case 2: Chemical management question
                if is_explicit_chem or (is_ambiguous_dose and not is_explicit_fert):
                    if matched_disease == "normal":
                        ans = (
                            "**NO CHEMICAL PESTICIDE OR FUNGICIDE IS RECOMMENDED FOR HEALTHY PADDY LEAVES.**\n\n"
                            "• **No disease detected.**\n"
                            "• **Chemicals are Strictly Contraindicated**: Applying synthetic fungicides or pesticides to a healthy crop causes unnecessary cost, harms beneficial predators, and can trigger pest resurgence.\n"
                            "• **Recommended Action**: Maintain balanced N-P-K nutrition, Alternate Wetting and Drying (AWD), and weekly field scouting."
                        )
                        return self._finalize_and_log(
                            session_id=session_id,
                            question=clean_q,
                            resolved_question=resolved_q,
                            answer=ans,
                            category="safe_crop_protection",
                            sources=["Paddy_Disease_Fertilizer_Pesticide_Advisory.md (Healthy Rice Leaf — Normal Class)"],
                            detected_disease="normal",
                            is_grounded=True,
                            llm_skipped=True,
                        )
                    c_mgmt = adv_entry["chemical_management"]
                    products_str = ""
                    compact_products = []
                    for p in c_mgmt.get("recommended_products", []):
                        products_str += (
                            f"• **{p['name']}** ({p['formulation']}):\n"
                            f"  - Dose per Acre: **{p['dose_per_acre']}**\n"
                            f"  - Dilution: {p['dilution']}\n"
                            f"  - Application Timing: {p['timing']}\n"
                            f"  - Pre-Harvest Interval (PHI): {p['phi']}\n\n"
                        )
                        compact_products.append(
                            f"- {p['name']}: {p['dose_per_acre']}; dilution {p['dilution']}; timing {p['timing']}; PHI {p['phi']}"
                        )
                    safety_str = "\n".join([f"• {s}" for s in adv_entry["safety_precautions"]])
                    compact_safety = "; ".join(adv_entry["safety_precautions"])
                    sources = [f"Paddy_Disease_Fertilizer_Pesticide_Advisory.md ({adv_entry['display_name']})"]
                    deterministic_answer = (
                        f"**Chemical Management for {adv_entry['display_name']} (CIBRC Approved Guidelines):**\n\n"
                        f"**Chemical Category**: {c_mgmt['category']}\n\n"
                        f"**Recommended Formulations & Dosages per Acre**:\n{products_str}"
                        f"**Application Instructions**: {c_mgmt.get('application_instructions', '')}\n\n"
                        f"**Safety Precautions**:\n{safety_str}"
                    )
                    llm_chemical_context = (
                        f"Chemical Management for {adv_entry['display_name']} ({c_mgmt['category']}):\n"
                        + "\n".join(compact_products)
                        + (f"\nInstructions: {c_mgmt.get('application_instructions', '')}" if c_mgmt.get("application_instructions") else "")
                        + f"\nSafety Precautions: {compact_safety}"
                    )
                    return self._ground_with_llm_or_fallback(
                        question=clean_q,
                        resolved_question=resolved_q,
                        deterministic_answer=deterministic_answer,
                        retrieved_context=llm_chemical_context,
                        category="disease_chemical_management",
                        sources=sources,
                        session_id=session_id,
                        disease_name=adv_entry["display_name"],
                        prediction_confidence=prediction_confidence,
                        inferred_topic="chemical",
                        language=language,
                    )

                # Case 3: Preventive & Cultural Management question
                if is_explicit_prevention and not is_explicit_chem and not is_explicit_fert:
                    prev_items = adv_entry.get("non_chemical_management") or adv_entry.get("prevention") or []
                    prec_items = adv_entry.get("precautions") or []
                    prev_str = "\n".join([f"• {p}" for p in prev_items])
                    prec_str = "\n".join([f"• {p}" for p in prec_items])
                    sources = [f"Paddy_Disease_Fertilizer_Pesticide_Advisory.md ({adv_entry['display_name']})"]
                    deterministic_answer = (
                        f"**Preventive Measures for {adv_entry['display_name']} (ICAR-IIRR & IRRI Guidelines):**\n\n"
                        f"**Non-Chemical & Cultural Prevention**:\n{prev_str}\n\n"
                        f"**Field Precautions**:\n{prec_str}"
                    ).strip()
                    return self._ground_with_llm_or_fallback(
                        question=clean_q,
                        resolved_question=resolved_q,
                        deterministic_answer=deterministic_answer,
                        retrieved_context=deterministic_answer,
                        category="disease_prevention_management",
                        sources=sources,
                        session_id=session_id,
                        disease_name=adv_entry["display_name"],
                        prediction_confidence=prediction_confidence,
                        inferred_topic="prevention",
                        language=language,
                    )

                # Case 4: Symptoms / Disease Information question
                if is_explicit_symptoms and not is_explicit_chem and not is_explicit_fert:
                    sources = [f"Paddy_Disease_Fertilizer_Pesticide_Advisory.md ({adv_entry['display_name']})"]
                    deterministic_answer = (
                        f"**Disease Information for {adv_entry['display_name']}:**\n\n"
                        f"• **Causal Organism**: {adv_entry.get('causal_organism', 'Verified pathogen')}\n"
                        f"• **Diagnostic Symptoms**: {adv_entry.get('summary', '')}"
                    ).strip()
                    return self._ground_with_llm_or_fallback(
                        question=clean_q,
                        resolved_question=resolved_q,
                        deterministic_answer=deterministic_answer,
                        retrieved_context=deterministic_answer,
                        category="disease_information",
                        sources=sources,
                        session_id=session_id,
                        disease_name=adv_entry["display_name"],
                        prediction_confidence=prediction_confidence,
                        inferred_topic="general",
                        language=language,
                    )

        # -------------------------------------------------------------
        # 7. Insufficient Information Detection (Blanket Fertilizer Request)
        # -------------------------------------------------------------
        is_insufficient_fert = any(re.search(pat, q_lower) for pat in INSUFFICIENT_FERTILIZER_PATTERNS)
        if is_insufficient_fert and not any(term in q_lower for term in ["schedule", "blast", "stage", "split"]):
            ans = (
                "To determine the exact fertilizer quantity for your field, additional details are required. "
                "Fertilizer dosage depends heavily on:\n"
                "1. Field size / acreage (hectares or acres).\n"
                "2. Rice variety duration (short, medium, or long duration; hybrid vs. inbred).\n"
                "3. Current crop growth stage (basal, active tillering, or panicle initiation).\n"
                "4. Recent soil test results for available Nitrogen, Phosphorus, Potassium, and Zinc.\n\n"
                "As a general standard for high-yielding varieties, the recommended framework is 40–48 kg N, "
                "20–24 kg P2O5, and 16–20 kg K2O per acre (100–120:50–60:40–50 kg/ha), applied in 3 splits. "
                "Please provide your crop's current stage and acreage to receive more specific guidance."
            )
            return self._finalize_and_log(
                session_id=session_id,
                question=clean_q,
                resolved_question=resolved_q,
                answer=ans,
                category="insufficient_information",
                sources=["General_Paddy_Fertilizer_Schedule.txt (ICAR-IIRR / IRRI Rice Knowledge Bank)"],
                is_grounded=True,
                llm_skipped=True,
                fallback_reason="insufficient_information_blanket_fertilizer",
                disclaimer="Blanket chemical dosages are avoided to protect soil health and crop safety.",
            )

        # -------------------------------------------------------------
        # 8. General Agronomic Topics (Schedule, Water/AWD, Growth GAP)
        # -------------------------------------------------------------
        if not matched_disease and ("fertilizer schedule" in q_lower or ("schedule" in q_lower and "fertilizer" in q_lower) or ("how much fertilizer" in q_lower and "acre" in q_lower)):
            deterministic_answer = (
                "**Standard Paddy Fertilizer Schedule (ICAR-IIRR / ANGRAU Guidelines for High-Yielding Varieties)**:\n"
                "Recommended Baseline: **40–48 kg N, 20–24 kg P2O5, 16–20 kg K2O per acre** (100–120:50–60:40–50 kg/ha).\n\n"
                "1. **Basal Application (At Final Puddling / Transplanting)**:\n"
                "   • 100% of recommended Phosphorus (SSP 125 kg/acre or DAP 50 kg/acre)\n"
                "   • 50% of recommended Potassium (MOP approx. 15–17 kg/acre)\n"
                "   • 25% to 33% of recommended Nitrogen (Urea approx. 25–30 kg/acre)\n"
                "   • Zinc Sulfate (ZnSO4 21%) @ **10 kg per acre** in zinc-deficient soils (apply separately from DAP).\n\n"
                "2. **Active Tillering Stage (20 to 25 Days After Transplanting - DAT)**:\n"
                "   • 33% to 50% of recommended Nitrogen (Urea approx. 30–35 kg/acre) top-dressed in drained field; re-flood after 24 hours.\n\n"
                "3. **Panicle Initiation Stage (40 to 45 DAT)**:\n"
                "   • Remaining 25% Nitrogen (Urea approx. 20–25 kg/acre)\n"
                "   • Remaining 50% Potassium (MOP approx. 15–17 kg/acre) to promote grain weight and prevent lodging.\n\n"
                "**Important Caveat**: This schedule is an indicative research benchmark. "
                "Fertilizer requirements are NOT universal and vary with soil fertility, variety duration, and season. "
                "Farmers must follow Site-Specific Nutrient Management (SSNM) based on a Soil Health Card or consult "
                "their local Krishi Vigyan Kendra (KVK) / Agricultural Extension Officer (AEO) for tailored field dosages."
            )
            sources = [
                "General_Paddy_Fertilizer_Schedule.txt (ICAR-IIRR)",
                "Paddy_Disease_Fertilizer_Pesticide_Advisory.md",
            ]
            return self._ground_with_llm_or_fallback(
                question=clean_q,
                resolved_question=resolved_q,
                deterministic_answer=deterministic_answer,
                retrieved_context=deterministic_answer,
                category="general_fertilizer_schedule",
                sources=sources,
                session_id=session_id,
                inferred_topic="fertilizer",
                language=language,
            )

        if "water" in q_lower and ("require" in q_lower or "how much" in q_lower or "irrigation" in q_lower):
            deterministic_answer = (
                "**Paddy Crop Water Requirements and Irrigation Management (IRRI & ICAR-NRRI Guidelines)**:\n\n"
                "• **Total Water Requirement**: A lowland transplanted rice crop requires approximately **1,200 mm to 1,400 mm** of water across its life cycle (including land soaking, puddling, evapotranspiration, and percolation).\n\n"
                "• **Stage-Wise Guidelines**:\n"
                "  1. **Transplanting to 7 DAT**: Keep shallow water of **2–3 cm** to prevent seedling shock and assist root establishment.\n"
                "  2. **Active Tillering (8–35 DAT)**: Maintain shallow water of **2–5 cm** to promote tiller growth and suppress weeds.\n"
                "  3. **Alternate Wetting and Drying (AWD)**: Allow water to recede to 15 cm below soil surface before re-irrigating to 5 cm depth. This saves 15–30% water without reducing yield.\n"
                "  4. **Flowering and Heading**: Keep continuous shallow standing water (3–5 cm). **Zero moisture stress** is permitted at flowering, as drought causes empty grains.\n"
                "  5. **Terminal Drainage**: Drain the field completely **10 to 14 days before harvest** for uniform ripening."
            )
            return self._ground_with_llm_or_fallback(
                question=clean_q,
                resolved_question=resolved_q,
                deterministic_answer=deterministic_answer,
                retrieved_context=deterministic_answer,
                category="water_management",
                sources=["Paddy_Water_Management_and_Irrigation.txt (IRRI & ICAR)"],
                session_id=session_id,
                inferred_topic="water",
                language=language,
            )

        if "nitrogen deficiency" in q_lower:
            deterministic_answer = (
                "**Nitrogen (N) Deficiency Management in Rice (IRRI RKB Guidelines)**:\n\n"
                "• **Symptoms**: Older (lower) leaves turn uniformly pale green to yellow starting from the tip backwards along the midrib. Whole plant is stunted with thin stems and severely reduced tillering.\n\n"
                "• **Immediate In-Season Correction**:\n"
                "  1. Top-dress **20 to 25 kg N per hectare** (approx. 45 to 55 kg Urea/ha or 18–22 kg Urea/acre) if the crop is at active tillering or panicle initiation.\n"
                "  2. For rapid emergency recovery, apply a **foliar spray of 1% to 2% urea solution** (10–20 g urea per liter of water) during early morning or late evening.\n\n"
                "• **Prevention**: Base fertilization on soil test recommendations or Leaf Color Chart (LCC), and apply nitrogen in 3 split doses."
            )
            return self._ground_with_llm_or_fallback(
                question=clean_q,
                resolved_question=resolved_q,
                deterministic_answer=deterministic_answer,
                retrieved_context=deterministic_answer,
                category="nutrient_deficiency",
                sources=["Paddy_Nutrient_Deficiency_Management.txt (IRRI RKB / ICAR-IIRR)"],
                session_id=session_id,
                inferred_topic="fertilizer",
                language=language,
            )

        if "improve" in q_lower and ("growth" in q_lower or "crop" in q_lower or "yield" in q_lower or "gap" in q_lower):
            deterministic_answer = (
                "**Good Agricultural Practices (GAP) to Maximize Paddy Crop Growth and Yield (IRRI & ICAR Guidelines)**:\n\n"
                "1. **Seed Quality & Treatment**: Use certified, high-germination (>85%) seeds. Treat with Carbendazim/Thiram (2 g/kg) or hot water (53°C for 10 min) to eradicate seed-borne diseases.\n"
                "2. **Optimal Seedling Age**: Transplant seedlings at **18–22 days old** (4-leaf stage). Overaged seedlings (>30 days) suffer severe transplant shock and reduced tillering.\n"
                "3. **Spacing & Plant Density**: Maintain **20 cm x 15 cm** spacing with 2–3 seedlings per hill planted shallowly (2–3 cm depth).\n"
                "4. **Balanced Split Nutrition**: Apply balanced N-P-K (40:20:20 kg/acre) in 3 splits (Basal, Tillering, Panicle Initiation). Avoid single heavy urea doses.\n"
                "5. **Water Management**: Practice Alternate Wetting and Drying (AWD) to aerate root systems, but maintain continuous standing water during flowering.\n"
                "6. **Timely Weed Control**: Keep the field weed-free during the critical 15–35 DAT window using a cono-weeder or recommended pre-emergence herbicide."
            )
            return self._ground_with_llm_or_fallback(
                question=clean_q,
                resolved_question=resolved_q,
                deterministic_answer=deterministic_answer,
                retrieved_context=deterministic_answer,
                category="crop_growth_practices",
                sources=["Paddy_Crop_Growth_and_Best_Management_Practices.txt (IRRI / ICAR)"],
                session_id=session_id,
                inferred_topic="general",
                language=language,
            )

        # -------------------------------------------------------------
        # 9. Semantic Vector Search with Step 10 Similarity Guardrail
        # -------------------------------------------------------------
        rag_top_k = max(1, min(config.RAG_TOP_K, 3))
        kb_res = retrieve_disease_knowledge(question=resolved_q, disease_name=matched_disease, top_k=rag_top_k)
        chunks = kb_res.get("chunks", [])

        if not chunks:
            kb_res = retrieve_disease_knowledge(question=resolved_q, disease_name=None, top_k=rag_top_k)
            chunks = kb_res.get("chunks", [])

        # Check retrieval similarity threshold (Section 3 & 4)
        threshold = config.RAG_SIMILARITY_THRESHOLD
        top_sim = chunks[0].get("similarity_score", 0.0) if chunks else 0.0

        if not chunks or (top_sim < threshold):
            fallback_reason = "no_documents_found" if not chunks else "low_retrieval_similarity"
            logger.info(
                "Retrieval guardrail triggered: chunks=%d, top_similarity=%.4f < threshold=%.2f. Skipping LLM.",
                len(chunks), top_sim, threshold
            )
            # Safe Fallback (Rule 1 & Rule 6)
            fallback_text = (
                "I don't have verified information on this (the verified agricultural knowledge base does not contain verified information for this specific query), "
                "please consult your local agriculture officer."
            )
            return self._finalize_and_log(
                session_id=session_id,
                question=clean_q,
                resolved_question=resolved_q,
                answer=fallback_text,
                category="unverified_knowledge",
                sources=[],
                is_grounded=False,
                llm_skipped=True,
                fallback_reason=fallback_reason,
                top_similarity=top_sim,
                disclaimer="Unverified agricultural answers are withheld for farmer safety.",
            )

        # Keep only unique relevant chunks above retrieval threshold (always retaining verified top chunk)
        filtered_chunks = []
        seen_texts = set()
        for idx, c in enumerate(chunks):
            c_text = (c.get("text") or "").strip()
            norm_c = " ".join(c_text.split()).lower()
            if not norm_c or norm_c in seen_texts:
                continue
            if idx == 0 or c.get("similarity_score", 0.0) >= threshold:
                seen_texts.add(norm_c)
                filtered_chunks.append(c)

        top_chunk = filtered_chunks[0]
        top_source = top_chunk.get("source_file", "IRRI Rice Knowledge Bank")
        sources_list = list(dict.fromkeys(f"{c.get('source_file')} ({c.get('disease')})" for c in filtered_chunks))
        combined_chunks_text = "\n\n---\n\n".join([(c.get("text") or "").strip() for c in filtered_chunks])
        snippet = top_chunk.get("text", "")[:450]

        deterministic_answer = (
            f"Based on authoritative agricultural publications ({top_source}):\n\n"
            f"{snippet}...\n\n"
            f"For field-specific application, calibrate recommendations with your local agricultural extension service (AEO/KVK) based on a Soil Health Card."
        )

        return self._ground_with_llm_or_fallback(
            question=clean_q,
            resolved_question=resolved_q,
            deterministic_answer=deterministic_answer.strip(),
            retrieved_context=combined_chunks_text,
            category="general_rag_retrieval",
            sources=sources_list,
            session_id=session_id,
            disease_name=matched_disease,
            prediction_confidence=prediction_confidence,
            language=language,
            top_similarity=top_chunk.get("similarity_score", 0.0),
            disclaimer="Information provided is grounded in verified ICAR-IIRR, CIBRC, and IRRI publications.",
        )


# Global helper function
def answer_farmer_question(
    question: str,
    field_id: Optional[str] = None,
    session_id: Optional[str] = None,
    detected_disease: Optional[str] = None,
    prediction_confidence: Optional[float] = None,
    language: str = "en",
) -> Dict[str, Any]:
    """
    Step 10 Helper: Evaluates a farmer's question and returns
    a fully structured, grounded agronomic response adhering to strict safety guardrails.
    """
    service = QAService.get_instance()
    return service.answer_question(
        question=question,
        field_id=field_id,
        session_id=session_id,
        detected_disease=detected_disease,
        prediction_confidence=prediction_confidence,
        language=language,
    )
