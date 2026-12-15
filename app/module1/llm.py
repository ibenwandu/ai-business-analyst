"""Closed-list LLM adapters for Module 1.

Users connect their own provider from a fixed allow-list. No arbitrary base URLs,
no arbitrary model names, no key ever returned to the browser or written to the repo.
Keys are stored locally at <AIBA_STATE_DIR>/llm.json (best-effort 0600); env vars
(AIBA_LLM_PROVIDER / AIBA_LLM_MODEL / AIBA_LLM_API_KEY) override the file.

Used for:
  * free-text process extraction (validated, deterministic fallback on any error)
  * phrasing the AI-led interviewer's next message (state machine stays local)
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

import httpx

from app.module1 import store

PROVIDERS: dict[str, dict[str, Any]] = {
    "openai": {"label": "OpenAI", "base": "https://api.openai.com/v1", "models": ["gpt-4.1-mini", "gpt-4.1", "gpt-4o-mini", "gpt-4o"]},
    "anthropic": {"label": "Anthropic", "base": "https://api.anthropic.com/v1", "models": ["claude-sonnet-4-5", "claude-haiku-4-5", "claude-opus-4-1"]},
    "google": {"label": "Google Gemini", "base": "https://generativelanguage.googleapis.com/v1beta", "models": ["gemini-2.5-flash", "gemini-2.5-pro", "gemini-2.0-flash"]},
    "mistral": {"label": "Mistral", "base": "https://api.mistral.ai/v1", "models": ["mistral-small-latest", "mistral-medium-latest", "mistral-large-latest"]},
    "groq": {"label": "Groq", "base": "https://api.groq.com/openai/v1", "models": ["llama-3.3-70b-versatile", "llama-3.1-8b-instant", "openai/gpt-oss-120b"]},
    "ollama": {"label": "Ollama (local)", "base": "http://127.0.0.1:11434", "models": ["llama3.2", "qwen2.5", "mistral", "phi4"]},
}
OLLAMA_HOSTS = {"http://127.0.0.1:11434", "http://localhost:11434"}
TIMEOUT = 30.0
_CONFIG_FILE = store.STATE_DIR / "llm.json"


class LLMError(RuntimeError):
    pass


def _clean(value: Any, limit: int = 200) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()[:limit]


def providers_public() -> list[dict[str, Any]]:
    return [{"id": pid, "label": p["label"], "models": list(p["models"])} for pid, p in PROVIDERS.items()]


def _read_file() -> dict[str, Any]:
    try:
        d = json.loads(_CONFIG_FILE.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def load_config() -> dict[str, Any]:
    """Provider config; environment wins over the local settings file. Never log the key."""
    env_provider = (os.environ.get("AIBA_LLM_PROVIDER") or "").strip().lower()
    f = _read_file()
    provider = env_provider or str(f.get("provider") or "").strip().lower()
    model = (os.environ.get("AIBA_LLM_MODEL") if env_provider else "") or str(f.get("model") or "")
    key = (os.environ.get("AIBA_LLM_API_KEY") if env_provider else "") or str(f.get("api_key") or "")
    if provider not in PROVIDERS:
        provider = ""
    if provider and model not in PROVIDERS[provider]["models"]:
        model = ""
    if provider and (not model or (provider != "ollama" and not key)):
        provider = ""
    return {"provider": provider, "model": model, "api_key": key, "source": "env" if env_provider else ("file" if provider else "none")}


def status() -> dict[str, Any]:
    cfg = load_config()
    return {"configured": bool(cfg["provider"]), "provider": cfg["provider"], "model": cfg["model"],
            "source": cfg["source"], "providers": providers_public()}


def save_config(provider: str, model: str, api_key: str) -> dict[str, Any]:
    provider = (provider or "").strip().lower()
    if provider not in PROVIDERS:
        raise LLMError("Provider is not on the allowed list.")
    allowed = PROVIDERS[provider]["models"]
    if model not in allowed:
        raise LLMError("Model is not on the allowed list for this provider.")
    key = (api_key or "").strip()
    if len(key) > 4096:
        raise LLMError("API key is too long.")
    # Preserve the existing key when the user leaves the field blank while editing.
    old = _read_file()
    if provider != "ollama" and not key:
        if old.get("provider") == provider and old.get("model") == model and old.get("api_key"):
            key = str(old["api_key"])
        else:
            raise LLMError("API key is required for this provider.")
    data = {"provider": provider, "model": model, "api_key": key}
    try:
        _CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
        tmp = _CONFIG_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(data), encoding="utf-8")
        try:
            os.chmod(tmp, 0o600)
        except OSError:
            pass
        os.replace(tmp, _CONFIG_FILE)
        try:
            os.chmod(_CONFIG_FILE, 0o600)
        except OSError:
            pass
    except OSError as exc:
        raise LLMError("Could not save LLM settings.") from exc
    return status()


def clear_config() -> dict[str, Any]:
    try:
        _CONFIG_FILE.unlink(missing_ok=True)
    except OSError:
        pass
    return status()


def _post_json(url: str, headers: dict[str, str], payload: dict[str, Any]) -> dict[str, Any]:
    """Single fixed-host POST. Redirects are refused; errors never echo credentials."""
    try:
        with httpx.Client(timeout=TIMEOUT, follow_redirects=False) as client:
            r = client.post(url, headers=headers, json=payload)
    except httpx.HTTPError as exc:
        raise LLMError("LLM endpoint could not be reached.") from exc
    if r.status_code != 200:
        raise LLMError(f"LLM endpoint returned HTTP {r.status_code}.")
    try:
        data = r.json()
    except ValueError as exc:
        raise LLMError("LLM endpoint returned invalid JSON.") from exc
    if not isinstance(data, dict):
        raise LLMError("LLM endpoint returned an unexpected response.")
    return data


def complete(system: str, user: str, *, max_tokens: int = 700) -> str:
    """One completion through the configured, allow-listed provider."""
    cfg = load_config()
    provider, model, key = cfg["provider"], cfg["model"], cfg["api_key"]
    if not provider:
        raise LLMError("No LLM is connected.")
    base = PROVIDERS[provider]["base"]
    try:
        if provider in ("openai", "mistral", "groq"):
            data = _post_json(base + "/chat/completions", {"Authorization": "Bearer " + key, "Content-Type": "application/json"},
                              {"model": model, "temperature": 0.2, "max_tokens": max_tokens,
                               "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]})
            text = data.get("choices", [{}])[0].get("message", {}).get("content", "")
        elif provider == "anthropic":
            data = _post_json(base + "/messages", {"x-api-key": key, "anthropic-version": "2023-06-01", "Content-Type": "application/json"},
                              {"model": model, "max_tokens": max_tokens, "system": system,
                               "messages": [{"role": "user", "content": user}]})
            parts = data.get("content", [])
            text = "".join(str(p.get("text", "")) for p in parts if isinstance(p, dict) and p.get("type") == "text")
        elif provider == "google":
            url = base + "/models/" + model + ":generateContent"
            data = _post_json(url, {"Content-Type": "application/json", "x-goog-api-key": key},
                              {"systemInstruction": {"parts": [{"text": system}]},
                               "contents": [{"role": "user", "parts": [{"text": user}]}],
                               "generationConfig": {"temperature": 0.2, "maxOutputTokens": max_tokens}})
            parts = data.get("candidates", [{}])[0].get("content", {}).get("parts", [])
            text = "".join(str(p.get("text", "")) for p in parts if isinstance(p, dict))
        elif provider == "ollama":
            data = _post_json("http://127.0.0.1:11434/api/chat", {"Content-Type": "application/json"},
                              {"model": model, "stream": False, "options": {"temperature": 0.2, "num_predict": max_tokens},
                               "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]})
            text = data.get("message", {}).get("content", "")
        else:
            raise LLMError("Unsupported provider.")
    except LLMError:
        raise
    except (KeyError, IndexError, TypeError) as exc:
        raise LLMError("LLM endpoint returned an unexpected response.") from exc
    text = str(text or "").strip()
    if not text:
        raise LLMError("LLM returned an empty response.")
    return text[:4000]


def _json_block(text: str) -> Any:
    """Accept a bare JSON object or one fenced code block; nothing else."""
    raw = (text or "").strip()
    fenced = re.search(r"```(?:json)?\s*([\s\S]*?)```", raw)
    if fenced:
        raw = fenced.group(1).strip()
    if not raw.startswith("{"):
        start, end = raw.find("{"), raw.rfind("}")
        if start < 0 or end <= start:
            raise ValueError("no object")
        raw = raw[start:end + 1]
    return json.loads(raw)


def extract_process_llm(description: str, title: str = "") -> dict[str, Any]:
    """Use the connected LLM to structure free text; deterministic fallback on any failure."""
    from app.module1 import extractor
    system = (
        "You extract a process description into JSON only. Never invent steps, roles, systems or exceptions. "
        "Preserve the user's words. Return one JSON object with keys: title (string), trigger (string), "
        "steps (array of strings), decisions (array of strings), exceptions (array of strings), roles (array of strings), "
        "systems (array of strings), open_questions (array of strings). If the description is too thin, put the gap in open_questions."
    )
    user = "Process name: " + (title or "untitled") + "\n\nDescription:\n" + description[:6000]
    try:
        data = _json_block(complete(system, user, max_tokens=900))
        if not isinstance(data, dict):
            raise ValueError("not an object")
        def arr(key: str) -> list[str]:
            v = data.get(key) or []
            if not isinstance(v, list):
                raise ValueError(key)
            return [str(x).strip()[:160] for x in v if str(x).strip()][:20]
        trigger = _clean(data.get("trigger"), 160)
        steps = arr("steps")
        if not trigger or len(steps) < 1:
            raise ValueError("thin")
        model = extractor.guided_model(
            _clean(data.get("title") or title or "Process", 120), trigger, "\n".join(steps),
            "\n".join(arr("decisions")), "\n".join(arr("exceptions")),
            "\n".join(arr("roles")), "\n".join(arr("systems")),
        )
        model["source_text"] = "LLM: " + load_config()["provider"] + "/" + load_config()["model"]
        extra = arr("open_questions")
        if extra:
            model["open_questions"] = (model.get("open_questions") or []) + extra[:6]
        return model
    except Exception:
        model = extractor.extract_process(description, title)
        model["source_text"] = "Local extractor (LLM unavailable or invalid output)"
        return model


def interviewer_message(state: dict[str, Any], default_reply: str) -> str:
    """Let the connected LLM phrase the next interviewer message; state/extraction stay local."""
    if not load_config()["provider"] or state.get("stage") == "readback":
        return default_reply
    system = (
        "You are the interviewer inside a process-discovery tool. Rephrase the next interviewer message so it is warm, "
        "clear and concise. Keep exactly one question. Do not add facts, steps, answers or extra questions. "
        "Do not change the meaning or the required topic. Return only the message text, max 60 words."
    )
    user = "Stage: " + str(state.get("stage")) + "\nCaptured answers: " + json.dumps(state.get("answers", {}))[:2500] + "\nNext message to rephrase: " + default_reply
    try:
        out = complete(system, user, max_tokens=200)
        return out[:800] if out else default_reply
    except Exception:
        return default_reply
