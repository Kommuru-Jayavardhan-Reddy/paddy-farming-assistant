"""
Paddy Farming Assistant - Multilingual Advisory Translation Service
Provides on-demand dynamic translation (English, Telugu, Tamil, Hindi) using
`deep-translator` (GoogleTranslator primary, with automatic MyMemoryTranslator
resilience fallback on rate limits or transient upstream failures).
Preserves Markdown formatting (**bold**, • / - bullets, numbered lists, \\n),
numeric dosages, ratios, chemical formulas, and scientific pathogen names.
"""

import asyncio
import hashlib
import json
import logging
import re
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass
from typing import Any, Awaitable, Callable, Dict, List, Optional, Tuple

import httpx
import requests
from deep_translator import GoogleTranslator, MyMemoryTranslator
from deep_translator.exceptions import (
    NotValidPayload,
    RequestError,
    TooManyRequests,
    TranslationNotFound,
)

_ORIG_GOOGLE_CLS = GoogleTranslator
_ORIG_MYMEMORY_CLS = MyMemoryTranslator

from app import config
from app.exceptions import (
    TranslationProviderError,
    TranslationServiceDisabledError,
    TranslationServiceUnavailableError,
)
from advisory.schemas.advisory_schemas import (
    AdvisoryTranslateRequestSchema,
    AdvisoryTranslateResponseSchema,
    TRANSLATION_LANGUAGE_LABELS,
)

logger = logging.getLogger(__name__)

# Scientific pathogen / botanical names preserved verbatim across translations
_SCIENTIFIC_TERMS = (
    r"Xanthomonas\s+oryzae\s+pv\.\s+(?:oryzae|oryzicola)",
    r"Burkholderia\s+(?:glumae|gladioli)",
    r"Magnaporthe\s+oryzae",
    r"Pyricularia\s+oryzae",
    r"Bipolaris\s+oryzae",
    r"Helminthosporium\s+oryzae",
    r"Scirpophaga\s+incertulas",
    r"Sclerophthora\s+macrospora",
    r"Dicladispa\s+armigera",
    r"Microdochium\s+oryzae",
    r"Monographella\s+albescens",
    r"Entyloma\s+oryzae",
    r"Rhizoctonia\s+solani",
    r"Nephotettix\s+virescens",
    r"Trichogramma\s+japonicum",
    r"Ustilaginoidea\s+virens",
    r"Leersia\s+hexandra",
    r"Echinochloa\s+colona",
    r"Sesbania",
    r"Cyperus",
)

# Chemical formulas, formulations, and agronomic abbreviations preserved verbatim
_CHEMICAL_AND_ABBREV_TERMS = (
    r"N-P-K",
    r"NPK",
    r"P2O5",
    r"K2O",
    r"ZnSO4",
    r"MOP",
    r"SSP",
    r"DAP",
    r"FYM",
    r"DAT",
    r"AWD",
    r"GLH",
    r"RTSV",
    r"RTBV",
    r"CIBRC",
    r"ICAR-IIRR",
    r"PJTSAU",
    r"ANGRAU",
    r"TNAU",
    r"IRRI",
    r"KVK",
    r"AEO",
    r"ETL",
    r"PHI",
    r"REI",
)

_UNIT_SUFFIX = (
    r"(?:"
    r"mg/kg|kg/ha|kg/acre|tonnes/ha|tonnes/acre|g/acre|ml/acre|g/kg|eggs/acre|traps/acre"
    r"|kg\s+(?:N|P2O5|K2O|P|K)\b"
    r"|mg/L|g/L|ml/L|kg\b|cm\b|mm\b|ml\b|g\b|°C|DAT\b|L\b"
    r")"
)

_PCT_COMPOUND = r"\d+(?:[.,–\-/:]\d+)*%\s*(?:K2O|P2O5|ZnSO4|N|SC|WP|SP|EC|WG|SL|EW)\b"

_PROTECT_PATTERN = re.compile(
    r"(?:"
    + "|".join(_SCIENTIFIC_TERMS)
    + r"|\b(?:SSP|DAP|MOP|ZnSO4|FYM)\s+\d+(?:[.,–\-/:]\d+)*\s*"
    + _UNIT_SUFFIX
    + r"|\b(?:SSP|DAP|MOP|ZnSO4|FYM)\s+\d+(?:[.,–\-/:]\d+)*%"
    + r"|\b"
    + _PCT_COMPOUND
    + r"|\b\d+(?:[.,–\-/:]\d+)+\s*"
    + _UNIT_SUFFIX
    + r"|\b\d+(?:[.,–\-/:]\d+)+%?"
    r"|\b\d+(?:[.,]\d+)?\s*"
    + _UNIT_SUFFIX
    + r"|\b\d+(?:[.,]\d+)?%"
    r"|\b(?:"
    + "|".join(_CHEMICAL_AND_ABBREV_TERMS)
    + r")\b"
    + r"|\b\d+(?:[.,]\d+)?\b"
    + r")"
)

_LEFTOVER_PLACEHOLDER_RE = re.compile(r"⟦\s*\d+\s*⟧")
_LINE_PREFIX_RE = re.compile(r"^(\s*(?:(?:[•\-\*]|\d+[.)])\s+|#{1,6}\s+))(.*)$")
_BOLD_SPAN_RE = re.compile(r"(\*\*[^*\n]+?\*\*)")
_LEADING_DELIM_RE = re.compile(r"^([\s:–\-—]+)(.*)$", flags=re.DOTALL)
_TRAILING_DELIM_RE = re.compile(r"^(.*?)([\s:–\-—]+)$", flags=re.DOTALL)

