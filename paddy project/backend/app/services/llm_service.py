"""
Paddy Farming Assistant - Local LLM Service (Step 9)
Provides CPU-friendly local text generation using Ollama and Qwen2.5 3B Instruct.
Implements strict RAG grounding, safety guardrails against chemical/dosage hallucination,
connection/model verification, and graceful fallback to verified deterministic responses.
"""

import logging
import re
from typing import Dict, Any, List, Optional, Union
import httpx

from app import config

logger = logging.getLogger(__name__)

# Concise System Prompt enforcing RAG grounding, Step 10 Answer Rules, and agricultural safety
SYSTEM_PROMPT_EN = """Rice Farming Assistant. Answer ONLY from VERIFIED CONTEXT.
- Grounding: Use only retrieved facts. If absent, reply verbatim: "I don't have verified information on this, please consult your local agriculture officer."
- Diagnosis/Safety: Keep disease & confidence exact; if <70%, warn & withhold chemicals. Never invent chemicals, fertilizers, doses/acre, timings, PHI, brands, shops, or prices.
- Separation: Separate Fertilizer, Chemical, Preventive, and Safety advice; fertilizer never cures infection.
- Style: Reply concisely in 3-5 short bullets (<=90 words) preserving exact doses/PHI, ending verbatim: "This is guidance, not a substitute for expert advice."
"""

SYSTEM_PROMPT_TE = SYSTEM_PROMPT_EN + """
LANGUAGE INSTRUCTION:
Generate the response in clear, natural Telugu (తెలుగు), keeping chemical names, numbers, and per-acre units accurate, and end with verbatim: "This is guidance, not a substitute for expert advice."
"""



def is_telugu_text(text: str) -> bool:
    """Checks whether the text contains Telugu Unicode characters (0x0C00 - 0x0C7F)."""
    return bool(re.search(r"[\u0c00-\u0c7f]", text))


_TENGLISH_HINT_MAP = (
    ("ee disease", "the detected target disease"),
    ("em ", "what / which "),
    ("emi ", "what / which "),
    ("vadali", "should I use / apply"),
    ("vaadali", "should I use / apply"),
    ("veyali", "should I apply"),
    ("mandhu", "pesticide or medicine"),
    ("mandu", "pesticide or medicine"),
    ("entha", "how much quantity"),
    ("enni rojulu", "how many days"),
    ("gap ivvali", "days gap / interval / PHI"),
    ("raakunda", "to prevent it from occurring"),
    ("rakunda", "to prevent it from occurring"),
    ("cheyyali", "should I do"),
    ("healthy ga unda", "is this crop healthy"),
    ("ela", "how"),
)


def _build_tenglish_gloss(question: str) -> Optional[str]:
    """Provide a short English gloss when Romanized Telugu (Tenglish) terms appear."""
    lowered = f" {question.lower()} "
    matched = [f"'{k.strip()}' means '{v}'" for k, v in _TENGLISH_HINT_MAP if k in lowered]
    if not matched:
        return None
    return "; ".join(matched)


def _compact_context(text: str, max_chars: Optional[int] = None) -> str:
    """Normalizes excessive blank lines and bounds context length on a sentence boundary."""
    limit = max_chars if max_chars is not None else config.RAG_MAX_CONTEXT_CHARS
    cleaned = re.sub(r"\n{3,}", "\n\n", (text or "").strip())
    if len(cleaned) <= limit:
        return cleaned
    clipped = cleaned[:limit]
    last_break = max(clipped.rfind("\n"), clipped.rfind(". "))
    if last_break > int(limit * 0.6):
        clipped = clipped[: last_break + 1].rstrip()
    return clipped


def _build_http_client(base_url: str, timeout: float, connect_timeout: float) -> httpx.Client:
    """Creates a persistent httpx Client, forcing IPv4 when targeting localhost on Windows."""
    timeout_cfg = httpx.Timeout(timeout=timeout, connect=connect_timeout)
    lowered = base_url.lower()
    if "://localhost" in lowered or "://127.0.0.1" in lowered:
        transport = httpx.HTTPTransport(local_address="0.0.0.0")
        return httpx.Client(base_url=base_url, timeout=timeout_cfg, transport=transport)
    return httpx.Client(base_url=base_url, timeout=timeout_cfg)


