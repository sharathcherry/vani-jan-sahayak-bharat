"""Centralized configuration and optional cloud dependency status checks.

All cloud API keys are strictly optional so `docker compose up` boots and
serves the full voice-first prototype cleanly with zero secrets configured.
"""

from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env", override=False)

IS_SERVERLESS = bool(os.getenv("VERCEL") or os.getenv("AWS_LAMBDA_FUNCTION_NAME"))


def _ensure_writable_dir(preferred: Path, fallback_sub: str) -> Path:
    try:
        preferred.mkdir(parents=True, exist_ok=True)
        probe = preferred / ".write_probe"
        probe.touch()
        probe.unlink(missing_ok=True)
        return preferred
    except OSError:
        fb = Path(tempfile.gettempdir()) / fallback_sub
        fb.mkdir(parents=True, exist_ok=True)
        return fb


DATA_DIR = BASE_DIR / "data"
CATALOG_PATH = Path(os.getenv("SCHEMES_CATALOG_PATH", str(DATA_DIR / "schemes_catalog.json.gz")))
STATIC_DIR = BASE_DIR / "static"

_DEFAULT_AUDIO_DIR = str(Path(tempfile.gettempdir()) / "vani_audio") if IS_SERVERLESS else str(BASE_DIR / "static" / "audio")
_DEFAULT_SESSIONS_DIR = str(Path(tempfile.gettempdir()) / "vani_sessions") if IS_SERVERLESS else str(BASE_DIR / ".sessions")
AUDIO_CACHE_DIR = _ensure_writable_dir(Path(os.getenv("AUDIO_CACHE_DIR", _DEFAULT_AUDIO_DIR)), "vani_audio")
SESSIONS_DIR = _ensure_writable_dir(Path(os.getenv("SESSIONS_DIR", _DEFAULT_SESSIONS_DIR)), "vani_sessions")

PORT = int(os.getenv("PORT", "3000"))
SESSION_TTL_SECONDS = int(os.getenv("SESSION_TTL_SECONDS", str(3 * 60 * 60)))
AUDIO_MAX_AGE_SECONDS = int(os.getenv("AUDIO_MAX_AGE_SECONDS", "3600"))
MAX_QUERY_LENGTH = int(os.getenv("MAX_QUERY_LENGTH", "1000"))
TOP_K = int(os.getenv("TOP_K", "5"))

# Optional external service credentials
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
GROQ_STT_MODEL = os.getenv("GROQ_STT_MODEL", "whisper-large-v3").strip()
GROQ_STT_FALLBACK_MODEL = os.getenv("GROQ_STT_FALLBACK_MODEL", "whisper-large-v3-turbo").strip()
GROQ_MODEL = os.getenv("GROQ_MODEL", "qwen/qwen3.8-27b").strip()
GROQ_FALLBACK_MODEL = os.getenv("GROQ_FALLBACK_MODEL", "llama-3.1-8b-instant").strip()

QDRANT_CLOUD_URL = os.getenv("QDRANT_CLOUD_URL", "").strip().rstrip("/")
QDRANT_CLOUD_API_KEY = os.getenv("QDRANT_CLOUD_API_KEY", "").strip()
QDRANT_COLLECTION = os.getenv("QDRANT_COLLECTION", "schemes_small").strip()

WISPR_API_KEY = os.getenv("WISPR_API_KEY", "").strip()
SARVAM_API_KEY = os.getenv("SARVAM_API_KEY", "").strip()

TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID", "").strip()
TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN", "").strip()
TWILIO_PHONE_NUMBER = os.getenv("TWILIO_PHONE_NUMBER", "").strip()

META_ACCESS_TOKEN = os.getenv("META_ACCESS_TOKEN", "").strip()
META_PHONE_NUMBER_ID = os.getenv("META_PHONE_NUMBER_ID", "").strip()
META_VERIFY_TOKEN = os.getenv("META_VERIFY_TOKEN", "vani_meta_verify_token_2026").strip()
META_API_VERSION = os.getenv("META_API_VERSION", "v21.0").strip()

_VERCEL_HOST = os.getenv("VERCEL_PROJECT_PRODUCTION_URL") or os.getenv("VERCEL_URL") or ""
_DEFAULT_PUBLIC_URL = f"https://{_VERCEL_HOST}" if _VERCEL_HOST else f"http://localhost:{PORT}"
PUBLIC_SERVER_URL = os.getenv("PUBLIC_SERVER_URL", _DEFAULT_PUBLIC_URL).strip().rstrip("/")
ENABLE_FLASHRANK = os.getenv("ENABLE_FLASHRANK", "false").strip().lower() == "true"


def get_dependency_status() -> dict[str, Any]:
    """Return transparent runtime capability & optional API-key status."""
    groq_ok = bool(GROQ_API_KEY)
    qdrant_ok = bool(QDRANT_CLOUD_URL and QDRANT_CLOUD_API_KEY)
    twilio_ok = bool(TWILIO_ACCOUNT_SID and TWILIO_AUTH_TOKEN)
    meta_ok = bool(META_ACCESS_TOKEN and META_PHONE_NUMBER_ID)
    wispr_ok = bool(WISPR_API_KEY)
    ffmpeg_ok = bool(shutil.which("ffmpeg"))

    return {
        "mode": "cloud_accelerated" if (groq_ok and qdrant_ok) else "zero_key_local_hybrid",
        "catalog_exists": CATALOG_PATH.exists(),
        "ffmpeg_available": ffmpeg_ok,
        "services": {
            "wispr_flow_api": {
                "configured": wispr_ok,
                "status": "configured" if wispr_ok else "key not set (using Browser Mic / Wispr desktop dictation + fallback)",
            },
            "groq_stt_llm": {
                "configured": groq_ok,
                "status": f"configured (STT: {GROQ_STT_MODEL}, LLM: {GROQ_MODEL})" if groq_ok else "key not set (using local grounded synthesis + browser speech)",
            },
            "qdrant_cloud": {
                "configured": qdrant_ok,
                "status": "configured" if qdrant_ok else "key not set (using bundled 1,925-scheme BM25+metadata engine)",
            },
            "twilio_voice_whatsapp": {
                "configured": twilio_ok,
                "status": "configured" if twilio_ok else "key not set (webhook endpoints ready in simulation mode)",
            },
            "meta_whatsapp_cloud": {
                "configured": meta_ok,
                "status": "configured" if meta_ok else "key not set (webhook handshake active; outbound send skipped)",
            },
            "edge_tts": {
                "configured": True,
                "status": "no key required (free neural TTS with browser Web Speech fallback)",
            },
        },
    }
