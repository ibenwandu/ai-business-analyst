import json
import os
import tempfile
from pathlib import Path

os.environ.setdefault("AIBA_STATE_DIR", tempfile.mkdtemp())

from fastapi.testclient import TestClient
from helpers import make_client

from app.main import app

ROOT = Path(__file__).resolve().parent.parent


def test_two_packs_and_two_processes():
    packs = list((ROOT / "packs").glob("*.json"))
    processes = list((ROOT / "examples").glob("*.json"))
    assert len(packs) >= 2
    assert len(processes) >= 2
    industries = set()
    for path in processes:
        p = json.loads(path.read_text())
        pack = json.loads((ROOT / "packs" / (p["industry_pack"] + ".json")).read_text())
        industries.add(pack["id"])
        for claim in p["claims"]:
            assert claim["sme_id"] in {s["id"] for s in p["smes"]}
    assert len(industries) == 2


def test_home_health_and_both_processes():
    client = make_client()
    assert client.get("/health").json()["ok"] is True
    home = client.get("/")
    assert home.status_code == 200
    # Synthetic examples live on /examples, never in the workspace home.
    assert b"Service request to close-out" not in home.content
    assert b"Invoice approval and payment" not in home.content
    examples = client.get("/examples")
    assert examples.status_code == 200
    assert b"Service request to close-out" in examples.content
    assert b"Invoice approval and payment" in examples.content
    assert b"Synthetic example" in examples.content
    for pid in ("service-request", "invoice-approval"):
        page = client.get(f"/process/{pid}")
        assert page.status_code == 200
        assert b"Synthetic example" in page.content
        assert client.get(f"/process/{pid}/board").status_code == 200
        assert client.get(f"/process/{pid}/review").status_code == 200
        assert client.get(f"/process/{pid}/owner").status_code == 200
    guide = client.get("/guide")
    assert guide.status_code == 200 and b"User guide" in guide.content


def test_review_pack_has_no_sme_names():
    from app.main import load_pack, process_or_404
    p = process_or_404("service-request")
    names = [s["name"] for s in p["smes"]]
    items = [o["title"] + o["summary"] for o in p["open_points"]]
    joined = " ".join(items)
    for n in names:
        assert n not in joined


def test_owner_can_decide_and_sign():
    client = make_client()
    r = client.post("/process/service-request/decision/d1", data={"choice": "Yes — urgent jobs jump the queue with supervisor approval"}, follow_redirects=False)
    assert r.status_code == 303
    r = client.post("/process/service-request/sign", data={"name": "Test Owner"}, follow_redirects=False)
    assert r.status_code == 303
    page = client.get("/process/service-request/artefact")
    assert page.status_code == 200
    assert b"Signed baseline" in page.content
    assert b'"status": "signed"' in page.content
    assert b'"version": "1.0"' in page.content



def test_live_interview_and_exports():
    client = make_client()
    page = client.get("/process/service-request/interview/sme-intake?q=0")
    assert page.status_code == 200
    assert b"Question 1 of" in page.content
    r = client.post("/process/service-request/interview/sme-intake", data={"q": "0", "answer": "A call starts it."}, follow_redirects=False)
    assert r.status_code == 303
    assert "/interview/sme-intake?q=1" in r.headers["location"]
    sop = client.get("/process/service-request/export/sop.txt")
    assert sop.status_code == 200
    assert b"Version" in sop.content
    js = client.get("/process/service-request/export/process.json")
    assert js.status_code == 200
    assert b"service_request" in js.content



def test_new_process_goes_from_setup_to_claims():
    client = make_client()
    r = client.post("/new", data={
        "title": "Supplier onboarding",
        "industry_pack": "service-operations",
        "description": "Bring a new supplier into the approved list.",
        "owner_name": "Procurement Owner",
        "sme_names": "Supplier Coordinator",
    }, follow_redirects=False)
    assert r.status_code == 303
    location = r.headers["location"]
    assert "/interviews" in location
    page = client.get(location)
    assert b"Supplier onboarding" in page.content
    # answer all six questions for the one SME
    for q in range(6):
        rr = client.post(location.replace("/interviews", f"/interview/sme-supplier-coordinator-0"), data={"q": str(q), "answer": f"Answer {q}"}, follow_redirects=False)
        assert rr.status_code == 303
    rr = client.post(location.replace("/interviews", "/interview/sme-supplier-coordinator-0/confirm"), follow_redirects=False)
    assert rr.status_code == 303
    board = client.get(location.replace("/interviews", "/board"))
    assert b"Answer 0" in board.content



def test_extractor_splits_atomic_claims():
    from app.extract import extract_claims
    claims = extract_claims("A call starts it. A web form also starts it; the scheduler triages it.")
    assert len(claims) == 3
    assert claims[0].startswith("A call")


def test_generated_process_creates_claims_and_open_points():
    from app.main import generate_claims
    p = {
        "owner": {"name": "Owner"},
        "interviews": [
            {"sme_id": "a", "area": "Trigger", "answer": "A call starts it. A web form starts it.", "status": "answered"},
            {"sme_id": "b", "area": "Trigger", "answer": "A call starts it.", "status": "answered"},
        ],
        "artefact": {"process_json": {"status": "draft"}},
    }
    generate_claims(p)
    assert len(p["claims"]) == 3
    assert p["open_points"]
    assert any(c["status"] == "needs_input" for c in p["claims"])



def test_review_feedback_is_saved():
    client = make_client()
    r = client.post("/process/service-request/review/op1", data={"feedback": "Please confirm the urgent rule."}, follow_redirects=False)
    assert r.status_code == 303
    page = client.get("/process/service-request/review")
    assert b"Please confirm the urgent rule." in page.content



def test_new_process_artefact_contains_claims():
    client = make_client()
    r = client.post("/new", data={
        "title": "Warehouse intake",
        "industry_pack": "service-operations",
        "description": "Receive and stage incoming stock.",
        "owner_name": "Warehouse Owner",
        "sme_names": "Receiver",
    }, follow_redirects=False)
    loc = r.headers["location"]
    sid = "sme-receiver-0"
    for q in range(6):
        client.post(loc.replace("/interviews", f"/interview/{sid}"), data={"q": str(q), "answer": f"Step {q} happens."}, follow_redirects=False)
    client.post(loc.replace("/interviews", f"/interview/{sid}/confirm"), follow_redirects=False)
    client.post(loc.replace("/interviews", "/sign"), data={"name": "Warehouse Owner"}, follow_redirects=False)
    page = client.get(loc.replace("/interviews", "/artefact"))
    assert b"Step 0 happens." in page.content
    assert b'"status": "signed"' in page.content
