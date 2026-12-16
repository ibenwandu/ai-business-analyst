from app.module1 import extractor, graph, reconcile
from tests.helpers import make_client

A = ("The clerk checks the invoice. The manager approves the invoice. "
     "Finance schedules payment. If the PO is missing, it goes back to the vendor.")
B = "Finance schedules payment. The manager approves the invoice. The clerk checks the invoice."


def test_compare_surfaces_order_conflicts_and_exception_gaps():
    primary = extractor.extract_process(A, "Invoice approval")
    model = reconcile.compare_models(primary, B, "Ops", "Finance", "Invoice approval")
    assert [a["label"] for a in model["accounts"]] == ["Ops", "Finance"]
    order = [c for c in model["conflicts"] if c["type"] == "order"]
    assert len(order) == 3
    assert all(len(c["evidence"]) == 2 for c in order)
    # Finance has no exception path for the step where Ops has one; other steps have none at all.
    missing = [g for g in model["gaps"] if g["type"] == "missing_exception_in_account"]
    assert len(missing) == 1 and missing[0]["missing_in"] == ["Finance"]
    assert len([g for g in model["gaps"] if g["type"] == "no_exception"]) == 2


def test_actor_conflict_on_matching_step():
    primary = extractor.extract_process("The manager approves the invoice. Finance schedules payment.", "Invoice approval")
    model = reconcile.compare_models(primary, "The director approves the invoice. Finance schedules payment.", "Ops", "Finance")
    actor = [c for c in model["conflicts"] if c["type"] == "actor"]
    assert len(actor) == 1
    assert actor[0]["evidence"][0]["actor"] == "Manager"
    assert actor[0]["evidence"][1]["actor"] == "Director"


def test_single_account_gets_gaps_but_no_conflicts():
    model = reconcile.annotate_single(extractor.extract_process("The clerk checks the invoice. Finance schedules payment.", "Invoice approval"), "Ops")
    assert model["conflicts"] == []
    assert model["gaps"] and all(g["type"] == "no_exception" for g in model["gaps"])
    assert model["steps"][0]["source"] == "Ops"


def test_two_account_route_and_exports():
    c = make_client()
    r = c.post("/m1", data={"title": "Invoice approval comparison", "description": A, "description_b": B,
                            "label_a": "Ops", "label_b": "Finance"}, follow_redirects=False)
    assert r.status_code == 303
    sid = r.headers["location"].rsplit("/", 1)[1]
    page = c.get(f"/m1/{sid}")
    assert page.status_code == 200
    assert b"Review signals" in page.content and b"Conflicts" in page.content
    assert b"Order differs" in page.content and b"Exception path missing in Finance" in page.content
    txt = c.get(f"/m1/{sid}/export.txt").text
    assert "Conflicts (shown, not auto-resolved):" in txt and "Gaps (missing coverage / exception paths):" in txt
    assert "Accounts compared: Ops, Finance" in txt
    data = c.get(f"/m1/{sid}/export.json").json()["process"]
    assert data["accounts"] and data["conflicts"] and data["gaps"]
    html = c.get(f"/m1/{sid}/export.html").text
    assert "Conflicts &amp; gaps" in html and "Order differs" in html


def test_review_signals_escape_html():
    model = {"title": "X", "trigger": "T", "steps": [{"id": "s1", "text": "Step", "actor": "", "system": "", "decision": False}],
             "exceptions": [], "roles": [], "systems": [], "open_questions": [], "accounts": [{"label": "<script>alert(1)</script>"}],
             "conflicts": [{"id": "c1", "type": "order", "title": "<img src=x onerror=alert(2)>", "detail": "<script>alert(3)</script>",
                            "step": "", "evidence": [{"source": "<b>x</b>", "text": "<script>alert(4)</script>", "actor": ""}]}],
             "gaps": [{"id": "g1", "type": "no_exception", "title": "Gap", "detail": "<svg onload=alert(5)>", "step": "", "missing_in": [], "evidence": []}]}
    html = graph.standalone_html(model)
    assert "<script>alert" not in html and "<img src=x" not in html and "<svg onload" not in html
    assert "&lt;script&gt;" in html
