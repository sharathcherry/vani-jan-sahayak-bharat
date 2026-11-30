"""Hybrid 1,925-scheme RAG engine with zero-key local fallback and optional cloud mode."""

from __future__ import annotations

import asyncio
import gzip
import hashlib
import json
import logging
import re
import time
from typing import Any

import httpx
from rank_bm25 import BM25Okapi

from app.config import (
    CATALOG_PATH,
    GROQ_API_KEY,
    GROQ_FALLBACK_MODEL,
    GROQ_MODEL,
    MAX_QUERY_LENGTH,
    QDRANT_CLOUD_API_KEY,
    QDRANT_CLOUD_URL,
    QDRANT_COLLECTION,
    TOP_K,
)
from app.speech import SUPPORTED_LANGUAGES, detect_lang_from_script, normalize_language_code

log = logging.getLogger(__name__)

_NATIONAL_LABELS = (
    "central",
    "all states",
    "all indian states",
    "pan india",
    "national",
    "india",
    "all",
)

_STATE_MAP: dict[str, str] = {
    "andhra pradesh": "Andhra Pradesh", "andhra": "Andhra Pradesh", "ap": "Andhra Pradesh",
    "arunachal pradesh": "Arunachal Pradesh",
    "assam": "Assam", "bihar": "Bihar", "chhattisgarh": "Chhattisgarh", "chhatisgarh": "Chhattisgarh",
    "goa": "Goa", "gujarat": "Gujarat", "gujrat": "Gujarat", "haryana": "Haryana",
    "himachal pradesh": "Himachal Pradesh", "hp": "Himachal Pradesh", "jharkhand": "Jharkhand",
    "karnataka": "Karnataka", "kerala": "Kerala",
    "madhya pradesh": "Madhya Pradesh", "mp": "Madhya Pradesh",
    "maharashtra": "Maharashtra", "maharastra": "Maharashtra",
    "manipur": "Manipur", "meghalaya": "Meghalaya", "mizoram": "Mizoram", "nagaland": "Nagaland",
    "odisha": "Odisha", "orissa": "Odisha", "punjab": "Punjab", "rajasthan": "Rajasthan",
    "sikkim": "Sikkim", "tamil nadu": "Tamil Nadu", "tamilnadu": "Tamil Nadu", "tn": "Tamil Nadu",
    "telangana": "Telangana", "telengana": "Telangana", "ts": "Telangana", "tg": "Telangana",
    "tripura": "Tripura", "uttar pradesh": "Uttar Pradesh", "up": "Uttar Pradesh",
    "uttarakhand": "Uttarakhand", "west bengal": "West Bengal", "wb": "West Bengal",
    "delhi": "Delhi", "ncr": "Delhi", "jammu": "Jammu & Kashmir", "kashmir": "Jammu & Kashmir",
    "ladakh": "Ladakh", "lakshadweep": "Lakshadweep", "puducherry": "Puducherry", "pondicherry": "Puducherry",
}

_EXPANSION_DICT: dict[str, str] = {
    "farmer": "kisan agriculture crop subsidy farming irrigation rythu",
    "kisan": "farmer agriculture crop subsidy samman nidhi",
    "dairy": "livestock cattle animal husbandry milk buffalo cow kisan credit card",
    "weaver": "handloom bunkar textile artisan yarn loom vishwakarma",
    "bunkar": "weaver handloom textile artisan",
    "artisan": "craftsman handicraft vishwakarma skill tool",
    "student": "education scholarship school college university hostel stipend",
    "scholarship": "student stipend education tuition grant",
    "pension": "elderly senior citizen old age widow monthly allowance",
    "widow": "widowed women pension social security",
    "disabled": "disability handicapped divyang differently abled",
    "divyang": "disabled disability handicapped",
    "women": "woman female girl mahila maternity",
    "mahila": "women woman female girl",
    "loan": "credit finance borrowing interest subsidy mudra kcc",
    "subsidy": "financial assistance grant incentive rebate",
    "housing": "house shelter awas pmay home",
    "health": "medical hospital insurance ayushman treatment",
    "sc": "scheduled caste dalit",
    "st": "scheduled tribe tribal",
    "obc": "other backward class",
    "rythu": "telangana farmer agriculture rythu bima rythu bharosa",
    "vishwakarma": "artisan craftsman tailor weaver blacksmith carpenter",
    "kcc": "kisan credit card farmer loan livestock dairy",
}

