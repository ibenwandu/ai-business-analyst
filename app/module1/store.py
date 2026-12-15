"""Tiny file-backed session store for Module 1."""
from __future__ import annotations

import json
import os
import re
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

STATE_DIR = Path(os.environ.get("AIBA_STATE_DIR", str(Path.home() / ".aiba")))
STATE_FILE = STATE_DIR / "module1.json"
LOCK = threading.RLock()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _slug(text: str) -> str:
    value = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return value[:40] or "process"


def load() -> dict[str, Any]:
    if STATE_FILE.exists():
        try:
            data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("sessions"), dict):
                return data
        except (OSError, ValueError):
            pass
    return {"sessions": {}}


def save(state: dict[str, Any]) -> None:
    try:
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        tmp = STATE_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(state, indent=2), encoding="utf-8")
        os.replace(tmp, STATE_FILE)
    except OSError:
        pass


def create(title: str, model: dict[str, Any]) -> dict[str, Any]:
    state = load()
    sid = "m1-" + _slug(title) + "-" + uuid.uuid4().hex[:16]
    session = {
        "id": sid,
        "title": (title or "").strip()[:120] or model.get("title", "Untitled process")[:120],
        "created_at": _now(),
        "current_version": 1,
        "versions": [{"version": 1, "created_at": _now(), "summary": "Initial extraction from the description.", "model": model}],
        "messages": [{"role": "system", "text": "I turned your description into a step-wise outline and a first graph. Correct anything that does not match how the work actually happens.", "at": _now(), "version": 1}],
    }
    state["sessions"][sid] = session
    save(state)
    return session


def get(sid: str) -> dict[str, Any] | None:
    return load()["sessions"].get(sid)


def all_sessions() -> list[dict[str, Any]]:
    return sorted(load()["sessions"].values(), key=lambda s: s.get("created_at", ""), reverse=True)


def add_version(sid: str, model: dict[str, Any], summary: str, user_text: str, system_text: str) -> dict[str, Any]:
    state = load()
    session = state["sessions"].get(sid)
    if not session:
        raise KeyError(sid)
    version = int(session["current_version"]) + 1
    session["current_version"] = version
    session["versions"].append({"version": version, "created_at": _now(), "summary": summary, "model": model})
    session["messages"].append({"role": "user", "text": user_text, "at": _now(), "version": version})
    session["messages"].append({"role": "system", "text": system_text, "at": _now(), "version": version})
    save(state)
    return session
