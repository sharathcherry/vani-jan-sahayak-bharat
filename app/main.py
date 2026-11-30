"""Vani-Jan Sahayak FastAPI server (Build for Bharat — Round 2)."""

from __future__ import annotations

import asyncio
import logging
import time
from contextlib import asynccontextmanager
from typing import Any

from fastapi import BackgroundTasks, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.config import (
    GROQ_API_KEY,
    IS_SERVERLESS,
    META_ACCESS_TOKEN,
    META_API_VERSION,
    META_PHONE_NUMBER_ID,
    META_VERIFY_TOKEN,
    PORT,
    PUBLIC_SERVER_URL,
    STATIC_DIR,
    TWILIO_ACCOUNT_SID,
    TWILIO_AUTH_TOKEN,
    get_dependency_status,
)
from app.rag import SAMPLE_CITIZEN_QUERIES, get_catalog, run_rag_pipeline
from app.session import get_session, update_session
from app.speech import (
    SUPPORTED_LANGUAGES,
    cleanup_old_audio_files,
    resolve_language,
    resolve_safe_audio_path,
    synthesize_speech_async,
    transcribe_audio_bytes,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger(__name__)

_START_TIME = time.time()
_LAST_WATCHDOG: dict[str, Any] = {"checked_at": None, "status": "initializing"}


async def _background_watchdog_loop() -> None:
    """Periodically prune expired audio clips and refresh runtime health telemetry."""
    global _LAST_WATCHDOG
    while True:
        try:
            pruned = cleanup_old_audio_files()
            catalog = get_catalog()
            _LAST_WATCHDOG = {
                "checked_at": int(time.time()),
                "status": "healthy" if len(catalog.schemes) > 0 else "degraded",
                "schemes_loaded": len(catalog.schemes),
                "catalog_load_ms": catalog.load_ms,
                "pruned_audio_files": pruned,
            }
        except Exception as exc:
            _LAST_WATCHDOG = {"checked_at": int(time.time()), "status": "error", "detail": str(exc)}
        await asyncio.sleep(300)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    global _LAST_WATCHDOG
    catalog = get_catalog()
    log.info("Vani-Jan Sahayak ready: %d schemes loaded (mode=%s)", len(catalog.schemes), get_dependency_status()["mode"])
    _LAST_WATCHDOG = {
        "checked_at": int(time.time()),
        "status": "healthy" if len(catalog.schemes) > 0 else "degraded",
        "schemes_loaded": len(catalog.schemes),
        "catalog_load_ms": catalog.load_ms,
        "pruned_audio_files": 0,
    }
    watchdog_task = None if IS_SERVERLESS else asyncio.create_task(_background_watchdog_loop())
    try:
        yield
    finally:
        if watchdog_task is not None:
            watchdog_task.cancel()


app = FastAPI(
    title="Vani-Jan Sahayak — Voice-First Welfare Helpline",
    version="2.0.0",
    lifespan=lifespan,
)

if not STATIC_DIR.exists():
    try:
        STATIC_DIR.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
if STATIC_DIR.is_dir():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.middleware("http")
async def _static_no_cache_headers(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/static/") and not request.url.path.startswith("/static/audio/"):
        response.headers["Cache-Control"] = "no-cache"
    return response


class QueryRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=1000)
    lang: str = Field(default="")
    session_id: str = Field(default="web_citizen")
    speak_reply: bool = Field(default=True)


@app.get("/", response_class=HTMLResponse)
async def home():
    """Serve the Voice-First Web Application UI on the root port."""
    index_path = STATIC_DIR / "index.html"
    if not index_path.is_file():
        return HTMLResponse("<h1>Vani-Jan Sahayak</h1><p>UI file missing.</p>", status_code=500)
    return HTMLResponse(
        content=index_path.read_text(encoding="utf-8"),
        headers={"Cache-Control": "no-cache"},
    )


@app.get("/health")
async def health():
    catalog = get_catalog()
    deps = get_dependency_status()
    return {
        "status": "ok",
        "service": "vani-jan-sahayak",
        "mode": deps["mode"],
        "schemes_loaded": len(catalog.schemes),
        "uptime_seconds": round(time.time() - _START_TIME, 1),
    }


@app.get("/health/deep")
async def health_deep():
    catalog = get_catalog()
    deps = get_dependency_status()
    return {
        "status": "ok" if len(catalog.schemes) > 0 else "degraded",
        "uptime_seconds": round(time.time() - _START_TIME, 1),
        "schemes_loaded": len(catalog.schemes),
        "catalog_load_ms": catalog.load_ms,
        "supported_languages": list(SUPPORTED_LANGUAGES.keys()),
        "watchdog": _LAST_WATCHDOG,
        "dependencies": deps["services"],
        "ffmpeg_available": deps["ffmpeg_available"],
        "mode": deps["mode"],
    }


@app.get("/api/samples")
async def list_samples():
    """Return built-in regional citizen voice samples for instant testing."""
    return {"samples": SAMPLE_CITIZEN_QUERIES, "languages": SUPPORTED_LANGUAGES}


def _resolve_audio_url(tts_res: dict[str, Any]) -> str:
    if tts_res.get("data_url"):
        return str(tts_res["data_url"])
    fname = tts_res.get("filename") or ""
    return f"/audio/{fname}" if fname else ""


@app.post("/api/sample-voice/{sample_id}")
async def run_sample_voice(sample_id: str, session_id: str = "sample_demo"):
    """Execute end-to-end voice pipeline for a built-in regional citizen persona."""
    sample = next((s for s in SAMPLE_CITIZEN_QUERIES if s["id"] == sample_id), None)
    if not sample:
        raise HTTPException(status_code=404, detail="Sample persona not found")

    session = get_session(session_id)
    rag_res = await run_rag_pipeline(
        sample["spoken_text"],
        lang_code=sample["lang"],
        history=session.get("history", []),
        english_hint=sample["english_hint"],
    )
    tts_res = await synthesize_speech_async(rag_res["answer"], lang_code=sample["lang"])
    update_session(session_id, role="user", content=sample["spoken_text"], lang=sample["lang"])
    update_session(session_id, role="assistant", content=rag_res["answer"], lang=sample["lang"])

    return {
        **rag_res,
        "sample_label": sample["label"],
        "audio_url": _resolve_audio_url(tts_res),
        "tts_provider": tts_res["provider"],
        "dependencies": get_dependency_status(),
    }


@app.post("/api/query")
async def api_query(payload: QueryRequest):
    """Handle Wispr Flow dictation, browser Web Speech transcript, or text queries."""
    session = get_session(payload.session_id)
    # If auto-detect is selected and user submits a fresh non-Indic English topic (not a tiny follow-up),
    # switch naturally back to Indian English instead of staying locked in a previous sample's Indic locale.
    preferred = session.get("lang", "en-IN")
    if not payload.lang and payload.query.isascii() and len(payload.query.split()) >= 3:
        preferred = "en-IN"
    detected_lang = resolve_language(
        payload.query,
        raw_model_lang=payload.lang,
        preferred_lang=preferred,
    )
    rag_res = await run_rag_pipeline(
        payload.query,
        lang_code=detected_lang,
        history=session.get("history", []),
    )

    tts_res = {"filename": "", "provider": "disabled"}
    if payload.speak_reply:
        tts_res = await synthesize_speech_async(rag_res["answer"], lang_code=rag_res["detected_lang"])

    update_session(payload.session_id, role="user", content=payload.query, lang=rag_res["detected_lang"])
    update_session(payload.session_id, role="assistant", content=rag_res["answer"], lang=rag_res["detected_lang"])

    return {
        **rag_res,
        "audio_url": _resolve_audio_url(tts_res),
        "tts_provider": tts_res["provider"],
        "dependencies": get_dependency_status(),
    }


@app.post("/api/voice-query")
async def api_voice_query(
    audio: UploadFile | None = File(default=None),
    lang: str = Form(default=""),
    session_id: str = Form(default="web_citizen"),
    transcript_hint: str = Form(default=""),
):
    """Handle raw microphone recordings, Wispr/Web-Speech hints, and spoken TTS replies."""
    session = get_session(session_id)
    audio_bytes = await audio.read() if audio is not None else b""
    filename = audio.filename if (audio and audio.filename) else "voice.webm"

    stt_res = await asyncio.to_thread(
        transcribe_audio_bytes,
        audio_bytes,
        filename=filename,
        preferred_lang=lang or session.get("lang", "en-IN"),
        transcript_hint=transcript_hint,
        explicit_lang=lang,
    )

    if not stt_res.get("transcript"):
        err_msg = stt_res.get("error") or "I couldn't hear clearly. Please speak closer to the mic or send a short text."
        return JSONResponse(
            {
                "query": "",
                "detected_lang": stt_res.get("detected_lang", "en-IN"),
                "stt_provider": stt_res.get("provider"),
                "key_not_set": bool(stt_res.get("key_not_set")),
                "answer": err_msg,
                "schemes": [],
                "audio_url": "",
                "dependencies": get_dependency_status(),
            },
            status_code=200,
        )

    rag_res = await run_rag_pipeline(
        stt_res["transcript"],
        lang_code=stt_res["detected_lang"],
        history=session.get("history", []),
    )
    tts_res = await synthesize_speech_async(rag_res["answer"], lang_code=rag_res["detected_lang"])

    update_session(session_id, role="user", content=stt_res["transcript"], lang=rag_res["detected_lang"])
    update_session(session_id, role="assistant", content=rag_res["answer"], lang=rag_res["detected_lang"])

    return {
        **rag_res,
        "stt_provider": stt_res["provider"],
        "key_not_set": False,
        "audio_url": _resolve_audio_url(tts_res),
        "tts_provider": tts_res["provider"],
        "dependencies": get_dependency_status(),
    }


@app.get("/audio/{filename:path}")
async def serve_audio(filename: str):
    """Serve synthesized MP3/OGG/WAV responses with strict path-traversal protection."""
    path = resolve_safe_audio_path(filename)
    if path is None:
        if ".." in filename or "/" in filename or "\\" in filename:
            raise HTTPException(status_code=400, detail="Invalid audio filename")
        raise HTTPException(status_code=404, detail="Audio clip not found")

    media_types = {".mp3": "audio/mpeg", ".ogg": "audio/ogg", ".wav": "audio/wav"}
    return FileResponse(path, media_type=media_types.get(path.suffix.lower(), "application/octet-stream"))


@app.post("/whatsapp", response_class=PlainTextResponse)
async def twilio_whatsapp_webhook(
    background_tasks: BackgroundTasks,
    From: str = Form(default=""),
    Body: str = Form(default=""),
    MediaUrl0: str = Form(default=""),
):
    """Twilio WhatsApp webhook supporting zero-key simulation and live OGG PTT replies."""
    phone_id = From.replace("whatsapp:", "").replace("+", "").strip() or "whatsapp_user"
    session = get_session(phone_id)
    query_text = Body.strip()

    if MediaUrl0 and not query_text:
        if not (TWILIO_ACCOUNT_SID and TWILIO_AUTH_TOKEN and GROQ_API_KEY):
            query_text = ""
            reply = (
                "Vani-Jan Sahayak received your WhatsApp voice note, but TWILIO/GROQ keys are not set "
                "on this local container. Please send a text question or test via the Web Voice UI."
            )
            return PlainTextResponse(f'<?xml version="1.0" encoding="UTF-8"?><Response><Message>{reply}</Message></Response>', media_type="application/xml")

    if not query_text:
        welcome = "Namaste! I am Vani-Jan Sahayak. Ask about any Indian government welfare scheme by voice or text."
        return PlainTextResponse(f'<?xml version="1.0" encoding="UTF-8"?><Response><Message>{welcome}</Message></Response>', media_type="application/xml")

    rag_res = await run_rag_pipeline(query_text, lang_code=session.get("lang", ""), history=session.get("history", []))
    update_session(phone_id, role="user", content=query_text, lang=rag_res["detected_lang"])
    update_session(phone_id, role="assistant", content=rag_res["answer"], lang=rag_res["detected_lang"])

    async def _prep_ptt() -> None:
        await synthesize_speech_async(rag_res["answer"], lang_code=rag_res["detected_lang"], as_ogg_ptt=True)

    background_tasks.add_task(_prep_ptt)
    safe_ans = rag_res["answer"].replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    xml = f'<?xml version="1.0" encoding="UTF-8"?><Response><Message>{safe_ans}</Message></Response>'
    return PlainTextResponse(xml, media_type="application/xml")


@app.get("/meta/webhook")
async def meta_webhook_verify(request: Request):
    """Meta WhatsApp Cloud API verification handshake."""
    mode = request.query_params.get("hub.mode")
    token = request.query_params.get("hub.verify_token")
    challenge = request.query_params.get("hub.challenge", "")
    if mode == "subscribe" and token == META_VERIFY_TOKEN:
        return Response(content=challenge, media_type="text/plain", status_code=200)
    raise HTTPException(status_code=403, detail="Verification token mismatch")


@app.post("/meta/webhook")
async def meta_webhook_incoming(request: Request):
    """Meta WhatsApp Cloud API message handler."""
    try:
        payload = await request.json()
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Invalid JSON") from exc

    if payload.get("object") != "whatsapp_business_account":
        return {"status": "ignored"}

    processed = 0
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            for msg in change.get("value", {}).get("messages", []):
                sender = msg.get("from", "meta_user")
                if msg.get("type") == "text":
                    body = msg.get("text", {}).get("body", "")
                    if body:
                        res = await run_rag_pipeline(body)
                        update_session(sender, role="user", content=body, lang=res["detected_lang"])
                        update_session(sender, role="assistant", content=res["answer"], lang=res["detected_lang"])
                        processed += 1
    return {
        "status": "ok",
        "processed": processed,
        "outbound_ready": bool(META_ACCESS_TOKEN and META_PHONE_NUMBER_ID),
        "meta_api_version": META_API_VERSION,
    }


@app.post("/voice/incoming", response_class=PlainTextResponse)
async def voice_incoming():
    """Twilio Phone IVR greeting and speech capture loop."""
    twiml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        "<Response>"
        '<Gather input="speech" action="/voice/answer" method="POST" language="en-IN" speechTimeout="auto">'
        '<Say voice="Polly.Aditi" language="en-IN">'
        "Namaste, welcome to Vani Jan Sahayak, the government welfare schemes helpline. "
        "Please speak your question after the beep."
        "</Say>"
        "</Gather>"
        '<Say voice="Polly.Aditi" language="en-IN">We did not hear a question. Please call back anytime.</Say>'
        "</Response>"
    )
    return PlainTextResponse(twiml, media_type="application/xml")