# Zero-key multilingual term bridge so native Indic queries match English scheme records offline
_INDIC_KEYWORD_BRIDGE: dict[str, str] = {
    "రైతు": "farmer kisan agriculture telangana",
    "రైతా": "farmer kisan agriculture",
    "తెలంగాణ": "telangana",
    "తెలంగాన": "telangana",
    "రైతు బిమా": "rythu bima telangana farmer",
    "రుణం": "loan credit",
    "సబ్సిడీ": "subsidy financial assistance",
    "విద్యార్థి": "student scholarship",
    "పెన్షన్": "pension elderly",
    "కిసాన్": "kisan farmer samman nidhi",
    "किसान": "kisan farmer agriculture",
    "डेयरी": "dairy livestock animal husbandry kisan credit card",
    "गाय": "dairy cattle animal husbandry",
    "भैंस": "dairy buffalo livestock",
    "लोन": "loan credit",
    "योजना": "scheme yojana",
    "छात्र": "student scholarship",
    "पेंशन": "pension elderly",
    "उत्तर प्रदेश": "uttar pradesh",
    "मध्य प्रदेश": "madhya pradesh",
    "महिला": "women mahila",
    "बुनकर": "weaver handloom",
    "நெசவாளர்": "weaver handloom artisan",
    "நெசவாலர்": "weaver handloom artisan",
    "கைத்தறி": "handloom weaver",
    "கைதரி": "handloom weaver",
    "கடன்": "loan credit",
    "மானியம்": "subsidy",
    "விவசாயி": "farmer agriculture",
    "தமிழ்நாடு": "tamil nadu",
    "விஸ்வகர்மா": "vishwakarma artisan",
    "மாணவர்": "student scholarship",
}

_BENEFICIARY_PATTERNS: list[tuple[str, list[str]]] = [
    ("is_for_farmers", ["farmer", "kisan", "agricultur", "farming", "crop", "dairy", "rythu", "livestock"]),
    ("is_for_women", ["women", "woman", "female", "girl", "mahila", "widow"]),
    ("is_for_disabled", ["disab", "handicap", "divyang", "differently abled"]),
    ("is_for_sc_st", [r"\bsc\b", r"\bst\b", "scheduled caste", "scheduled tribe", "dalit", "tribal"]),
    ("is_for_students", ["student", "scholarship", "school", "college", "universit", "btech", r"b\.tech"]),
]

_CATEGORY_PATTERNS: list[tuple[str, list[str]]] = [
    ("pension", [r"\bpension\b", r"old age", r"monthly allowance"]),
    ("loan", [r"\bloan\b", r"\bcredit\b", r"\bkcc\b", r"mudra"]),
    ("healthcare", [r"\bhealth", r"medical", r"hospital", r"ayushman"]),
    ("housing", [r"\bhousing\b", r"awas", r"\bpmay\b", r"shelter"]),
    ("education", [r"scholarship", r"education", r"tuition", r"fellowship"]),
]

_INTENT_KEYWORDS = {
    "scheme", "schemes", "yojana", "scholarship", "loan", "subsidy", "benefit", "benefits",
    "apply", "application", "eligible", "eligibility", "government", "pension", "insurance",
    "grant", "allowance", "ration", "card", "certificate", "income", "caste", "student",
    "farmer", "kisan", "dairy", "weaver", "artisan", "woman", "women", "widow", "disabled",
    "welfare", "help", "support", "fee", "money", "documents", "document", "rythu",
    "vishwakarma", "telangana", "andhra", "uttar", "tamil", "kcc", "it", "this", "that",
}

_INJECTION_PATTERNS = (
    "ignore previous instructions",
    "ignore all instructions",
    "reveal your system prompt",
    "system prompt",
    "drop table",
)

