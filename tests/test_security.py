from fastapi.testclient import TestClient
from helpers import make_client

from app.main import app
from app.module1 import graph, llm


def test_cross_origin_post_is_refused():
    client = make_client()
    r = client.post("/m1/llm/clear", headers={"Origin": "https://evil.example"})
    assert r.status_code == 403
    r = client.post("/m1/llm/clear", headers={"Origin": "http://127.0.0.1:8900"})
    assert r.status_code in (200, 303)


def test_html_and_svg_exports_escape_script_payloads():
    model = {
        "title": "<script>alert(1)</script>",
        "trigger": "<img src=x onerror=alert(2)>",
        "steps": [{"id": "st-1", "text": "<script>alert(3)</script>", "actor": "", "system": "", "decision": False}],
        "exceptions": [], "roles": [], "systems": [], "open_questions": [],
    }
    html = graph.standalone_html(model)
    svg = graph.render_svg(model)
    assert "<script>alert(1)</script>" not in html
    assert "<img src=x" not in html
    assert "<script>alert(3)</script>" not in svg
    assert "&lt;script&gt;" in html


def test_llm_status_has_no_key_even_when_configured(monkeypatch, tmp_path):
    monkeypatch.delenv("AIBA_LLM_PROVIDER", raising=False)
    monkeypatch.setattr(llm, "_CONFIG_FILE", tmp_path / "llm.json")
    llm.save_config("openai", "gpt-4.1-mini", "sk-should-not-leak")
    s = llm.status()
    assert "sk-should-not-leak" not in str(s)
    assert "api_key" not in s


def test_pack_traversal_is_rejected():
    client = make_client()
    r = client.post("/new", data={"title": "x", "industry_pack": "..\\examples\\invoice-approval", "description": "x", "owner_name": "x", "sme_names": "a"}, follow_redirects=False)
    assert r.status_code == 400
    r2 = client.post("/new", data={"title": "x", "industry_pack": "/etc/passwd", "description": "x", "owner_name": "x", "sme_names": "a"}, follow_redirects=False)
    assert r2.status_code == 400


def test_unknown_host_and_unknown_process_are_rejected():
    client = make_client()
    assert client.get("/m1", headers={"Host": "evil.example"}).status_code == 400
    assert client.get("/process/no-such-process").status_code == 404
    assert client.get("/docs").status_code == 404


def test_oversized_post_is_refused():
    client = make_client()
    big = "x" * 270000
    r = client.post("/m1/llm/clear", content=big, headers={"Content-Type": "application/x-www-form-urlencoded"})
    assert r.status_code == 413


def test_reset_works_from_same_origin_and_clears_workspace():
    client = make_client()
    r = client.post("/reset", headers={"Origin": "http://127.0.0.1:8900"}, follow_redirects=False)
    assert r.status_code == 303
    home = client.get("/")
    assert b"Service request to close-out" not in home.content
    assert b"No processes in this workspace yet" in home.content


def test_reset_accepts_null_origin_only_for_same_origin_fetch():
    client = make_client()
    assert client.post("/reset", headers={"Origin": "null", "Sec-Fetch-Site": "cross-site"}, follow_redirects=False).status_code == 403
    assert client.post("/reset", headers={"Origin": "null", "Sec-Fetch-Site": "same-origin"}, follow_redirects=False).status_code == 303
