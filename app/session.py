"""Thread-safe atomic conversation session persistence (in-memory + disk)."""

from __future__ import annotations

import json
import os
import threading
import time
from typing import Any

from app.config import SESSION_TTL_SECONDS, SESSIONS_DIR

_IN_MEMORY_SESSIONS: dict[str, dict[str, Any]] = {}
_SESSION_LOCK = threading.Lock()
_MAX_TURNS = 12


def _clean_session_id(session_id: str) -> str:
    cleaned = "".join(c for c in (session_id or "") if c.isalnum() or c in ("-", "_"))
    return cleaned[:64] or "default_citizen"


def _default_session() -> dict[str, Any]:
    return {
        "timestamp": time.time(),
        "lang": "en-IN",
        "history": [],
    }


def get_session(session_id: str) -> dict[str, Any]:
    """Load an active session from memory or disk, resetting expired sessions."""
    sid = _clean_session_id(session_id)
    now = time.time()

    with _SESSION_LOCK:
        cached = _IN_MEMORY_SESSIONS.get(sid)
        if cached and (now - cached.get("timestamp", 0.0) <= SESSION_TTL_SECONDS):
            return dict(cached)

    disk_path = SESSIONS_DIR / f"{sid}.json"
    if disk_path.exists():
        try:
            data = json.loads(disk_path.read_text(encoding="utf-8"))
            if now - data.get("timestamp", 0.0) <= SESSION_TTL_SECONDS:
                with _SESSION_LOCK:
                    _IN_MEMORY_SESSIONS[sid] = data
                return dict(data)
        except Exception:
            pass

    return _default_session()


def update_session(
    session_id: str,
    *,
    role: str | None = None,
    content: str | None = None,
    lang: str | None = None,
    history: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    """Update conversation turns/language and persist atomically to disk."""
    sid = _clean_session_id(session_id)
    session = get_session(sid)
    turns = list(session.get("history", []))

    if history is not None:
        turns = list(history)
    elif role and content:
        turns.append({"role": role, "content": content})

    session["history"] = turns[-_MAX_TURNS:]
    if lang:
        session["lang"] = lang
    session["timestamp"] = time.time()

    with _SESSION_LOCK:
        _IN_MEMORY_SESSIONS[sid] = session

    target_file = SESSIONS_DIR / f"{sid}.json"
    temp_file = SESSIONS_DIR / f"{sid}.tmp.{os.getpid()}.{threading.get_ident()}"
    try:
        temp_file.write_text(json.dumps(session, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(temp_file, target_file)
    except Exception:
        temp_file.unlink(missing_ok=True)

    return dict(session)