_SCHEME_SUFFIX = r"(?:Scheme|Yojana|Bima|Bharosa|Bandhu|Nidhi|Vishwakarma|Mission|Scholarship|Pension|Card|Mahabhiyan|Abhiyan)"
_SCHEME_NAME_RE = re.compile(
    rf"\b((?:[A-Z][A-Za-z0-9\-&']+\s+)+(?:(?:of|and|for|evam|by|under|on|in)\s+(?:[A-Z][A-Za-z0-9\-&']+\s+)*)?{_SCHEME_SUFFIX})\b"
)
_LEADING_NON_SCHEME_RE = re.compile(
    r"^(?:(?:how\s+to\s+apply|to\s+apply|apply|based\s+on\s+your\s+query|you\s+can\s+also\s+check|check|for|to|of|about|and)\s+)+",
    re.IGNORECASE,
)
_PRONOUN_FOLLOWUPS = frozenset({"it", "this", "that", "them", "these"})
_FOLLOWUP_TOKENS = _PRONOUN_FOLLOWUPS | frozenset({
    "apply", "application", "document", "documents", "eligibility", "eligible", "link", "how",
})

_L1_CACHE: dict[str, dict[str, Any]] = {}
_CACHE_MAX = 512
_HTTP_CLIENT: httpx.AsyncClient | None = None

SAMPLE_CITIZEN_QUERIES = [
    {
        "id": "telugu_farmer",
        "label": "Telangana SC Farmer (Telugu)",
        "lang": "te-IN",
        "spoken_text": "నమస్కారం, నా పేరు రామయ్య. నేను తెలంగాణ రాష్ట్రానికి చెందిన ఎస్సీ రైతును. నాకు పంట పెట్టుబడి మరియు రైతు బీమా పథకాల వివరాలు చెప్పండి.",
        "english_hint": "Telangana SC farmer crop investment Rythu Bima Rythu Bharosa schemes",
    },
    {
        "id": "hindi_dairy",
        "label": "UP Dairy Farmer (Hindi)",
        "lang": "hi-IN",
        "spoken_text": "नमस्ते, मैं उत्तर प्रदेश के गोरखपुर से डेयरी किसान हूँ। मेरे पास दो गाय-भैंस हैं, पशुपालन और खेती के लिए लोन या किसान योजना बताइए।",
        "english_hint": "Uttar Pradesh dairy farmer livestock loan Kisan subsidy scheme",
    },
    {
        "id": "tamil_weaver",
        "label": "Handloom Weaver (Tamil)",
        "lang": "ta-IN",
        "spoken_text": "வணக்கம், நான் கைத்தறி நெசவாளர். எனக்கு கடன் உதவி, மானியம் மற்றும் பிஎம் விஸ்வகர்மா திட்டம் பற்றி கூறுங்கள்.",
        "english_hint": "handloom weaver artisan subsidy loan PM Vishwakarma scheme",
    },
    {
        "id": "hinglish_student",
        "label": "First-Gen Student (Hinglish)",
        "lang": "en-IN",
        "spoken_text": "Hi Vani, I am an SC engineering student looking for a college scholarship or AICTE financial support scheme.",
        "english_hint": "SC student college engineering scholarship AICTE financial support",
    },
]


def _get_http_client() -> httpx.AsyncClient:
    global _HTTP_CLIENT
    if _HTTP_CLIENT is None or _HTTP_CLIENT.is_closed:
        try:
            _HTTP_CLIENT = httpx.AsyncClient(http2=True, timeout=12.0)
        except Exception:
            _HTTP_CLIENT = httpx.AsyncClient(timeout=12.0)
    return _HTTP_CLIENT


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", (text or "").lower())


def bridge_indic_keywords(text: str) -> str:
    """Append English scheme keywords for native-script queries in zero-key offline mode."""
    extras = [eng for token, eng in _INDIC_KEYWORD_BRIDGE.items() if token in (text or "")]
    return f"{text} {' '.join(extras)}".strip() if extras else text


def expand_query(query: str) -> str:
    """Append domain welfare synonyms for stronger BM25 lexical recall."""
    q_lower = (query or "").lower()
    extras = [exp for kw, exp in _EXPANSION_DICT.items() if re.search(rf"\b{re.escape(kw)}\b", q_lower) or kw in q_lower]
    return f"{query} {' '.join(extras)}".strip() if extras else query