class OllamaLLMService:
    """
    Ollama-powered local LLM service for CPU-friendly text generation.
    Orchestrates Qwen2.5 3B Instruct over retrieved agricultural context.
    """

    _instance: Optional["OllamaLLMService"] = None

    def __init__(
        self,
        base_url: Optional[str] = None,
        model_name: Optional[str] = None,
        timeout: Optional[float] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        num_ctx: Optional[int] = None,
        num_thread: Optional[int] = None,
        keep_alive: Optional[str] = None,
        connect_timeout: Optional[float] = None,
    ):
        self.base_url = (base_url or config.OLLAMA_BASE_URL).rstrip("/")
        self.model_name = model_name or config.OLLAMA_MODEL
        self.timeout = timeout if timeout is not None else config.LLM_REQUEST_TIMEOUT_SECONDS
        self.connect_timeout = (
            connect_timeout if connect_timeout is not None else config.LLM_CONNECT_TIMEOUT_SECONDS
        )
        self.temperature = temperature if temperature is not None else config.LLM_TEMPERATURE
        self.max_tokens = max_tokens if max_tokens is not None else config.LLM_MAX_TOKENS
        self.num_ctx = num_ctx if num_ctx is not None else config.LLM_NUM_CTX
        self.num_thread = num_thread if num_thread is not None else config.LLM_NUM_THREAD
        self.keep_alive = keep_alive or config.OLLAMA_KEEP_ALIVE
        self.client = _build_http_client(self.base_url, self.timeout, self.connect_timeout)
        self._last_conn_check_time: float = 0.0
        self._last_conn_result: Optional[Dict[str, Any]] = None
        self._conn_cache_ttl_seconds: float = 15.0
        self._warmed_runner_key: Optional[tuple] = None

    @classmethod
    def get_instance(cls) -> "OllamaLLMService":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def _build_chat_options(self, num_predict_override: Optional[int] = None) -> Dict[str, Any]:
        """Builds deterministic Ollama options kept identical across warmup/chat to reuse runners."""
        options: Dict[str, Any] = {
            "temperature": self.temperature,
            "num_predict": num_predict_override if num_predict_override is not None else self.max_tokens,
            "num_ctx": self.num_ctx,
            "top_p": 0.9,
        }
        if self.num_thread and self.num_thread > 0:
            options["num_thread"] = self.num_thread
        return options

    def is_model_loaded(self) -> bool:
        """Checks /api/ps to determine whether the configured model is currently pinned in memory."""
        try:
            resp = self.client.get("/api/ps", timeout=min(1.5, self.connect_timeout))
            if resp.status_code == 200:
                target_prefix = self.model_name.lower().split(":")[0]
                for item in resp.json().get("models", []):
                    name = (item.get("name") or "").lower()
                    if name == self.model_name.lower() or target_prefix in name:
                        return True
        except Exception:
            pass
        return False

    def warm_up(self, timeout: float = 60.0) -> bool:
        """Pre-loads the model runner with matching num_ctx/num_thread in Ollama memory."""
        conn = self.check_connection(force=True)
        if not conn.get("connected"):
            return False
        runner_key = (self.model_name, self.num_ctx, self.num_thread)
        if self._warmed_runner_key == runner_key and self.is_model_loaded():
            return True
        avail = self.check_model_availability()
        if not avail.get("available"):
            return False
        try:
            payload = {
                "model": self.model_name,
                "messages": [{"role": "user", "content": "ok"}],
                "stream": False,
                "keep_alive": self.keep_alive,
                "options": self._build_chat_options(num_predict_override=1),
            }
            resp = self.client.post("/api/chat", json=payload, timeout=timeout)
            if resp.status_code == 200:
                self._warmed_runner_key = runner_key
                return True
            return False
        except Exception as exc:
            logger.info("Ollama startup warm-up skipped/incomplete: %s", exc)
            return False

    def check_connection(self, force: bool = False) -> Dict[str, Any]:
        """
        Verifies whether the Ollama local daemon is running and reachable.
        Caches result for 15s to prevent latency spikes during high volume requests when offline.
        """
        import time
        now = time.time()
        if not force and self._last_conn_result is not None and (now - self._last_conn_check_time < self._conn_cache_ttl_seconds):
            return self._last_conn_result

        result: Dict[str, Any]
        try:
            resp = self.client.get("/api/tags", timeout=2.0)
            if resp.status_code == 200:
                self._warmed_runner_key = (self.model_name, self.num_ctx, self.num_thread)
                data = resp.json()
                models = [m.get("name") for m in data.get("models", [])]
                result = {
                    "connected": True,
                    "url": self.base_url,
                    "installed_models": models,
                    "error": None,
                }
            else:
                result = {
                    "connected": False,
                    "url": self.base_url,
                    "installed_models": [],
                    "error": f"Ollama daemon returned HTTP {resp.status_code}",
                }
        except httpx.ConnectError:
            result = {
                "connected": False,
                "url": self.base_url,
                "installed_models": [],
                "error": "Connection refused. Ollama daemon is not running on configured port.",
            }
        except httpx.TimeoutException:
            result = {
                "connected": False,
                "url": self.base_url,
                "installed_models": [],
                "error": f"Connection timed out connecting to {self.base_url}",
            }
        except Exception as err:
            result = {
                "connected": False,
                "url": self.base_url,
                "installed_models": [],
                "error": str(err),
            }

        self._last_conn_check_time = now
        self._last_conn_result = result
        return result

    def check_model_availability(self, model_name: Optional[str] = None) -> Dict[str, Any]:
        """
        Checks whether the specified model (default: qwen2.5:3b) is downloaded and available in Ollama.
        """
        target = (model_name or self.model_name).lower()
        conn = self.check_connection()
        if not conn.get("connected"):
            return {
                "available": False,
                "model": target,
                "connected": False,
                "installed_models": [],
                "error": conn.get("error"),
            }

        installed = [m.lower() for m in conn.get("installed_models", [])]
        # Match exact name (e.g. qwen2.5:3b) or base tag prefix
        matched = any(
            target == m or target in m or (target.split(":")[0] == m.split(":")[0] and "3b" in m)
            for m in installed
        )

        return {
            "available": matched,
            "model": target,
            "connected": True,
            "installed_models": conn.get("installed_models", []),
            "error": None if matched else f"Model '{target}' not found in local Ollama repository.",
        }

    def generate_grounded_answer(
        self,
        question: str,
        retrieved_context: str,
        disease_name: Optional[str] = None,
        retrieved_sources: Optional[List[str]] = None,
        language: str = "en",
    ) -> Dict[str, Any]:
        """
        Generates a grounded, farmer-friendly answer using Ollama and Qwen2.5 3B.
        Enforces factual grounding in retrieved_context.

        Returns:
            Dict with keys:
                - success: bool
                - answer: str
                - llm_used: bool
                - model: str
                - error: Optional[str]
        """
        clean_q = question.strip()
        if not clean_q:
            return {
                "success": False,
                "answer": "Please ask a question regarding your paddy crop.",
                "llm_used": False,
                "model": self.model_name,
                "error": "Empty question",
            }

        # Check Ollama connection
        conn = self.check_connection()
        if not conn.get("connected"):
            logger.info("Ollama is not connected: %s. Using deterministic fallback.", conn.get("error"))
            return {
                "success": False,
                "answer": None,
                "llm_used": False,
                "model": self.model_name,
                "error": conn.get("error"),
                "status": "ollama_unavailable",
            }

        # Check model availability
        avail = self.check_model_availability()
        if not avail.get("available"):
            logger.warning("Ollama model '%s' not available locally: %s", self.model_name, avail.get("error"))
            return {
                "success": False,
                "answer": None,
                "llm_used": False,
                "model": self.model_name,
                "error": avail.get("error"),
                "status": "model_not_available",
            }

        # Determine prompt language and compact context cleanly for faster CPU prefill
        is_te = (language.lower() in ("te", "telugu")) or is_telugu_text(clean_q)
        system_prompt = SYSTEM_PROMPT_TE if is_te else SYSTEM_PROMPT_EN
        compact_ctx = _compact_context(retrieved_context)

        tenglish_gloss = _build_tenglish_gloss(clean_q)
        hint_block = (
            f"\nTELUGU GLOSS: {tenglish_gloss} (answer in concise English using context above).\n"
            if tenglish_gloss
            else ""
        )
        user_prompt = (
            f"VERIFIED AGRICULTURAL CONTEXT:\n{compact_ctx}\n\n"
            f"TARGET: {disease_name or 'General Paddy Cultivation'}\n"
            f"QUESTION: {clean_q}\n"
            f"{hint_block}"
            f"Answer concisely from VERIFIED AGRICULTURAL CONTEXT only; never invent chemicals, doses, or prices."
        )

        try:
            payload = {
                "model": self.model_name,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "stream": False,
                "keep_alive": self.keep_alive,
                "options": self._build_chat_options(),
            }

            resp = self.client.post("/api/chat", json=payload, timeout=self.timeout)

            if resp.status_code == 200:
                self._warmed_runner_key = (self.model_name, self.num_ctx, self.num_thread)
                data = resp.json()
                msg = data.get("message", {})
                raw_answer = msg.get("content", "").strip()

                if raw_answer:
                    clean_answer = self._post_process_answer(raw_answer)
                    return {
                        "success": True,
                        "answer": clean_answer,
                        "llm_used": True,
                        "model": self.model_name,
                        "error": None,
                        "status": "success",
                    }

            logger.warning("Ollama returned non-200 or empty response: %s", resp.text)
            return {
                "success": False,
                "answer": None,
                "llm_used": False,
                "model": self.model_name,
                "error": f"Ollama HTTP {resp.status_code}: {resp.text[:200]}",
                "status": "error_fallback",
            }

        except httpx.TimeoutException:
            logger.warning("Ollama generation timed out after %s seconds.", self.timeout)
            return {
                "success": False,
                "answer": None,
                "llm_used": False,
                "model": self.model_name,
                "error": f"Generation timed out after {self.timeout}s on CPU",
                "status": "timeout",
            }
        except httpx.ConnectError as exc:
            self._last_conn_check_time = 0.0
            self._last_conn_result = None
            logger.warning("Ollama connection lost during chat generation: %s", exc)
            return {
                "success": False,
                "answer": None,
                "llm_used": False,
                "model": self.model_name,
                "error": str(exc),
                "status": "ollama_unavailable",
            }
        except Exception as exc:
            logger.error("Exception during Ollama answer generation: %s", exc)
            return {
                "success": False,
                "answer": None,
                "llm_used": False,
                "model": self.model_name,
                "error": str(exc),
                "status": "error_fallback",
            }

    def _post_process_answer(self, text: str) -> str:
        """
        Cleans and formats model response text for farmer readability.
        Enforces Rule 1 (canonical fallback) and Rule 6 (mandatory expert advice disclaimer).
        """
        # Remove common chat model artifact prefixes if present
        text = re.sub(r"^(Assistant|AI|Response):\s*", "", text, flags=re.IGNORECASE)
        # Ensure proper newline spacing after headers
        text = re.sub(r"(\*\*[^*]+\*\*):", r"\1:\n", text)
        clean = text.strip()

        # Rule 1 / Safe Fallback check
        fallback_markers = [
            "don't have verified information",
            "do not have verified information",
            "not have verified information",
            "does not contain verified information",
            "cannot find verified information",
        ]
        if any(marker in clean.lower() for marker in fallback_markers):
            return config.SAFE_FALLBACK_ANSWER

        # Rule 6 — Always Include the Expert Advice Disclaimer
        disclaimer = config.EXPERT_ADVICE_DISCLAIMER
        if disclaimer.lower() not in clean.lower():
            clean = f"{clean}\n\n{disclaimer}"

        return clean.strip()



# Global helper function
def generate_llm_answer(
    question: str,
    retrieved_context: str,
    disease_name: Optional[str] = None,
    retrieved_sources: Optional[List[str]] = None,
    language: str = "en",
) -> Dict[str, Any]:
    """
    Step 9 Helper: Evaluates farmer question against retrieved context using local Ollama LLM.
    """
    service = OllamaLLMService.get_instance()
    return service.generate_grounded_answer(
        question=question,
        retrieved_context=retrieved_context,
        disease_name=disease_name,
        retrieved_sources=retrieved_sources,
        language=language,
    )
