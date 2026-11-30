"""Speech-to-Text, language detection, text cleaning, and free neural TTS."""

from __future__ import annotations

import asyncio
import base64
import io
import logging
import os
import re
import subprocess
import time
import uuid
from pathlib import Path
from typing import Any

import httpx

from app.config import (
    AUDIO_CACHE_DIR,
    AUDIO_MAX_AGE_SECONDS,
    GROQ_API_KEY,
    GROQ_STT_FALLBACK_MODEL,
    GROQ_STT_MODEL,
    IS_SERVERLESS,
    SARVAM_API_KEY,
)

log = logging.getLogger(__name__)

SAFE_AUDIO_FILENAME_RE = re.compile(r"^[a-zA-Z0-9_\-]+\.(mp3|ogg|wav)$")

SUPPORTED_LANGUAGES: dict[str, dict[str, str]] = {
    "en-IN": {"name": "Indian English", "voice": "en-IN-NeerjaNeural", "currency": "Rs."},
    "hi-IN": {"name": "Hindi", "voice": "hi-IN-SwaraNeural", "currency": "रुपये"},
    "te-IN": {"name": "Telugu", "voice": "te-IN-ShrutiNeural", "currency": "రూపాయలు"},
    "ta-IN": {"name": "Tamil", "voice": "ta-IN-PallaviNeural", "currency": "ரூபாய்"},
    "kn-IN": {"name": "Kannada", "voice": "kn-IN-SapnaNeural", "currency": "ರೂಪಾಯಿ"},
    "ml-IN": {"name": "Malayalam", "voice": "ml-IN-SobhanaNeural", "currency": "രൂപ"},
    "mr-IN": {"name": "Marathi", "voice": "mr-IN-AarohiNeural", "currency": "रुपये"},
    "bn-IN": {"name": "Bengali", "voice": "bn-IN-TanishaaNeural", "currency": "টাকা"},
    "gu-IN": {"name": "Gujarati", "voice": "gu-IN-DhwaniNeural", "currency": "રૂપિયા"},
    "pa-IN": {"name": "Punjabi", "voice": "pa-IN-VaaniNeural", "currency": "ਰੁਪਏ"},
    "or-IN": {"name": "Odia", "voice": "or-IN-SubhasiniNeural", "currency": "ଟଙ୍କା"},
    "as-IN": {"name": "Assamese", "voice": "as-IN-YashicaNeural", "currency": "টকা"},
}

_SCRIPT_DETECT = [
    ("te-IN", "\u0c00", "\u0c7f"),
    ("kn-IN", "\u0c80", "\u0cff"),
    ("hi-IN", "\u0900", "\u097f"),
    ("ta-IN", "\u0b80", "\u0bff"),
    ("ml-IN", "\u0d00", "\u0d7f"),
    ("gu-IN", "\u0a80", "\u0aff"),
    ("pa-IN", "\u0a00", "\u0a7f"),
    ("or-IN", "\u0b00", "\u0b7f"),
    ("bn-IN", "\u0980", "\u09ff"),
]

_LANG_ALIASES = {
    "en": "en-IN", "english": "en-IN", "en-in": "en-IN",
    "hi": "hi-IN", "hindi": "hi-IN", "hi-in": "hi-IN",
    "te": "te-IN", "telugu": "te-IN", "te-in": "te-IN",
    "ta": "ta-IN", "tamil": "ta-IN", "ta-in": "ta-IN",
    "kn": "kn-IN", "kannada": "kn-IN", "kn-in": "kn-IN",
    "ml": "ml-IN", "malayalam": "ml-IN", "ml-in": "ml-IN",
    "mr": "mr-IN", "marathi": "mr-IN", "mr-in": "mr-IN",
    "bn": "bn-IN", "bengali": "bn-IN", "bn-in": "bn-IN",
    "gu": "gu-IN", "gujarati": "gu-IN", "gu-in": "gu-IN",
    "pa": "pa-IN", "punjabi": "pa-IN", "pa-in": "pa-IN",
    "or": "or-IN", "odia": "or-IN", "oriya": "or-IN", "or-in": "or-IN",
    "as": "as-IN", "assamese": "as-IN", "as-in": "as-IN",
}