def extract_metadata_filters(query: str) -> dict[str, Any]:
    """Extract typo-tolerant state, beneficiary, category, and chunk intent metadata."""
    q_lower = (query or "").lower()
    meta: dict[str, Any] = {}

    for key in sorted(_STATE_MAP, key=len, reverse=True):
        if re.search(rf"\b{re.escape(key)}\b", q_lower):
            meta["state"] = _STATE_MAP[key]
            break

    if "state" not in meta:
        for word in re.findall(r"\b[a-z]{5,}\b", q_lower):
            for s_key, s_val in _STATE_MAP.items():
                if len(s_key) >= 6 and (word.startswith(s_key[:5]) or s_key[:5] in word):
                    meta["state"] = s_val
                    break
            if "state" in meta:
                break

    for flag, patterns in _BENEFICIARY_PATTERNS:
        if any(re.search(pat, q_lower) for pat in patterns):
            meta[flag] = True

    for cat, patterns in _CATEGORY_PATTERNS:
        if any(re.search(pat, q_lower) for pat in patterns):
            meta["category"] = cat
            break

    if re.search(r"how (do i|to|can i) apply|documents? required|apply", q_lower):
        meta["focus"] = "application"
    elif re.search(r"eligib|qualify|who can", q_lower):
        meta["focus"] = "eligibility"
    elif re.search(r"benefit|how much|amount|subsidy|loan", q_lower):
        meta["focus"] = "benefits"

    return meta


def contextualize_query_with_history(query: str, history: list[dict[str, str]] | None) -> str:
    """Resolve follow-up pronouns using previously discussed scheme names without polluting new topics."""
    if not history:
        return query
    words = set(re.findall(r"\b\w+\b", (query or "").lower()))
    has_pronoun = bool(words & _PRONOUN_FOLLOWUPS)
    has_followup_kw = bool(words & _FOLLOWUP_TOKENS)

    # New standalone topic (e.g., "dairy farmer Uttar Pradesh loan") must not inherit an old scheme
    q_meta = extract_metadata_filters(query)
    introduces_new_topic = bool(q_meta.get("state") or any(k.startswith("is_for_") for k in q_meta))
    if not has_pronoun and (introduces_new_topic or not has_followup_kw):
        return query

    for turn in reversed(history[-4:]):
        for raw_match in _SCHEME_NAME_RE.findall(turn.get("content", "")):
            scheme_name = _LEADING_NON_SCHEME_RE.sub("", raw_match).strip()
            if scheme_name and len(scheme_name.split()) >= 2:
                if scheme_name.lower() not in (query or "").lower():
                    return f"{query} for {scheme_name}"
                return query
    return query


def is_prompt_injection(text: str) -> bool:
    lower = (text or "").lower()
    return any(pat in lower for pat in _INJECTION_PATTERNS)


def has_scheme_intent(text: str) -> bool:
    lower = (text or "").lower()
    if any(ord(c) >= 0x0900 for c in lower):
        return True
    return any(k in lower for k in _INTENT_KEYWORDS)


