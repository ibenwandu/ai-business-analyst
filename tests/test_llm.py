import json

import pytest

from app.module1 import llm


def _isolate(monkeypatch, tmp_path):
    monkeypatch.delenv("AIBA_LLM_PROVIDER", raising=False)
    monkeypatch.delenv("AIBA_LLM_MODEL", raising=False)
    monkeypatch.delenv("AIBA_LLM_API_KEY", raising=False)
    monkeypatch.setattr(llm, "_CONFIG_FILE", tmp_path / "llm.json")


def test_unknown_provider_and_model_are_rejected(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    with pytest.raises(llm.LLMError):
        llm.save_config("evil", "gpt-4.1-mini", "sk-test")
    with pytest.raises(llm.LLMError):
        llm.save_config("openai", "my-arbitrary-model", "sk-test")
    with pytest.raises(llm.LLMError):
        llm.save_config("openai", "gpt-4.1-mini", "")


def test_status_never_returns_key_and_blank_keeps_existing_key(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    st = llm.save_config("openai", "gpt-4.1-mini", "sk-secret-123")
    assert st["configured"] is True and "api_key" not in json.dumps(st)
    assert "sk-secret-123" not in json.dumps(llm.status())
    llm.save_config("openai", "gpt-4.1-mini", "")           # keep existing key
    assert llm.load_config()["api_key"] == "sk-secret-123"
    assert llm.clear_config()["configured"] is False


def test_ollama_does_not_need_key(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    st = llm.save_config("ollama", "llama3.2", "")
    assert st["configured"] is True and st["provider"] == "ollama"


def test_extract_llm_validates_and_falls_back_on_error(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    payload = {"title": "Invoice approval", "trigger": "A supplier invoice arrives",
               "steps": ["Clerk checks the invoice", "Manager approves it"],
               "decisions": ["Manager approves if over $1,000"], "exceptions": ["Receipt is missing"],
               "roles": ["clerk", "manager"], "systems": ["ERP"], "open_questions": []}
    monkeypatch.setattr(llm, "complete", lambda *a, **k: json.dumps(payload))
    model = llm.extract_process_llm("A supplier invoice arrives. Clerk checks it. Manager approves it.")
    assert model["trigger"] == "A supplier invoice arrives"
    assert len(model["steps"]) == 2 and any(s["decision"] for s in model["steps"])
    assert model["source_text"].startswith("LLM:")
    monkeypatch.setattr(llm, "complete", lambda *a, **k: "not json at all")
    fallback = llm.extract_process_llm("When an invoice arrives, the AP clerk checks it. If the amounts match, the manager approves it. Then finance schedules payment.")
    assert fallback["source_text"].startswith("Local extractor")


def test_json_block_accepts_fenced_json_only():
    assert llm._json_block('Here:\n\n```json\n{"a": 1}\n```') == {"a": 1}
    with pytest.raises(Exception):
        llm._json_block("no object here")