_MD_LINK_RE = re.compile(r"\[([^\]]+)\]\([^)]+\)")
_URL_RE = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)
_EMOJI_RE = re.compile(
    r"[\U00010000-\U0010ffff\u2600-\u27bf\ufe00-\ufe0f\u200d]+",
    re.UNICODE,
)


def normalize_language_code(raw_lang: str, fallback: str = "en-IN") -> str:
    """Normalize ISO/name/locale strings to supported BCP-47 Indian locale codes."""
    if not raw_lang:
        return fallback
    clean = raw_lang.strip().lower()
    if clean in _LANG_ALIASES:
        return _LANG_ALIASES[clean]
    if clean.endswith("-in") and clean[:-3] in _LANG_ALIASES:
        return _LANG_ALIASES[clean[:-3]]
    return fallback


def detect_lang_from_script(text: str, fallback: str = "en-IN") -> str:
    """Detect Indian language via Unicode script character density (>=15%)."""
    if not text:
        return fallback
    non_space = [c for c in text if not c.isspace()]
    if not non_space:
        return fallback

    total = len(non_space)
    best_lang, best_count = fallback, 0
    for lang, lo, hi in _SCRIPT_DETECT:
        count = sum(1 for c in non_space if lo <= c <= hi)
        if count > best_count and (count / total) >= 0.15:
            best_count, best_lang = count, lang
    return best_lang


def resolve_language(transcript: str, raw_model_lang: str = "", preferred_lang: str = "en-IN") -> str:
    """Resolve final BCP-47 language from script, model LID, and session preference."""
    model_lang = normalize_language_code(raw_model_lang, fallback="")
    script_lang = detect_lang_from_script(transcript, fallback="")

    if script_lang:
        if script_lang == "hi-IN" and model_lang == "mr-IN":
            return "mr-IN"
        return script_lang
    if model_lang in SUPPORTED_LANGUAGES:
        return model_lang
    return preferred_lang if preferred_lang in SUPPORTED_LANGUAGES else "en-IN"


def clean_text_for_speech(text: str, lang_code: str = "en-IN", max_chars: int = 480) -> str:
    """Strip URLs, Markdown, and emojis; expand currency; slice at sentence boundaries."""
    if not text:
        return ""

    cleaned = _MD_LINK_RE.sub(r"\1", text)
    cleaned = _URL_RE.sub("", cleaned)
    cleaned = _EMOJI_RE.sub(" ", cleaned)
    cleaned = re.sub(r"^[#>\-\*\+•]+\s*", "", cleaned, flags=re.MULTILINE)
    cleaned = re.sub(r"[*_~`#\[\]{}]", "", cleaned)

    currency_word = SUPPORTED_LANGUAGES.get(lang_code, SUPPORTED_LANGUAGES["en-IN"])["currency"]
    if lang_code.startswith("en"):
        cleaned = re.sub(r"₹\s*([0-9,]+(?:\.[0-9]+)?)", rf"{currency_word} \1", cleaned)
    else:
        cleaned = re.sub(r"₹\s*([0-9,]+(?:\.[0-9]+)?)", rf"\1 {currency_word}", cleaned)

    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if len(cleaned) <= max_chars:
        return cleaned

    slice_region = cleaned[:max_chars]
    for sep in (". ", "। ", "! ", "? "):
        idx = slice_region.rfind(sep)
        if idx >= int(max_chars * 0.45):
            return slice_region[: idx + 1].strip()

    space_idx = slice_region.rfind(" ")
    if space_idx > 20:
        return slice_region[:space_idx].strip() + "..."
    return slice_region.strip()