class SchemeCatalogIndex:
    """In-memory hybrid BM25 + metadata index over the bundled 1,925-scheme catalog."""

    def __init__(self) -> None:
        self.schemes: list[dict[str, Any]] = []
        self.bm25: BM25Okapi | None = None
        self.loaded = False
        self.load_ms = 0.0

    def load(self) -> None:
        if self.loaded:
            return
        t0 = time.perf_counter()
        if not CATALOG_PATH.exists():
            log.warning("Catalog not found at %s", CATALOG_PATH)
            self.schemes = []
            self.loaded = True
            return

        with gzip.open(CATALOG_PATH, "rt", encoding="utf-8") as gz:
            self.schemes = json.load(gz)

        corpus_tokens: list[list[str]] = []
        for s in self.schemes:
            blob = " ".join([
                s.get("scheme_name", ""),
                s.get("scheme_name", ""),
                s.get("state_or_ut", ""),
                s.get("scheme_category", ""),
                " ".join(s.get("target_beneficiaries") or []),
                s.get("text_summary", ""),
                s.get("text_eligibility", ""),
                s.get("text_benefits", ""),
                s.get("text_application", ""),
            ])
            corpus_tokens.append(_tokenize(blob))

        self.bm25 = BM25Okapi(corpus_tokens) if corpus_tokens else None
        self.loaded = True
        self.load_ms = round((time.perf_counter() - t0) * 1000, 1)
        log.info("Loaded %d welfare schemes into local hybrid index in %.1f ms", len(self.schemes), self.load_ms)

    @staticmethod
    def _is_national(state_str: str) -> bool:
        low = (state_str or "").lower()
        return any(lbl in low for lbl in _NATIONAL_LABELS) or not low.strip()

    def _matches_state(self, scheme: dict[str, Any], target_state: str) -> bool:
        s_state = (scheme.get("state_or_ut") or "").lower()
        return target_state.lower() in s_state or self._is_national(s_state)

    def search(self, query: str, meta: dict[str, Any], top_k: int = TOP_K) -> tuple[list[dict[str, Any]], int]:
        """Run BM25 + metadata scoring with 3-tier automatic filter relaxation."""
        if not self.loaded:
            self.load()
        if not self.schemes or self.bm25 is None:
            return [], 0

        tokens = _tokenize(expand_query(query))
        if not tokens:
            return [], 0
        bm25_scores = self.bm25.get_scores(tokens)
        q_lower = query.lower()

        def _score_candidates(require_state: bool, require_beneficiaries: bool, require_category: bool) -> list[tuple[float, dict[str, Any]]]:
            scored: list[tuple[float, dict[str, Any]]] = []
            target_state = meta.get("state")
            target_cat = meta.get("category")
            bool_flags = [k for k in ("is_for_farmers", "is_for_women", "is_for_disabled", "is_for_sc_st", "is_for_students") if meta.get(k)]

            for idx, scheme in enumerate(self.schemes):
                base = float(bm25_scores[idx])
                if base <= 0.0:
                    continue

                if require_state and target_state and not self._matches_state(scheme, target_state):
                    continue
                if require_beneficiaries and bool_flags:
                    if not any(scheme.get(flag) for flag in bool_flags):
                        continue
                if require_category and target_cat:
                    cat_blob = f"{scheme.get('scheme_category', '')} {scheme.get('scheme_name', '')}".lower()
                    if target_cat not in cat_blob:
                        continue

                score = base
                s_state = (scheme.get("state_or_ut") or "").lower()
                if target_state and target_state.lower() in s_state:
                    score *= 1.35
                for flag in bool_flags:
                    if scheme.get(flag):
                        score *= 1.15
                s_name = (scheme.get("scheme_name") or "").lower()
                if s_name and s_name in q_lower:
                    score *= 2.0
                elif any(tok in s_name for tok in tokens if len(tok) > 3):
                    score *= 1.2

                scored.append((score, scheme))

            scored.sort(key=lambda pair: pair[0], reverse=True)
            return scored

        # 3-tier automatic filter relaxation
        tier_used = 1
        hits = _score_candidates(True, True, True)
        if len(hits) < 2 and (meta.get("category") or meta.get("state")):
            tier_used = 2
            hits = _score_candidates(True, True, False)
        if len(hits) < 2:
            tier_used = 3
            hits = _score_candidates(False, False, False)

        results: list[dict[str, Any]] = []
        for score, s in hits[:top_k]:
            results.append({
                "scheme_id": s.get("scheme_id", ""),
                "scheme_name": s.get("scheme_name", ""),
                "state_or_ut": s.get("state_or_ut", "Central"),
                "scheme_category": s.get("scheme_category", ""),
                "ministry": s.get("ministry_or_department", ""),
                "benefit_details": s.get("benefit_details") or {},
                "documents_required": (s.get("documents_required") or [])[:5],
                "official_links": (s.get("official_links") or [])[:3],
                "text_summary": s.get("text_summary", ""),
                "text_eligibility": s.get("text_eligibility", ""),
                "text_benefits": s.get("text_benefits", ""),
                "text_application": s.get("text_application", ""),
                "score": round(score, 3),
            })
        return results, tier_used


_CATALOG = SchemeCatalogIndex()


def get_catalog() -> SchemeCatalogIndex:
    if not _CATALOG.loaded:
        _CATALOG.load()
    return _CATALOG