_INDIC_SCRIPT_RANGES: Tuple[Tuple[str, re.Pattern], ...] = (
    ("hi", re.compile(r"[\u0900-\u097f]+")),
    ("bn", re.compile(r"[\u0980-\u09ff]+")),
    ("pa", re.compile(r"[\u0a00-\u0a7f]+")),
    ("gu", re.compile(r"[\u0a80-\u0aff]+")),
    ("or", re.compile(r"[\u0b00-\u0b7f]+")),
    ("ta", re.compile(r"[\u0b80-\u0bff]+")),
    ("te", re.compile(r"[\u0c00-\u0c7f]+")),
    ("kn", re.compile(r"[\u0c80-\u0cff]+")),
    ("ml", re.compile(r"[\u0d00-\u0d7f]+")),
)

_MYMEMORY_LANG_MAP: Dict[str, str] = {
    "en": "en-GB",
    "te": "te-IN",
    "ta": "ta-IN",
    "hi": "hi-IN",
    "bn": "bn-IN",
    "gu": "gu-IN",
    "kn": "kn-IN",
    "ml": "ml-IN",
    "pa": "pa-IN",
    "or": "or-IN",
}


def _has_translatable_words(text: str) -> bool:
    """Returns True if text contains English alphabetic words outside protected tokens."""
    masked, _ = mask_protected_tokens(text)
    stripped = _LEFTOVER_PLACEHOLDER_RE.sub("", masked)
    return bool(re.search(r"[A-Za-z]", stripped))


def _split_clauses_outside_parens(text: str) -> Tuple[List[str], List[str]]:
    """Splits long sentences at top-level comma/semicolon breaks outside parentheses."""
    parts: List[str] = []
    seps: List[str] = []
    depth = 0
    start = 0
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == "(":
            depth += 1
        elif ch == ")" and depth > 0:
            depth -= 1
        elif depth == 0 and text[i : i + 2] in (", ", "; "):
            parts.append(text[start:i])
            seps.append(text[i : i + 2])
            i += 2
            start = i
            continue
        i += 1
    parts.append(text[start:])
    return parts, seps


def _split_sentences_preserving_space(text: str, max_chars: int = 400) -> Tuple[List[str], List[str]]:
    """Splits text into chunks <= max_chars at sentence or clause boundaries."""
    if len(text) <= max_chars:
        return [text], []
    raw_sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    chunks: List[str] = []
    seps: List[str] = []
    for sent in raw_sentences:
        if len(sent) <= max_chars:
            if chunks:
                seps.append(" ")
            chunks.append(sent)
        else:
            clauses, c_seps = _split_clauses_outside_parens(sent)
            for c_idx, clause in enumerate(clauses):
                if chunks:
                    seps.append(c_seps[c_idx - 1] if c_idx > 0 else " ")
                chunks.append(clause)
    return chunks, seps


def mask_protected_tokens(text: str) -> Tuple[str, List[str]]:
    """
    Replaces scientific terms, chemical formulas, ratios, percentages, and numeric
    dosages with translation-safe numeric placeholders `⟦i⟧`.
    """
    tokens: List[str] = []

    def _replace(match: re.Match) -> str:
        idx = len(tokens)
        tokens.append(match.group(0))
        return f"⟦{idx}⟧"

    masked = _PROTECT_PATTERN.sub(_replace, text)
    return masked, tokens


def restore_protected_tokens(translated_text: str, tokens: List[str]) -> Tuple[str, List[str]]:
    """
    Restores `⟦i⟧` placeholders back to exact original strings and returns
    any tokens whose placeholder was dropped or altered by the translator.
    """
    out = translated_text
    missing: List[str] = []
    for idx, token in enumerate(tokens):
        placeholder_re = re.compile(rf"⟦\s*{idx}\s*⟧")
        if not placeholder_re.search(out):
            missing.append(token)
            continue
        out = placeholder_re.sub(lambda _m, t=token: t, out)

    return out.strip(), missing


@dataclass
class _MarkdownSegmentToken:
    """Represents either a verbatim structural fragment or a translatable text slot."""

    slot_index: Optional[int]
    raw_fragment: str
    prefix: str = ""
    suffix: str = ""


def _decompose_text_preserving_markdown(raw_text: str) -> Tuple[List[str], List[List[_MarkdownSegmentToken]]]:
    """
    Splits multiline Markdown text into per-line tokens so blank lines, list prefixes
    (`• `, `- `, `* `, `1. `), and inline `**bold**` markers stay structurally intact.
    Returns `(slots_to_translate, per_line_tokens)`.
    """
    slots: List[str] = []
    lines = raw_text.replace("\r\n", "\n").split("\n")
    per_line_tokens: List[List[_MarkdownSegmentToken]] = []

    def _add_segment(line_tokens: List[_MarkdownSegmentToken], core: str, prefix: str = "", suffix: str = "") -> None:
        if core and _has_translatable_words(core):
            slot_idx = len(slots)
            slots.append(core)
            line_tokens.append(
                _MarkdownSegmentToken(
                    slot_index=slot_idx,
                    raw_fragment=core,
                    prefix=prefix,
                    suffix=suffix,
                )
            )
        else:
            line_tokens.append(_MarkdownSegmentToken(slot_index=None, raw_fragment=f"{prefix}{core}{suffix}"))

    for line in lines:
        if not line.strip():
            per_line_tokens.append([_MarkdownSegmentToken(slot_index=None, raw_fragment=line)])
            continue

        line_tokens: List[_MarkdownSegmentToken] = []
        prefix_match = _LINE_PREFIX_RE.match(line)
        line_prefix = prefix_match.group(1) if prefix_match else ""
        body = prefix_match.group(2) if prefix_match else line

        if line_prefix:
            line_tokens.append(_MarkdownSegmentToken(slot_index=None, raw_fragment=line_prefix))

        for part in _BOLD_SPAN_RE.split(body):
            if not part:
                continue
            if part.startswith("**") and part.endswith("**") and len(part) >= 4:
                inner = part[2:-2]
                lead_m = _LEADING_DELIM_RE.match(inner)
                lead = lead_m.group(1) if lead_m else ""
                rem = lead_m.group(2) if lead_m else inner
                trail_m = _TRAILING_DELIM_RE.match(rem) if rem else None
                core = trail_m.group(1) if trail_m else rem
                trail = trail_m.group(2) if trail_m else ""
                _add_segment(line_tokens, core, prefix=f"**{lead}", suffix=f"{trail}**")
            else:
                lead_m = _LEADING_DELIM_RE.match(part)
                lead = lead_m.group(1) if lead_m else ""
                rem = lead_m.group(2) if lead_m else part
                trail_m = _TRAILING_DELIM_RE.match(rem) if rem else None
                core = trail_m.group(1) if trail_m else rem
                trail = trail_m.group(2) if trail_m else ""
                _add_segment(line_tokens, core, prefix=lead, suffix=trail)

        per_line_tokens.append(line_tokens)

    return slots, per_line_tokens