def transcribe_audio_bytes(
    audio_bytes: bytes,
    filename: str = "voice.webm",
    preferred_lang: str = "en-IN",
    transcript_hint: str = "",
    explicit_lang: str = "",
) -> dict[str, Any]:
    """Transcribe voice audio via Groq Whisper (whisper-large-v3 first), with zero-key hint fallback."""
    hint = (transcript_hint or "").strip()
    has_audio = bool(audio_bytes and len(audio_bytes) >= 64)

    # Prefer Groq whisper-large-v3 whenever GROQ_API_KEY is configured and audio is captured
    if GROQ_API_KEY and has_audio:
        try:
            from groq import Groq

            client = Groq(api_key=GROQ_API_KEY)
            ext = Path(filename).suffix.lower() or ".webm"
            mime_map = {
                ".ogg": "audio/ogg",
                ".mp3": "audio/mpeg",
                ".wav": "audio/wav",
                ".m4a": "audio/mp4",
                ".webm": "audio/webm",
            }
            mime = mime_map.get(ext, "audio/webm")
            lang_hint = normalize_language_code(explicit_lang, fallback="").split("-")[0] if explicit_lang else ""
            stt_candidates = list(dict.fromkeys([GROQ_STT_MODEL, GROQ_STT_FALLBACK_MODEL]))

            for model_name in stt_candidates:
                if not model_name:
                    continue
                try:
                    kwargs: dict[str, Any] = {
                        "file": (f"audio{ext}", io.BytesIO(audio_bytes), mime),
                        "model": model_name,
                        "response_format": "verbose_json",
                        "temperature": 0.0,
                    }
                    if lang_hint:
                        kwargs["language"] = lang_hint
                    res = client.audio.transcriptions.create(**kwargs)
                    text = (getattr(res, "text", "") or "").strip()
                    if text:
                        raw_lid = getattr(res, "language", "") or ""
                        lang = resolve_language(text, raw_lid, preferred_lang=preferred_lang)
                        return {
                            "transcript": text,
                            "detected_lang": lang,
                            "provider": f"groq:{model_name}",
                            "key_not_set": False,
                        }
                except Exception as inner_exc:
                    log.warning("Groq Whisper %s failed: %s", model_name, inner_exc)
        except Exception as exc:
            log.warning("Groq STT initialization failed: %s", exc)

    if hint:
        lang = resolve_language(hint, explicit_lang, preferred_lang=preferred_lang)
        return {
            "transcript": hint,
            "detected_lang": lang,
            "provider": "browser_or_wispr_voice",
            "key_not_set": False,
        }

    if not has_audio:
        return {
            "transcript": "",
            "detected_lang": preferred_lang,
            "provider": "empty_audio",
            "key_not_set": False,
            "error": "No speech captured. Please speak closer to your microphone or try a sample query.",
        }

    if not GROQ_API_KEY:
        return {
            "transcript": "",
            "detected_lang": preferred_lang,
            "provider": "groq_whisper",
            "key_not_set": True,
            "error": "GROQ_API_KEY not set — raw audio upload transcription requires GROQ_API_KEY, or use Live Mic (Web Speech / Wispr Flow) or Sample Voice Queries.",
        }

    return {
        "transcript": "",
        "detected_lang": preferred_lang,
        "provider": "stt_failed",
        "key_not_set": False,
        "error": "Could not transcribe the audio recording. Please speak clearly or try text/Wispr dictation.",
    }


def _convert_to_ogg_opus(src_path: Path, dst_path: Path) -> bool:
    """Transcode audio to WhatsApp-native Push-To-Talk 16 kHz mono OGG Opus."""
    try:
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(src_path),
                "-c:a", "libopus", "-b:a", "24k", "-vbr", "on",
                "-ar", "16000", "-ac", "1", str(dst_path),
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=15,
            check=True,
        )
        return dst_path.is_file() and dst_path.stat().st_size > 0
    except Exception as exc:
        log.debug("OGG Opus conversion skipped (%s)", exc)
        return False


