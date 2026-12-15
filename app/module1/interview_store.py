"""File-backed conversation store for the AI-led Module 1 intake."""
from __future__ import annotations

import json
import os
import uuid
from pathlib import Path
from typing import Any

from app.module1 import interview, store as session_store

STATE_FILE = session_store.STATE_DIR / "module1_interviews.json"


def _load() -> dict[str, Any]:
    if STATE_FILE.exists():
        try:
            data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("interviews"), dict):
                return data
        except (OSError, ValueError):
            pass
    return {"interviews": {}}


def _save(data: dict[str, Any]) -> None:
    try:
        STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        tmp = STATE_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
        os.replace(tmp, STATE_FILE)
    except OSError:
        pass


def create(title: str = "") -> dict[str, Any]:
    data = _load()
    iid = "ai-" + uuid.uuid4().hex[:10]
    s = interview.start(title)
    s.update({"id": iid, "created_at": session_store._now(), "title": title.strip() or "Process"})
    data["interviews"][iid] = s
    _save(data)
    return s


def get(iid: str) -> dict[str, Any] | None:
    return _load()["interviews"].get(iid)


def save(state: dict[str, Any]) -> None:
    data = _load()
    data["interviews"][state["id"]] = state
    _save(data)