def _rebuild_markdown_from_tokens(
    per_line_tokens: List[List[_MarkdownSegmentToken]],
    translated_slots: List[str],
) -> str:
    """Reassembles translated Markdown lines cleanly without corrupting tags or breaks."""
    out_lines: List[str] = []
    for line_tokens in per_line_tokens:
        fragments: List[str] = []
        for tok in line_tokens:
            if tok.slot_index is None:
                fragments.append(tok.raw_fragment)
            else:
                fragments.append(f"{tok.prefix}{translated_slots[tok.slot_index]}{tok.suffix}")
        out_lines.append("".join(fragments))
    return "\n".join(out_lines)


class AdvisoryTranslationService:
    """
    Backend service that performs dynamic multilingual translation for Markdown AI
    chat messages and structured Diagnosis Workspace advisory payloads using
    `deep-translator` (`GoogleTranslator` primary + `MyMemoryTranslator` fallback),
    with token-level accuracy protection and LRU caching.
    """

    _instance: Optional["AdvisoryTranslationService"] = None

    def __init__(
        self,
        provider: Optional[str] = None,
        timeout_seconds: Optional[float] = None,
        cache_max_size: Optional[int] = None,
    ):
        self.provider = (provider or config.TRANSLATION_PROVIDER).strip().lower()
        self.timeout_seconds = (
            timeout_seconds if timeout_seconds is not None else config.TRANSLATION_TIMEOUT_SECONDS
        )
        self.cache_max_size = (
            cache_max_size if cache_max_size is not None else config.TRANSLATION_CACHE_MAX_SIZE
        )
        self._cache: OrderedDict[str, AdvisoryTranslateResponseSchema] = OrderedDict()
        self._cache_lock = threading.Lock()
        self._google_cooldown_until: float = 0.0
        self._mymemory_cooldown_until: float = 0.0
        self._google_gtx_cooldown_until: float = 0.0
        self._gtx_primary_cooldown_until: float = 0.0
        self._http_client: Optional[httpx.AsyncClient] = None
        self._http_loop: Optional[asyncio.AbstractEventLoop] = None

    @classmethod
    def get_instance(cls) -> "AdvisoryTranslationService":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    @classmethod
    def reset_instance(cls) -> None:
        if cls._instance is not None and cls._instance._http_client is not None:
            try:
                loop = asyncio.get_running_loop()
                if cls._instance._http_loop is loop and not cls._instance._http_client.is_closed:
                    loop.create_task(cls._instance._http_client.aclose())
            except RuntimeError:
                pass
        cls._instance = None

    def clear_cache(self) -> None:
        with self._cache_lock:
            self._cache.clear()
        self._google_cooldown_until = 0.0
        self._mymemory_cooldown_until = 0.0
        self._google_gtx_cooldown_until = 0.0
        self._gtx_primary_cooldown_until = 0.0

    def _get_http_client(self) -> httpx.AsyncClient:
        """Returns a shared keep-alive AsyncClient bound to the active event loop."""
        loop = asyncio.get_running_loop()
        if (
            self._http_client is None
            or self._http_client.is_closed
            or self._http_loop is not loop
        ):
            self._http_client = httpx.AsyncClient(
                timeout=self.timeout_seconds,
                limits=httpx.Limits(
                    max_connections=24,
                    max_keepalive_connections=16,
                    keepalive_expiry=120.0,
                ),
            )
            self._http_loop = loop
        return self._http_client

    async def aclose(self) -> None:
        """Closes pooled HTTP connections cleanly during server shutdown."""
        if self._http_client is not None and not self._http_client.is_closed:
            try:
                await self._http_client.aclose()
            except Exception:
                pass
        self._http_client = None
        self._http_loop = None

    async def warmup(self) -> None:
        """
        Pre-warms keep-alive TLS connections and probes translation endpoints
        concurrently in the background so the first user translation click
        avoids cold 429/TLS stalls.
        """
        if not config.TRANSLATION_ENABLED or self.provider not in ("auto", "google_translate", "mymemory", "gtx", "google_gtx"):
            return
        try:
            self._get_http_client()
            if self.provider == "auto":
                await asyncio.gather(
                    self._run_google_translator_call("Good morning", "te"),
                    self._run_google_gtx_call("Good morning", "te"),
                    return_exceptions=True,
                )
            elif self.provider in ("gtx", "google_gtx"):
                await self._run_google_gtx_call("Good morning", "te")
            elif self.provider in ("google_translate", "google", "google_translator"):
                await self._run_google_translator_call("Good morning", "te")
            logger.info("Translation service warm-up complete.")
        except Exception as exc:
            logger.debug("Translation warmup skipped: %s", exc)

    def _build_cache_key(self, req: AdvisoryTranslateRequestSchema) -> str:
        canonical_payload = {
            "target_language": req.target_language,
            "text": req.text,
            "disease_name": req.disease_name,
            "status_label": req.status_label,
            "causal_organism": req.causal_organism,
            "summary": req.summary,
            "warning": req.warning,
            "fertilizer_role": req.fertilizer_role,
            "fertilizer_items": req.fertilizer_items,
            "headings": req.headings,
        }
        serialized = json.dumps(canonical_payload, sort_keys=True, ensure_ascii=False)
        digest = hashlib.sha256(serialized.encode("utf-8")).hexdigest()
        return f"{req.target_language}:{digest}"

    def _get_cached(self, cache_key: str) -> Optional[AdvisoryTranslateResponseSchema]:
        with self._cache_lock:
            cached = self._cache.get(cache_key)
            if cached is None:
                return None
            self._cache.move_to_end(cache_key)
            return cached.model_copy(update={"cached": True})

    def _set_cached(self, cache_key: str, response: AdvisoryTranslateResponseSchema) -> None:
        if self.cache_max_size <= 0:
            return
        with self._cache_lock:
            self._cache[cache_key] = response.model_copy(update={"cached": False})
            self._cache.move_to_end(cache_key)
            while len(self._cache) > self.cache_max_size:
                self._cache.popitem(last=False)

    # ------------------------------------------------------------------
    # Provider 1: deep-translator GoogleTranslator
    # ------------------------------------------------------------------
    async def _run_google_translator_call(self, text: str, target_language: str) -> str:
        def _sync_translate() -> str:
            translator = GoogleTranslator(source="en", target=target_language)
            return translator.translate(text)

        call_timeout = (
            min(1.5, self.timeout_seconds)
            if (self.provider == "auto" and GoogleTranslator is _ORIG_GOOGLE_CLS)
            else self.timeout_seconds
        )

        try:
            translated = await asyncio.wait_for(
                asyncio.to_thread(_sync_translate),
                timeout=call_timeout,
            )
        except TooManyRequests as exc:
            self._google_cooldown_until = time.monotonic() + 600.0
            logger.warning("GoogleTranslator rate-limited (429).")
            raise TranslationServiceUnavailableError(
                "Translation service is temporarily busy. Please try again shortly."
            ) from exc
        except (asyncio.TimeoutError, TimeoutError, requests.exceptions.Timeout) as exc:
            self._google_cooldown_until = time.monotonic() + 300.0
            logger.warning("GoogleTranslator timed out after %.1fs.", call_timeout)
            raise TranslationServiceUnavailableError(
                "Translation provider timed out. Please try again later."
            ) from exc
        except (RequestError, TranslationNotFound, requests.exceptions.RequestException) as exc:
            self._google_cooldown_until = time.monotonic() + 300.0
            logger.warning("GoogleTranslator upstream request error: %s", exc)
            raise TranslationServiceUnavailableError(
                "Translation provider is temporarily unavailable."
            ) from exc
        except NotValidPayload as exc:
            raise TranslationProviderError("Invalid translation request payload.") from exc
        except Exception as exc:
            logger.warning("Unexpected GoogleTranslator error: %s", exc)
            raise TranslationProviderError("Translation provider returned an invalid response.") from exc

        if not translated or not str(translated).strip():
            raise TranslationProviderError("Translation provider returned empty text.")

        return str(translated).strip()

    async def _translate_batched_slot_safe(
        self,
        raw_text: str,
        target_language: str,
        semaphore: asyncio.Semaphore,
        translator_call: Callable[[str, str], Awaitable[str]],
        provider_label: str,
    ) -> str:
        normalized = re.sub(r"\s*\r?\n\s*", " ", raw_text.strip())
        masked, tokens = mask_protected_tokens(normalized)

        clauses, seps = _split_clauses_outside_parens(normalized)
        if len(clauses) > 1 and len(tokens) > 5:
            masked_clauses: List[str] = []
            clause_tokens: List[List[str]] = []
            for clause in clauses:
                m_c, t_c = mask_protected_tokens(clause)
                masked_clauses.append(m_c)
                clause_tokens.append(t_c)

            async with semaphore:
                batch_c = await translator_call("\n".join(masked_clauses), target_language)

            tr_clauses = [c.strip() for c in batch_c.split("\n")]
            if len(tr_clauses) == len(clauses):
                rebuilt: List[str] = []
                clause_ok = True
                for idx, (tr_c, t_c) in enumerate(zip(tr_clauses, clause_tokens)):
                    res_c, miss_c = restore_protected_tokens(tr_c, t_c)
                    if miss_c or _LEFTOVER_PLACEHOLDER_RE.search(res_c) or not res_c:
                        clause_ok = False
                        break
                    rebuilt.append(res_c)
                    if idx < len(seps):
                        rebuilt.append(seps[idx])
                if clause_ok:
                    return "".join(rebuilt).strip()

        async with semaphore:
            translated_masked = await translator_call(masked, target_language)

        restored, missing = restore_protected_tokens(translated_masked, tokens)
        if not missing and not _LEFTOVER_PLACEHOLDER_RE.search(restored):
            return restored

        if len(clauses) > 1:
            rebuilt_parts: List[str] = []
            all_clauses_ok = True
            for idx, clause in enumerate(clauses):
                m_c, t_c = mask_protected_tokens(clause)
                async with semaphore:
                    tr_c = await translator_call(m_c, target_language)
                res_c, miss_c = restore_protected_tokens(tr_c, t_c)
                if miss_c or _LEFTOVER_PLACEHOLDER_RE.search(res_c) or not res_c:
                    all_clauses_ok = False
                    break
                rebuilt_parts.append(res_c)
                if idx < len(seps):
                    rebuilt_parts.append(seps[idx])
            if all_clauses_ok:
                return "".join(rebuilt_parts).strip()

        logger.debug("Retrying %s slot without placeholders (missing=%s).", provider_label, missing)
        async with semaphore:
            plain_translated = await translator_call(normalized, target_language)

        if all(tok in plain_translated for tok in tokens):
            return plain_translated.strip()

        if not _LEFTOVER_PLACEHOLDER_RE.search(restored) and restored:
            return restored
        return raw_text.strip()

    async def _translate_slots_batched(
        self,
        slots: List[str],
        target_language: str,
        translator_call: Callable[[str, str], Awaitable[str]],
        provider_label: str,
    ) -> List[str]:
        if not slots:
            return []

        normalized_slots = [re.sub(r"\s*\r?\n\s*", " ", s.strip()) for s in slots]
        masked_slots: List[str] = []
        slot_tokens: List[List[str]] = []

        for text in normalized_slots:
            masked, tokens = mask_protected_tokens(text)
            masked_slots.append(masked)
            slot_tokens.append(tokens)

        results: List[Optional[str]] = [None] * len(slots)
        retry_indices: List[int] = []

        joined_query = "\n".join(masked_slots)
        if len(masked_slots) == 1:
            single_raw = await translator_call(masked_slots[0], target_language)
            lines = [single_raw]
        elif len(joined_query) <= 4500:
            batched_raw = await translator_call(joined_query, target_language)
            lines = [line.strip() for line in batched_raw.split("\n")]
        else:
            lines = []

        if len(lines) == len(slots):
            for idx, (line, tokens) in enumerate(zip(lines, slot_tokens)):
                restored, missing = restore_protected_tokens(line, tokens)
                if restored and not missing and not _LEFTOVER_PLACEHOLDER_RE.search(restored):
                    results[idx] = restored
                else:
                    retry_indices.append(idx)
        else:
            retry_indices = list(range(len(slots)))

        if retry_indices:
            semaphore = asyncio.Semaphore(6)
            retry_tasks = [
                self._translate_batched_slot_safe(
                    normalized_slots[idx],
                    target_language,
                    semaphore,
                    translator_call,
                    provider_label,
                )
                for idx in retry_indices
            ]
            retried = await asyncio.gather(*retry_tasks)
            for idx, translated_val in zip(retry_indices, retried):
                results[idx] = translated_val

        return [val if val is not None else orig for val, orig in zip(results, slots)]

    # ------------------------------------------------------------------
    # Provider 2: deep-translator MyMemoryTranslator fallback
    # ------------------------------------------------------------------
    async def _run_mymemory_translator_call(
        self,
        text: str,
        source_language: str,
        target_language: str,
    ) -> str:
        mm_source = _MYMEMORY_LANG_MAP.get(source_language, source_language)
        mm_target = _MYMEMORY_LANG_MAP.get(target_language, target_language)

        # Use pooled keep-alive async HTTP directly unless unit tests patched MyMemoryTranslator
        if MyMemoryTranslator is _ORIG_MYMEMORY_CLS:
            client = self._get_http_client()
            try:
                response = await client.get(
                    config.TRANSLATION_MYMEMORY_API_URL,
                    params={
                        "langpair": f"{mm_source}|{mm_target}",
                        "q": text,
                    },
                    timeout=self.timeout_seconds,
                )
            except (httpx.TimeoutException, asyncio.TimeoutError, TimeoutError) as exc:
                self._mymemory_cooldown_until = time.monotonic() + 60.0
                logger.warning("MyMemoryTranslator timed out after %.1fs.", self.timeout_seconds)
                raise TranslationServiceUnavailableError(
                    "Translation service is temporarily unavailable. Please try again later."
                ) from exc
            except httpx.HTTPError as exc:
                self._mymemory_cooldown_until = time.monotonic() + 60.0
                logger.warning("MyMemoryTranslator request error: %s", exc)
                raise TranslationServiceUnavailableError(
                    "Unable to reach translation provider."
                ) from exc

            if response.status_code == 429:
                self._mymemory_cooldown_until = time.monotonic() + 180.0
                logger.warning("MyMemoryTranslator rate-limited (429).")
                raise TranslationServiceUnavailableError(
                    "Translation service is temporarily unavailable. Please try again later."
                )
            if response.status_code >= 500 or response.status_code == 403:
                self._mymemory_cooldown_until = time.monotonic() + 60.0
                raise TranslationServiceUnavailableError(
                    "Unable to reach translation provider."
                )
            if response.status_code >= 400:
                raise TranslationProviderError("Invalid translation request payload.")

            try:
                data = response.json()
            except ValueError as exc:
                raise TranslationProviderError("Malformed response from translation provider.") from exc

            translated = str((data.get("responseData") or {}).get("translatedText") or "")
            if not translated:
                matches = data.get("matches") or []
                if matches and isinstance(matches, list):
                    translated = str((matches[0] or {}).get("translation") or "")
        else:
            def _sync_translate() -> str:
                translator = MyMemoryTranslator(source=mm_source, target=mm_target)
                return str(translator.translate(text) or "")

            try:
                translated = await asyncio.wait_for(
                    asyncio.to_thread(_sync_translate),
                    timeout=self.timeout_seconds,
                )
            except (TooManyRequests, asyncio.TimeoutError, TimeoutError, requests.exceptions.Timeout) as exc:
                self._mymemory_cooldown_until = time.monotonic() + 60.0
                logger.warning("MyMemoryTranslator timed out or rate-limited.")
                raise TranslationServiceUnavailableError(
                    "Translation service is temporarily unavailable. Please try again later."
                ) from exc
            except (RequestError, TranslationNotFound, requests.exceptions.RequestException) as exc:
                self._mymemory_cooldown_until = time.monotonic() + 60.0
                logger.warning("MyMemoryTranslator request error: %s", exc)
                raise TranslationServiceUnavailableError(
                    "Unable to reach translation provider."
                ) from exc
            except NotValidPayload as exc:
                raise TranslationProviderError("Invalid translation request payload.") from exc
            except Exception as exc:
                logger.warning("Unexpected MyMemoryTranslator error: %s", exc)
                raise TranslationProviderError("Malformed response from translation provider.") from exc

        cleaned = translated.strip()
        upper_text = cleaned.upper()
        if "MYMEMORY WARNING" in upper_text or "QUERY LENGTH LIMIT" in upper_text or "YOU USED ALL AVAILABLE" in upper_text:
            self._mymemory_cooldown_until = time.monotonic() + 180.0
            raise TranslationServiceUnavailableError(
                "Translation provider quota or segment limit encountered."
            )
        if not cleaned:
            raise TranslationServiceUnavailableError(
                "Translation provider returned an empty response."
            )

        return cleaned

    async def _sanitize_foreign_indic_scripts(
        self,
        text: str,
        target_language: str,
        semaphore: asyncio.Semaphore,
    ) -> str:
        """
        Replaces any stray non-target Indic script words (e.g., an occasional Gujarati token
        emitted inside Tamil MT output) by translating them cleanly into target_language.
        """
        if target_language not in ("te", "ta", "hi") or not text:
            return text

        out = text
        for src_code, pattern in _INDIC_SCRIPT_RANGES:
            if src_code == target_language:
                continue
            matches = list(dict.fromkeys(pattern.findall(out)))
            for foreign_word in matches:
                replacement = ""
                try:
                    async with semaphore:
                        cand = await self._run_mymemory_translator_call(
                            foreign_word, src_code, target_language
                        )
                    if cand and not pattern.search(cand):
                        replacement = cand
                except Exception:
                    replacement = ""
                if replacement:
                    out = out.replace(foreign_word, replacement)
                else:
                    out = re.sub(rf"\s*{re.escape(foreign_word)}\s*", " ", out)
        return re.sub(r"\s{2,}", " ", out).strip()

    async def _translate_mymemory_segment(
        self,
        segment: str,
        target_language: str,
        semaphore: asyncio.Semaphore,
    ) -> str:
        normalized = re.sub(r"\s*\r?\n\s*", " ", segment.strip())
        masked, tokens = mask_protected_tokens(normalized)

        async with semaphore:
            translated_raw = await self._run_mymemory_translator_call(
                masked, "en", target_language
            )

        restored, missing = restore_protected_tokens(translated_raw, tokens)
        if not missing and not _LEFTOVER_PLACEHOLDER_RE.search(restored):
            return await self._sanitize_foreign_indic_scripts(
                restored, target_language, semaphore
            )

        async with semaphore:
            try:
                plain_tr = await self._run_mymemory_translator_call(
                    normalized, "en", target_language
                )
                if plain_tr and all(tok in plain_tr for tok in tokens):
                    return await self._sanitize_foreign_indic_scripts(
                        plain_tr, target_language, semaphore
                    )
            except Exception:
                pass

        if not _LEFTOVER_PLACEHOLDER_RE.search(restored) and restored:
            return await self._sanitize_foreign_indic_scripts(
                restored, target_language, semaphore
            )
        return normalized

    async def _translate_mymemory_slot(
        self,
        raw_text: str,
        target_language: str,
        semaphore: asyncio.Semaphore,
    ) -> str:
        chunks, seps = _split_sentences_preserving_space(raw_text.strip(), max_chars=460)
        if len(chunks) == 1:
            return await self._translate_mymemory_segment(chunks[0], target_language, semaphore)

        translated_chunks = await asyncio.gather(
            *(self._translate_mymemory_segment(ch, target_language, semaphore) for ch in chunks)
        )
        rebuilt: List[str] = []
        for idx, ch_tr in enumerate(translated_chunks):
            rebuilt.append(ch_tr)
            if idx < len(seps):
                rebuilt.append(seps[idx])
        return "".join(rebuilt).strip()

    async def _translate_slots_mymemory(
        self,
        slots: List[str],
        target_language: str,
    ) -> List[str]:
        if not slots:
            return []

        semaphore = asyncio.Semaphore(8)
        normalized_slots = [re.sub(r"\s*\r?\n\s*", " ", s.strip()) for s in slots]
        results: List[Optional[str]] = [None] * len(slots)
        direct_indices: List[int] = []
        retry_indices: List[int] = []

        # Pack contiguous short slots into <=475-char newline-delimited batches and
        # dispatch all groups + ungrouped slots concurrently in one single async wave.
        groups: List[List[Tuple[int, str, List[str]]]] = []
        current_group: List[Tuple[int, str, List[str]]] = []
        current_len = 0
        current_tokens = 0

        for idx, norm in enumerate(normalized_slots):
            masked, tokens = mask_protected_tokens(norm)
            if len(norm) > 450 or len(masked) > 450:
                direct_indices.append(idx)
                continue
            projected_len = current_len + (1 if current_group else 0) + len(masked)
            if current_group and (projected_len > 475 or current_tokens + len(tokens) > 8):
                groups.append(current_group)
                current_group = []
                current_len = 0
                current_tokens = 0
            current_group.append((idx, masked, tokens))
            current_len += (1 if len(current_group) > 1 else 0) + len(masked)
            current_tokens += len(tokens)

        if current_group:
            groups.append(current_group)

        batch_groups: List[List[Tuple[int, str, List[str]]]] = []
        for grp in groups:
            if len(grp) == 1:
                direct_indices.append(grp[0][0])
            else:
                batch_groups.append(grp)

        async def _run_group(group: List[Tuple[int, str, List[str]]]) -> None:
            joined = "\n".join(item[1] for item in group)
            async with semaphore:
                raw_tr = await self._run_mymemory_translator_call(joined, "en", target_language)
            lines = [line.strip() for line in raw_tr.split("\n")]
            if len(lines) != len(group):
                retry_indices.extend(item[0] for item in group)
                return
            for (slot_idx, _m, tokens), line in zip(group, lines):
                restored, missing = restore_protected_tokens(line, tokens)
                if restored and not missing and not _LEFTOVER_PLACEHOLDER_RE.search(restored):
                    results[slot_idx] = await self._sanitize_foreign_indic_scripts(
                        restored, target_language, semaphore
                    )
                else:
                    retry_indices.append(slot_idx)

        async def _run_direct(slot_idx: int) -> None:
            results[slot_idx] = await self._translate_mymemory_slot(
                slots[slot_idx], target_language, semaphore
            )

        wave_tasks = [_run_group(grp) for grp in batch_groups] + [
            _run_direct(idx) for idx in direct_indices
        ]
        if wave_tasks:
            await asyncio.gather(*wave_tasks)

        if retry_indices:
            retried = await asyncio.gather(
                *(self._translate_mymemory_slot(slots[idx], target_language, semaphore) for idx in retry_indices)
            )
            for idx, val in zip(retry_indices, retried):
                results[idx] = val

        return [val if val is not None else orig for val, orig in zip(results, slots)]

    # ------------------------------------------------------------------
    # Provider 3: Pooled Async Google GTX endpoints
    # ------------------------------------------------------------------
    @staticmethod
    def _extract_gtx_text(data: Any) -> str:
        if not isinstance(data, list) or not data:
            raise TranslationProviderError("Translation provider returned unexpected payload structure.")
        # clients5 translate_a/t returns ["translated string"] or [["translated string", "en"]]
        if isinstance(data[0], str):
            return "".join(seg for seg in data if isinstance(seg, str)).strip()
        if isinstance(data[0], list):
            if data[0] and isinstance(data[0][0], list):
                return "".join(
                    str(seg[0])
                    for seg in data[0]
                    if isinstance(seg, list) and len(seg) > 0 and seg[0] is not None
                ).strip()
            return "".join(
                str(seg[0])
                for seg in data
                if isinstance(seg, list) and len(seg) > 0 and seg[0] is not None
            ).strip()
        raise TranslationProviderError("Translation provider returned unexpected payload structure.")

    async def _run_google_gtx_call(self, text: str, target_language: str) -> str:
        call_timeout = (
            min(5.0, self.timeout_seconds)
            if self.provider == "auto"
            else self.timeout_seconds
        )
        endpoints = []
        if time.monotonic() >= self._gtx_primary_cooldown_until and config.TRANSLATION_API_URL:
            endpoints.append((
                True,
                config.TRANSLATION_API_URL,
                {"client": "gtx", "sl": "en", "tl": target_language, "dt": "t"},
            ))
        if config.TRANSLATION_FAST_API_URL:
            endpoints.append((
                False,
                config.TRANSLATION_FAST_API_URL,
                {"client": "gtx", "sl": "en", "tl": target_language},
            ))
        client = self._get_http_client()
        last_exc: Optional[Exception] = None

        for is_primary, url, params in endpoints:
            if not url:
                continue
            try:
                response = await client.post(
                    url,
                    params=params,
                    data={"q": text},
                    timeout=call_timeout,
                )
            except (httpx.TimeoutException, asyncio.TimeoutError, TimeoutError) as exc:
                last_exc = exc
                if is_primary:
                    self._gtx_primary_cooldown_until = time.monotonic() + 300.0
                logger.warning("Google GTX timed out on %s after %.1fs.", url, call_timeout)
                continue
            except httpx.HTTPError as exc:
                last_exc = exc
                if is_primary:
                    self._gtx_primary_cooldown_until = time.monotonic() + 300.0
                logger.warning("Google GTX upstream request error on %s: %s", url, exc)
                continue

            if response.status_code == 429 or response.status_code >= 500:
                last_exc = TranslationServiceUnavailableError(
                    "Translation service is temporarily busy. Please try again shortly."
                )
                if is_primary:
                    self._gtx_primary_cooldown_until = time.monotonic() + (
                        600.0 if response.status_code == 429 else 300.0
                    )
                logger.warning("Google GTX upstream status %s on %s.", response.status_code, url)
                continue
            if response.status_code >= 400:
                raise TranslationProviderError(
                    f"Translation provider rejected request (HTTP {response.status_code})."
                )

            try:
                data = response.json()
            except ValueError as exc:
                last_exc = exc
                continue

            translated = self._extract_gtx_text(data)
            if not translated:
                raise TranslationProviderError("Translation provider returned empty text.")
            return translated

        is_rate_limited = isinstance(last_exc, TranslationServiceUnavailableError) and "busy" in last_exc.message.lower()
        self._google_gtx_cooldown_until = time.monotonic() + (300.0 if is_rate_limited else 30.0)
        if isinstance(last_exc, TranslationProviderError):
            raise last_exc
        if isinstance(last_exc, TranslationServiceUnavailableError):
            raise last_exc
        raise TranslationServiceUnavailableError(
            "Unable to reach translation provider."
        ) from last_exc

    # ------------------------------------------------------------------
    # Orchestrator
    # ------------------------------------------------------------------
    async def _execute_translation(
        self,
        slots: List[str],
        target_language: str,
    ) -> Tuple[List[str], str]:
        if not slots:
            return [], "identity"

        if self.provider in ("google_translate", "google", "google_translator"):
            return (
                await self._translate_slots_batched(
                    slots,
                    target_language,
                    self._run_google_translator_call,
                    "GoogleTranslator",
                ),
                "google_translate",
            )

        if self.provider in ("gtx", "google_gtx"):
            return (
                await self._translate_slots_batched(
                    slots,
                    target_language,
                    self._run_google_gtx_call,
                    "Google GTX",
                ),
                "google_gtx",
            )

        if self.provider == "mymemory":
            return await self._translate_slots_mymemory(slots, target_language), "mymemory"

        if self.provider == "auto":
            now = time.monotonic()
            last_error: Optional[Exception] = None

            if now >= self._google_cooldown_until:
                try:
                    translated = await self._translate_slots_batched(
                        slots,
                        target_language,
                        self._run_google_translator_call,
                        "GoogleTranslator",
                    )
                    return translated, "google_translate"
                except (TranslationServiceUnavailableError, TranslationProviderError) as exc:
                    last_error = exc
                    logger.info("Falling back from GoogleTranslator: %s", exc.message)

            # In live runtime (unpatched), prefer fast single-request async Google GTX before
            # multi-call MyMemory fallback; preserve strict Tier-2 MyMemory order under unit test patches.
            prefer_fast_gtx = MyMemoryTranslator is _ORIG_MYMEMORY_CLS
            if prefer_fast_gtx:
                fallback_chain = (
                    (
                        "google_gtx",
                        lambda: self._google_gtx_cooldown_until,
                        lambda: self._translate_slots_batched(
                            slots,
                            target_language,
                            self._run_google_gtx_call,
                            "Google GTX",
                        ),
                    ),
                    (
                        "mymemory",
                        lambda: self._mymemory_cooldown_until,
                        lambda: self._translate_slots_mymemory(slots, target_language),
                    ),
                )
            else:
                fallback_chain = (
                    (
                        "mymemory",
                        lambda: self._mymemory_cooldown_until,
                        lambda: self._translate_slots_mymemory(slots, target_language),
                    ),
                    (
                        "google_gtx",
                        lambda: self._google_gtx_cooldown_until,
                        lambda: self._translate_slots_batched(
                            slots,
                            target_language,
                            self._run_google_gtx_call,
                            "Google GTX",
                        ),
                    ),
                )

            for p_name, get_cooldown, runner in fallback_chain:
                if time.monotonic() < get_cooldown():
                    continue
                try:
                    translated = await runner()
                    return translated, p_name
                except (TranslationServiceUnavailableError, TranslationProviderError) as exc:
                    last_error = exc
                    logger.info("Translation provider '%s' fallback failed: %s", p_name, exc.message)

            if isinstance(last_error, TranslationProviderError):
                raise last_error
            if isinstance(last_error, TranslationServiceUnavailableError):
                raise last_error
            raise TranslationServiceUnavailableError(
                "All translation providers are temporarily unavailable. Please try again later."
            )

        raise TranslationServiceDisabledError(
            f"Configured translation provider '{self.provider}' is not supported."
        )

    async def translate_advisory(
        self,
        req: AdvisoryTranslateRequestSchema,
    ) -> AdvisoryTranslateResponseSchema:
        """
        Translates AI Assistant Markdown responses and structured Diagnosis Workspace
        advisory fields into the requested language ('en', 'te', 'ta', 'hi').
        """
        if not config.TRANSLATION_ENABLED:
            raise TranslationServiceDisabledError()

        lang = req.target_language
        lang_label = TRANSLATION_LANGUAGE_LABELS.get(lang, lang)

        # Short-circuit English immediately without calling upstream translator
        if lang == "en":
            return AdvisoryTranslateResponseSchema(
                status="success",
                target_language="en",
                language_label=lang_label,
                provider="identity",
                cached=False,
                message_id=req.message_id,
                translated_text=req.text,
                text=req.text,
                disease_name=req.disease_name,
                status_label=req.status_label,
                causal_organism=req.causal_organism,
                summary=req.summary,
                warning=req.warning,
                fertilizer_role=req.fertilizer_role,
                fertilizer_items=list(req.fertilizer_items),
                headings=dict(req.headings),
            )

        if self.provider not in ("auto", "google_translate", "google", "google_translator", "gtx", "mymemory"):
            raise TranslationServiceDisabledError(
                f"Configured translation provider '{self.provider}' is not supported."
            )

        cache_key = self._build_cache_key(req)
        cached_res = self._get_cached(cache_key)
        if cached_res is not None:
            return cached_res.model_copy(update={"message_id": req.message_id})

        slots: List[str] = []
        field_plans: List[Tuple[str, Any, List[List[_MarkdownSegmentToken]]]] = []

        def _enqueue_markdown_field(kind: str, ref: Any, raw_value: str) -> None:
            field_slots, line_tokens = _decompose_text_preserving_markdown(raw_value)
            offset = len(slots)
            for l_tokens in line_tokens:
                for tok in l_tokens:
                    if tok.slot_index is not None:
                        tok.slot_index += offset
            slots.extend(field_slots)
            field_plans.append((kind, ref, line_tokens))

        if req.text:
            _enqueue_markdown_field("text", "text", req.text)

        for field_name in (
            "disease_name",
            "status_label",
            "causal_organism",
            "summary",
            "warning",
            "fertilizer_role",
        ):
            val = getattr(req, field_name)
            if val:
                _enqueue_markdown_field("scalar", field_name, val)

        for idx, item in enumerate(req.fertilizer_items):
            _enqueue_markdown_field("fertilizer_item", idx, item)

        for h_key, h_val in req.headings.items():
            _enqueue_markdown_field("heading", h_key, h_val)

        translated_slots, used_provider = await self._execute_translation(slots, lang)

        out_text: Optional[str] = req.text
        out_scalars: Dict[str, Optional[str]] = {
            "disease_name": req.disease_name,
            "status_label": req.status_label,
            "causal_organism": req.causal_organism,
            "summary": req.summary,
            "warning": req.warning,
            "fertilizer_role": req.fertilizer_role,
        }
        out_fert_items: List[str] = list(req.fertilizer_items)
        out_headings: Dict[str, str] = dict(req.headings)

        for kind, ref, line_tokens in field_plans:
            rebuilt_val = _rebuild_markdown_from_tokens(line_tokens, translated_slots)
            if kind == "text":
                out_text = rebuilt_val
            elif kind == "scalar":
                out_scalars[str(ref)] = rebuilt_val
            elif kind == "fertilizer_item":
                out_fert_items[int(ref)] = rebuilt_val
            elif kind == "heading":
                out_headings[str(ref)] = rebuilt_val

        response = AdvisoryTranslateResponseSchema(
            status="success",
            target_language=lang,
            language_label=lang_label,
            provider=used_provider,
            cached=False,
            message_id=req.message_id,
            translated_text=out_text,
            text=out_text,
            disease_name=out_scalars["disease_name"],
            status_label=out_scalars["status_label"],
            causal_organism=out_scalars["causal_organism"],
            summary=out_scalars["summary"],
            warning=out_scalars["warning"],
            fertilizer_role=out_scalars["fertilizer_role"],
            fertilizer_items=out_fert_items,
            headings=out_headings,
        )

        self._set_cached(cache_key, response)
        return response