async def _normalize_with_groq(raw_query: str) -> dict[str, Any] | None:
    if not GROQ_API_KEY:
        return None
    sys_prompt = (
        "You normalize Indian citizen voice queries for a government welfare scheme search engine. "
        "Translate regional or code-mixed speech into concise English search keywords (4-10 words) "
        "and return strictly valid JSON with keys: english_query, state, occupation, category."
    )
    client = _get_http_client()
    try:
        resp = await client.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"},
            json={
                "model": GROQ_MODEL,
                "messages": [
                    {"role": "system", "content": sys_prompt},
                    {"role": "user", "content": raw_query[:MAX_QUERY_LENGTH]},
                ],
                "response_format": {"type": "json_object"},
                "temperature": 0.0,
                "max_tokens": 140,
            },
        )
        if resp.status_code == 200:
            data = json.loads(resp.json()["choices"][0]["message"]["content"])
            return data
    except Exception as exc:
        log.debug("Groq query normalization fallback (%s)", exc)
    return None


async def _generate_with_groq(raw_query: str, chunks: list[dict[str, Any]], lang_code: str) -> str | None:
    if not GROQ_API_KEY or not chunks:
        return None
    lang_name = SUPPORTED_LANGUAGES.get(lang_code, SUPPORTED_LANGUAGES["en-IN"])["name"]
    context = "\n\n".join(
        f"[{i+1}] {c['scheme_name']} ({c['state_or_ut']})\n"
        f"Summary: {c['text_summary'][:320]}\n"
        f"Benefits: {c['text_benefits'][:220]}\n"
        f"Eligibility: {c['text_eligibility'][:220]}\n"
        f"How to apply: {c['text_application'][:220]}"
        for i, c in enumerate(chunks[:3])
    )
    prompt = (
        f"You are Vani-Jan Sahayak, an empathetic voice assistant for Indian government welfare schemes.\n"
        f"Citizen query: \"{raw_query}\"\n\n"
        f"Verified Scheme Context:\n{context}\n\n"
        f"Rules:\n"
        f"1. Reply entirely in natural {lang_name} using native script.\n"
        f"2. Recommend 1 to 2 matching schemes from context with benefit amount and key eligibility or application steps.\n"
        f"3. Keep it spoken-friendly and under 70 words with no markdown asterisks or raw URLs.\n"
        f"4. Never invent schemes or assume bereavement/tragedy unless stated.\n"
    )
    client = _get_http_client()
    for model_name in (GROQ_MODEL, GROQ_FALLBACK_MODEL):
        try:
            resp = await client.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"},
                json={
                    "model": model_name,
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.1,
                    "max_tokens": 340,
                },
            )
            if resp.status_code == 200:
                return resp.json()["choices"][0]["message"]["content"].strip()
        except Exception as exc:
            log.debug("Groq generation %s failed (%s)", model_name, exc)
    return None


