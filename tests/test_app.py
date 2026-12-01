import json
from pathlib import Path

from fastapi.testclient import TestClient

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
    client = TestClient(app)
    assert client.get("/health").json()["ok"] is True
    home = client.get("/")
    assert home.status_code == 200
    assert b"Service request to close-out" in home.content
    assert b"Invoice approval and payment" in home.content
    for pid in ("service-request", "invoice-approval"):
        assert client.get(f"/process/{pid}").status_code == 200
        assert client.get(f"/process/{pid}/board").status_code == 200
        assert client.get(f"/process/{pid}/review").status_code == 200
        assert client.get(f"/process/{pid}/owner").status_code == 200


def test_review_pack_has_no_sme_names():
    from app.main import load_pack, process_or_404
    p = process_or_404("service-request")
    names = [s["name"] for s in p["smes"]]
    items = [o["title"] + o["summary"] for o in p["open_points"]]
    joined = " ".join(items)
    for n in names:
        assert n not in joined


def test_owner_can_decide_and_sign():
    client = TestClient(app)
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
    client = TestClient(app)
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