@app.post("/voice/answer", response_class=PlainTextResponse)
async def voice_answer(SpeechResult: str = Form(default=""), From: str = Form(default="caller")):
    """Twilio Phone IVR speech handler returning spoken answer and follow-up gather."""
    query = SpeechResult.strip()
    if not query:
        return PlainTextResponse(
            '<?xml version="1.0" encoding="UTF-8"?><Response><Say voice="Polly.Aditi" language="en-IN">Sorry, I could not catch that. Goodbye.</Say></Response>',
            media_type="application/xml",
        )
    session = get_session(From)
    rag_res = await run_rag_pipeline(query, lang_code=session.get("lang", "en-IN"), history=session.get("history", []))
    tts_res = await synthesize_speech_async(rag_res["answer"], lang_code=rag_res["detected_lang"])
    update_session(From, role="user", content=query, lang=rag_res["detected_lang"])
    update_session(From, role="assistant", content=rag_res["answer"], lang=rag_res["detected_lang"])

    if tts_res.get("filename") and not IS_SERVERLESS:
        audio_tag = f"<Play>{PUBLIC_SERVER_URL}/audio/{tts_res['filename']}</Play>"
    else:
        safe = rag_res["answer"].replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        audio_tag = f'<Say voice="Polly.Aditi" language="en-IN">{safe}</Say>'

    twiml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        "<Response>"
        f"{audio_tag}"
        '<Gather input="speech" action="/voice/answer" method="POST" language="en-IN" speechTimeout="auto">'
        '<Say voice="Polly.Aditi" language="en-IN">Do you have another question?</Say>'
        "</Gather>"
        "</Response>"
    )
    return PlainTextResponse(twiml, media_type="application/xml")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="0.0.0.0", port=PORT, reload=False)