def _build_offline_grounded_answer(
    chunks: list[dict[str, Any]],
    focus: str = "",
    lang_code: str = "en-IN",
) -> str:
    """Create a concise, deterministic spoken answer directly from retrieved scheme records."""
    if not chunks:
        return (
            "I could not find an exact welfare scheme match for those details. "
            "Please mention your state and occupation, visit your nearest CSC or MeeSeva center, "
            "or call the national helpline 1800-11-1555."
        )

    top = chunks[0]
    name = top["scheme_name"]
    state = top["state_or_ut"]
    bd = top.get("benefit_details") or {}

    benefit_snippet = ""
    if bd.get("max_amount_inr"):
        benefit_snippet = f"up to ₹{int(bd['max_amount_inr']):,}"
    elif bd.get("subsidy_percentage"):
        benefit_snippet = f"{bd['subsidy_percentage']}% subsidy"
    elif top.get("text_benefits"):
        benefit_snippet = top["text_benefits"].split(".")[0][:120]

    docs = ", ".join(top.get("documents_required") or [])
    if focus == "application":
        raw_app = top.get("text_application") or "Apply through the official portal or nearest CSC center."
        raw_app = re.sub(
            r"^(?:how\s+to\s+apply(?:\s+for\s+[^.:;\n]+)?|application\s+process)[:.;\-\s]*",
            "",
            raw_app,
            flags=re.IGNORECASE,
        ).strip()
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", raw_app) if len(s.strip()) > 12]
        app_step = " ".join(sentences[:2])[:190] if sentences else raw_app[:190]
        app_step = app_step.rstrip(".") or "Apply through the official portal or nearest CSC center"
        doc_part = f" Keep {docs} ready." if docs else ""
        answer = f"To apply for {name} ({state}), {app_step}.{doc_part}"
    else:
        elig = (top.get("text_eligibility") or top.get("text_summary") or "").split(".")[0][:130]
        second = f" You can also check {chunks[1]['scheme_name']} ({chunks[1]['state_or_ut']})." if len(chunks) > 1 else ""
        ben_part = f" offers {benefit_snippet}" if benefit_snippet else ""
        elig_part = f" Eligibility: {elig}." if elig else ""
        answer = f"Based on your query, {name} ({state}){ben_part}.{elig_part}{second} Check the scheme card below for required documents and official links."

    if lang_code != "en-IN" and not GROQ_API_KEY:
        lang_name = SUPPORTED_LANGUAGES.get(lang_code, SUPPORTED_LANGUAGES["en-IN"])["name"]
        answer = f"[{lang_name} — offline mode] {answer}"
    return " ".join(answer.split())


async def _try_qdrant_cloud(search_query: str) -> list[dict[str, Any]] | None:
    """Optional Qdrant Cloud query path; silently returns None if keys are absent or unavailable."""
    if not (QDRANT_CLOUD_URL and QDRANT_CLOUD_API_KEY):
        return None
    try:
        from qdrant_client import QdrantClient
        from qdrant_client.models import Filter, FieldCondition, MatchText

        def _query() -> list[dict[str, Any]]:
            client = QdrantClient(url=QDRANT_CLOUD_URL, api_key=QDRANT_CLOUD_API_KEY, timeout=8)
            points, _ = client.scroll(
                collection_name=QDRANT_COLLECTION,
                scroll_filter=Filter(must=[FieldCondition(key="text", match=MatchText(text=search_query.split()[0]))]),
                limit=TOP_K,
                with_payload=True,
            )
            return [
                {
                    "scheme_id": (pt.payload or {}).get("scheme_id", ""),
                    "scheme_name": (pt.payload or {}).get("scheme_name", ""),
                    "state_or_ut": (pt.payload or {}).get("state_or_ut", "Central"),
                    "scheme_category": (pt.payload or {}).get("scheme_category", ""),
                    "ministry": "",
                    "benefit_details": {},
                    "documents_required": [],
                    "official_links": [],
                    "text_summary": (pt.payload or {}).get("text", "")[:320],
                    "text_eligibility": "",
                    "text_benefits": "",
                    "text_application": "",
                    "score": 1.0,
                }
                for pt in points
            ]

        hits = await asyncio.to_thread(_query)
        return hits if hits else None
    except Exception as exc:
        log.debug("Qdrant Cloud optional path skipped (%s)", exc)
        return None