async def synthesize_speech_async(
    text: str,
    lang_code: str = "en-IN",
    *,
    as_ogg_ptt: bool = False,
) -> dict[str, Any]:
    """Synthesize spoken audio via free Edge-TTS (or Sarvam/gTTS), never failing requests."""
    spoken = clean_text_for_speech(text, lang_code=lang_code)
    if not spoken:
        return {"filename": "", "provider": "none"}

    locale = normalize_language_code(lang_code)
    short_lang = locale.split("-")[0]
    voice = SUPPORTED_LANGUAGES.get(locale, SUPPORTED_LANGUAGES["en-IN"])["voice"]
    stem = f"vani_{uuid.uuid4().hex[:12]}"
    mp3_path = AUDIO_CACHE_DIR / f"{stem}.mp3"

    # 1. Optional Sarvam AI Indic Neural TTS when key is set
    if SARVAM_API_KEY and short_lang in {"te", "hi", "ta", "kn", "bn", "mr", "gu", "pa", "ml"}:
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                r = await client.post(
                    "https://api.sarvam.ai/text-to-speech",
                    headers={"api-subscription-key": SARVAM_API_KEY, "Content-Type": "application/json"},
                    json={"inputs": [spoken[:500]], "target_language_code": locale, "speaker": "meera", "model": "bulbul:v1"},
                )
            if r.status_code == 200:
                audio_bytes = base64.b64decode(r.json()["audios"][0])
                tmp = mp3_path.with_suffix(".tmp")
                tmp.write_bytes(audio_bytes)
                os.replace(tmp, mp3_path)
                return await _finalize_tts_file(mp3_path, stem, "sarvam_bulbul", as_ogg_ptt)
        except Exception as exc:
            log.debug("Sarvam TTS skipped (%s)", exc)

    # 2. Free Microsoft Edge-TTS Neural Voices (Zero API Key)
    try:
        import edge_tts

        tmp = mp3_path.with_suffix(".tmp")
        communicate = edge_tts.Communicate(spoken, voice)
        await asyncio.wait_for(communicate.save(str(tmp)), timeout=12.0)
        if tmp.is_file() and tmp.stat().st_size > 0:
            os.replace(tmp, mp3_path)
            return await _finalize_tts_file(mp3_path, stem, f"edge_tts:{voice}", as_ogg_ptt)
        tmp.unlink(missing_ok=True)
    except Exception as exc:
        log.debug("Edge-TTS skipped (%s)", exc)

    # 3. Free gTTS fallback
    try:
        from gtts import gTTS

        def _save_gtts() -> None:
            tld = "co.in" if short_lang == "en" else "com"
            tts = gTTS(text=spoken[:350], lang=short_lang, tld=tld, slow=False)
            tts.save(str(mp3_path))

        await asyncio.to_thread(_save_gtts)
        if mp3_path.is_file() and mp3_path.stat().st_size > 0:
            return await _finalize_tts_file(mp3_path, stem, f"gtts:{short_lang}", as_ogg_ptt)
    except Exception as exc:
        log.debug("gTTS fallback skipped (%s)", exc)

    return {"filename": "", "provider": "browser_speech_synthesis"}


async def _finalize_tts_file(mp3_path: Path, stem: str, provider: str, as_ogg_ptt: bool) -> dict[str, Any]:
    target_path = mp3_path
    final_provider = provider
    mime = "audio/mpeg"
    if as_ogg_ptt:
        ogg_path = AUDIO_CACHE_DIR / f"{stem}.ogg"
        if await asyncio.to_thread(_convert_to_ogg_opus, mp3_path, ogg_path):
            mp3_path.unlink(missing_ok=True)
            target_path = ogg_path
            final_provider = f"{provider}+opus_ptt"
            mime = "audio/ogg"

    res: dict[str, Any] = {"filename": target_path.name, "provider": final_provider}
    if IS_SERVERLESS and target_path.is_file():
        try:
            b64 = base64.b64encode(target_path.read_bytes()).decode("ascii")
            res["data_url"] = f"data:{mime};base64,{b64}"
            target_path.unlink(missing_ok=True)
        except Exception as exc:
            log.debug("Inline serverless audio encode skipped (%s)", exc)
    return res


def resolve_safe_audio_path(filename: str) -> Path | None:
    """Validate audio filename and resolve safely within AUDIO_CACHE_DIR."""
    if not filename or ".." in filename or "/" in filename or "\\" in filename:
        return None
    if not SAFE_AUDIO_FILENAME_RE.match(filename):
        return None
    base = AUDIO_CACHE_DIR.resolve()
    candidate = (AUDIO_CACHE_DIR / filename).resolve()
    try:
        candidate.relative_to(base)
    except ValueError:
        return None
    return candidate if candidate.is_file() else None


def cleanup_old_audio_files(max_age_seconds: int = AUDIO_MAX_AGE_SECONDS) -> int:
    """Delete cached outbound audio clips older than max_age_seconds."""
    removed = 0
    now = time.time()
    for ext in ("*.mp3", "*.ogg", "*.wav"):
        for f in AUDIO_CACHE_DIR.glob(ext):
            try:
                if f.is_file() and (now - f.stat().st_mtime > max_age_seconds):
                    f.unlink(missing_ok=True)
                    removed += 1
            except OSError:
                pass
    return removed
