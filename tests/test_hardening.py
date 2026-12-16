"""Hardening added in the 2026-12-16 security review (see docs/SECURITY-CHANGELOG.md)."""
import os
import re
import stat
from datetime import date

import pytest
from fastapi.testclient import TestClient
from helpers import make_client

from app import main
from app.main import app


def _new_process(c):
    r = c.post("/new", data={"title": "Refund approval", "industry_pack": "finance-approvals",
                              "owner_name": "Pat Owner", "sme_names": "A\nB"}, follow_redirects=False)
    assert r.status_code == 303
    return re.search(r"/process/([^/]+)/", r.headers["location"]).group(1)


def test_requests_from_other_computers_are_refused():
    c = TestClient(app, base_url="http://127.0.0.1:8900", client=("10.0.0.5", 4000))
    assert c.get("/health").status_code == 403


def test_the_testserver_host_is_no_longer_allowed():
    c = TestClient(app, base_url="http://testserver", client=("127.0.0.1", 4000))
    assert c.get("/health").status_code == 400


def test_post_needs_the_session_cookie_and_the_apps_own_origin():
    bare = TestClient(app, base_url="http://127.0.0.1:8900", client=("127.0.0.1", 4000))
    assert bare.post("/reset").status_code == 403                       # no cookie, no Origin
    c = make_client()
    other_port = c.post("/reset", headers={"Origin": "http://localhost:3000"})
    assert other_port.status_code == 403                                # another local app
    assert c.post("/reset", headers={"Origin": "https://evil.example"}).status_code == 403
    assert c.post("/reset", follow_redirects=False).status_code == 303   # same origin, with cookie


def test_chunked_upload_cannot_bypass_the_size_cap():
    c = make_client()

    def body(n):
        yield b"description=" + b"a" * n

    assert c.post("/m1", content=body(400_000), headers={
        "Content-Type": "application/x-www-form-urlencoded"}).status_code == 413
    assert c.post("/m1", content=body(2_000), headers={
        "Content-Type": "application/x-www-form-urlencoded"}, follow_redirects=False).status_code == 303


def test_a_get_never_creates_an_interview():
    c = make_client()
    before = main.state()  # touch state; interviews live in their own store
    from app.module1 import interview_store
    n = len(interview_store._load()["interviews"])
    assert c.get("/m1/ai", follow_redirects=False).status_code == 303
    assert len(interview_store._load()["interviews"]) == n
    assert c.post("/m1/ai", follow_redirects=False).status_code == 303
    assert len(interview_store._load()["interviews"]) == n + 1


def test_unknown_ids_are_404_not_500():
    c = make_client()
    assert c.post("/process/nope/interview/x", data={"q": "0", "answer": "x"}).status_code == 404
    assert c.post("/process/nope/interview/x/confirm").status_code == 404
    assert c.post("/process/nope/review/x", data={"feedback": "x"}).status_code == 404
    assert c.post("/process/nope/decision/x", data={"choice": "x"}).status_code == 404
    assert c.post("/process/nope/sign", data={"name": "x"}).status_code == 404


def test_signing_records_a_real_date_and_a_fingerprint_and_freezes_the_record():
    c = make_client()
    pid = _new_process(c)
    assert c.post(f"/process/{pid}/sign", data={"name": "Pat Owner"}, follow_redirects=False).status_code == 303
    p = main.state()["processes"][pid]
    assert p["signature"]["signed_at"] == date.today().isoformat()
    assert len(p["signature"]["sha256"]) == 64 and main.signature_intact(p) is True
    assert c.post(f"/process/{pid}/sign", data={"name": "Someone else"}).status_code == 409
    assert c.post(f"/process/{pid}/decision/d-x", data={"choice": "x"}).status_code == 409
    p["artefact"]["process_json"]["steps"].append("tampered")
    assert main.signature_intact(p) is False
    assert "changed since it was signed" in c.get(f"/process/{pid}/owner").text


def test_a_decision_must_be_one_of_its_options():
    c = make_client()
    pid = _new_process(c)
    p = main.state()["processes"][pid]
    p["decisions"] = [{"id": "d1", "title": "T", "summary": "S", "status": "open",
                       "options": ["Adopt one", "Keep both"], "decision": ""}]
    assert c.post(f"/process/{pid}/decision/d1", data={"choice": "<anything>"}).status_code == 400
    assert c.post(f"/process/{pid}/decision/d1", data={"choice": "Keep both"}, follow_redirects=False).status_code == 303


@pytest.mark.skipif(os.name == "nt", reason="POSIX permission bits")
def test_state_files_are_owner_only():
    c = make_client()
    _new_process(c)
    assert stat.S_IMODE(os.stat(main.STATE_FILE).st_mode) == 0o600
    assert stat.S_IMODE(os.stat(main.STATE_DIR).st_mode) == 0o700


def test_remote_access_is_an_explicit_opt_in(monkeypatch):
    c = TestClient(app, base_url="http://127.0.0.1:8900", client=("10.0.0.5", 4000))
    assert c.get("/health").status_code == 403
    monkeypatch.setattr(main, "ALLOW_REMOTE", True)
    assert c.get("/health").status_code == 200