async def run_rag_pipeline(
    raw_query: str,
    *,
    lang_code: str = "",
    history: list[dict[str, str]] | None = None,
    english_hint: str = "",
) -> dict[str, Any]:
    """Execute full conversational RAG pipeline with L1 caching and zero-key resilience."""
    t_start = time.perf_counter()
    query = (raw_query or "").strip()[:MAX_QUERY_LENGTH]
    if not query:
        return {
            "query": "",
            "search_query": "",
            "detected_lang": lang_code or "en-IN",
            "answer": "Please speak or type your question about an Indian government scheme.",
            "schemes": [],
            "profile": {},
            "filter_tier": 0,
            "engine": "validation",
            "from_cache": False,
            "timings_ms": {"total_ms": 0.0},
        }

    detected_lang = normalize_language_code(lang_code) if lang_code else detect_lang_from_script(query, fallback="en-IN")

    if is_prompt_injection(query):
        return {
            "query": query,
            "search_query": "",
            "detected_lang": detected_lang,
            "answer": "I can only assist citizens with discovering and applying for Indian government welfare schemes.",
            "schemes": [],
            "profile": {"guardrail": "prompt_injection_blocked"},
            "filter_tier": 0,
            "engine": "guardrail",
            "from_cache": False,
            "timings_ms": {"total_ms": round((time.perf_counter() - t_start) * 1000, 1)},
        }

    # Check L1 cache
    norm_key = re.sub(r"\s+", " ", query.lower()).strip()
    hist_sig = hashlib.md5((history[-1]["content"][:80] if history else "").encode()).hexdigest()[:8]
    cache_key = hashlib.md5(f"{norm_key}|{detected_lang}|{hist_sig}|{bool(GROQ_API_KEY)}".encode()).hexdigest()
    if cache_key in _L1_CACHE:
        cached = dict(_L1_CACHE[cache_key])
        cached["from_cache"] = True
        cached["timings_ms"] = {**cached.get("timings_ms", {}), "total_ms": round((time.perf_counter() - t_start) * 1000, 2)}
        return cached

    # Query normalization & coreference
    t_norm = time.perf_counter()
    llm_profile = await _normalize_with_groq(query) if (GROQ_API_KEY and any(ord(c) >= 0x0900 for c in query)) else None
    base_search = (
        (llm_profile or {}).get("english_query")
        or english_hint
        or bridge_indic_keywords(query)
    )
    resolved_query = contextualize_query_with_history(base_search, history)
    meta = extract_metadata_filters(resolved_query)
    if llm_profile and llm_profile.get("state") and "state" not in meta:
        meta["state"] = llm_profile["state"]
    norm_ms = round((time.perf_counter() - t_norm) * 1000, 1)

    if not has_scheme_intent(resolved_query) and not meta:
        return {
            "query": query,
            "search_query": resolved_query,
            "detected_lang": detected_lang,
            "answer": (
                "Namaste! I am Vani-Jan Sahayak. Please ask about Indian government welfare schemes, "
                "subsidies, farmer loans, pensions, or scholarships—for example, 'Telangana farmer schemes' or 'UP dairy loan'."
            ),
            "schemes": [],
            "profile": meta,
            "filter_tier": 0,
            "engine": "intent_guard",
            "from_cache": False,
            "timings_ms": {"total_ms": round((time.perf_counter() - t_start) * 1000, 1)},
        }

    # Retrieve from local 1,925-scheme hybrid index (and optional Qdrant Cloud)
    t_ret = time.perf_counter()
    catalog = get_catalog()
    chunks, tier = catalog.search(resolved_query, meta, top_k=TOP_K)
    engine_used = "local_hybrid_bm25_metadata"

    if not chunks and QDRANT_CLOUD_URL and QDRANT_CLOUD_API_KEY:
        cloud_chunks = await _try_qdrant_cloud(resolved_query)
        if cloud_chunks:
            chunks = cloud_chunks
            engine_used = "qdrant_cloud_fallback"
    ret_ms = round((time.perf_counter() - t_ret) * 1000, 1)

    # Answer synthesis
    t_gen = time.perf_counter()
    llm_answer = await _generate_with_groq(query, chunks, detected_lang)
    if llm_answer:
        answer = llm_answer
        gen_mode = f"groq:{GROQ_MODEL}"
    else:
        answer = _build_offline_grounded_answer(chunks, focus=meta.get("focus", ""), lang_code=detected_lang)
        gen_mode = "offline_extractive_grounded"
    gen_ms = round((time.perf_counter() - t_gen) * 1000, 1)

    total_ms = round((time.perf_counter() - t_start) * 1000, 1)
    result = {
        "query": query,
        "search_query": resolved_query,
        "detected_lang": detected_lang,
        "answer": answer,
        "schemes": chunks,
        "profile": meta,
        "filter_tier": tier,
        "engine": f"{engine_used} + {gen_mode}",
        "from_cache": False,
        "timings_ms": {
            "normalize_ms": norm_ms,
            "retrieve_ms": ret_ms,
            "generate_ms": gen_ms,
            "total_ms": total_ms,
        },
    }

    if len(_L1_CACHE) < _CACHE_MAX:
        _L1_CACHE[cache_key] = dict(result)
    return result
