"""AI Business Analyst — local-first MVP.

A generic process-documentation workflow with two synthetic industry packs.
No client data; fixtures only.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = ROOT / "examples"
PACKS = ROOT / "packs"
_CURRENT: dict | None = None

app = FastAPI(title="AI Business Analyst")
app.mount("/static", StaticFiles(directory=ROOT / "app" / "static"), name="static")
templates = Jinja2Templates(directory=ROOT / "app" / "templates")


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def load_pack(process: dict) -> dict:
    return _read_json(PACKS / (process["industry_pack"] + ".json"))


def load_state() -> dict:
    global _CURRENT
    if _CURRENT is not None:
        return _CURRENT
    processes = {}
    for path in sorted(EXAMPLES.glob("*.json")):
        p = _read_json(path)
        processes[p["id"]] = p
    _CURRENT = {"processes": processes}
    return _CURRENT


def save_state(state: dict) -> None:
    global _CURRENT
    _CURRENT = state


def state() -> dict:
    return load_state()


def process_or_404(pid: str) -> dict:
    p = state()["processes"].get(pid)
    if not p:
        raise KeyError(pid)
    return p


@app.get("/health")
def health() -> dict:
    return {"ok": True, "processes": len(state()["processes"])}


@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    s = state()
    cards = []
    for p in s["processes"].values():
        pack = load_pack(p)
        cards.append({"p": p, "pack": pack})
    return templates.TemplateResponse(request, "index.html", {"cards": cards})


@app.get("/process/{pid}", response_class=HTMLResponse)
def process_home(request: Request, pid: str):
    p = process_or_404(pid)
    pack = load_pack(p)
    return templates.TemplateResponse(request, "process.html", {"p": p, "pack": pack})


@app.get("/process/{pid}/interviews", response_class=HTMLResponse)
def interviews(request: Request, pid: str, completed: int = 0, confirmed: int = 0):
    p = process_or_404(pid)
    pack = load_pack(p)
    return templates.TemplateResponse(request, "interviews.html", {"p": p, "pack": pack, "completed": completed, "confirmed": confirmed})


@app.get("/process/{pid}/interview/{sid}", response_class=HTMLResponse)
def interview(request: Request, pid: str, sid: str, q: int = 0):
    p = process_or_404(pid)
    pack = load_pack(p)
    sme = next((s for s in p["smes"] if s["id"] == sid), None)
    if sme is None:
        raise KeyError(sid)
    items = [qa for qa in p["interviews"] if qa["sme_id"] == sid]
    if not items:
        raise KeyError(sid)
    q = max(0, min(q, len(items) - 1))
    item = items[q]
    return templates.TemplateResponse(request, "interview.html", {
        "p": p, "pack": pack, "sme": sme, "item": item, "q": q,
        "total": len(items), "last": q == len(items) - 1,
    })


@app.post("/process/{pid}/interview/{sid}")
def save_answer(pid: str, sid: str, q: int = Form(...), answer: str = Form(""), skip: str = Form("")):
    s = state()
    p = s["processes"][pid]
    items = [qa for qa in p["interviews"] if qa["sme_id"] == sid]
    if q < 0 or q >= len(items):
        return RedirectResponse(f"/process/{pid}/interviews", status_code=303)
    if not skip:
        items[q]["answer"] = answer.strip()
        items[q]["status"] = "answered"
    sme = next((x for x in p["smes"] if x["id"] == sid), None)
    if sme:
        sme["last_seen"] = "2026-12-01"
    save_state(s)
    if q + 1 >= len(items):
        return RedirectResponse(f"/process/{pid}/interviews?completed=1", status_code=303)
    return RedirectResponse(f"/process/{pid}/interview/{sid}?q={q + 1}", status_code=303)


@app.post("/process/{pid}/interview/{sid}/confirm")
def confirm_interview(pid: str, sid: str):
    s = state()
    p = s["processes"][pid]
    sme = next((x for x in p["smes"] if x["id"] == sid), None)
    if sme:
        sme["readback"] = "Confirmed"
        sme["coverage"] = max(sme.get("coverage", 0), 90)
        sme["last_seen"] = "2026-12-01"
    save_state(s)
    return RedirectResponse(f"/process/{pid}/interviews?confirmed=1", status_code=303)


@app.get("/process/{pid}/board", response_class=HTMLResponse)
def board(request: Request, pid: str):
    p = process_or_404(pid)
    pack = load_pack(p)
    groups = {"agreed": [], "needs_input": [], "owner_decision": []}
    for c in p["claims"]:
        groups.get(c["status"], groups["needs_input"]).append(c)
    return templates.TemplateResponse(request, "board.html", {"p": p, "pack": pack, "groups": groups})


@app.get("/process/{pid}/review", response_class=HTMLResponse)
def review(request: Request, pid: str):
    p = process_or_404(pid)
    pack = load_pack(p)
    # An anonymous projection: claim ids and text only, no SME names.
    items = [{"id": o["id"], "title": o["title"], "label": o["label"], "summary": o["summary"]}
             for o in p.get("open_points", [])]
    return templates.TemplateResponse(request, "review.html", {"p": p, "pack": pack, "items": items})


@app.get("/process/{pid}/owner", response_class=HTMLResponse)
def owner(request: Request, pid: str, error: str = ""):
    p = process_or_404(pid)
    pack = load_pack(p)
    return templates.TemplateResponse(request, "owner.html", {"p": p, "pack": pack, "error": error})


@app.post("/process/{pid}/decision/{did}")
def decide(pid: str, did: str, choice: str = Form(...)):
    s = state()
    p = s["processes"][pid]
    for d in p["decisions"]:
        if d["id"] == did:
            d["decision"] = choice
            d["status"] = "decided"
            for o in p.get("open_points", []):
                if o["title"] == d["title"]:
                    o["status"] = "decided"
            break
    save_state(s)
    return RedirectResponse(f"/process/{pid}/owner", status_code=303)


@app.post("/process/{pid}/sign")
def sign(pid: str, name: str = Form(...)):
    s = state()
    p = s["processes"][pid]
    if any(d["status"] == "open" for d in p["decisions"]):
        return RedirectResponse(f"/process/{pid}/owner?error=Resolve+all+owner+decisions+before+signing", status_code=303)
    p["status"] = "signed"
    p["artefact"]["status"] = "signed"
    p["artefact"]["version"] = "1.0"
    p["artefact"]["process_json"]["status"] = "signed"
    p["artefact"]["process_json"]["version"] = "1.0"
    p["signature"] = {"name": name.strip() or p["owner"]["name"], "signed_at": "2026-12-01"}
    save_state(s)
    return RedirectResponse(f"/process/{pid}/artefact", status_code=303)


@app.post("/reset")
def reset():
    processes = {}
    for path in sorted(EXAMPLES.glob("*.json")):
        p = _read_json(path)
        processes[p["id"]] = p
    save_state({"processes": processes})
    return RedirectResponse("/", status_code=303)


@app.get("/process/{pid}/export/sop.txt")
def export_sop(pid: str):
    p = process_or_404(pid)
    a = p["artefact"]
    lines = [a["title"], "Version " + a["version"] + " - " + a["status"], ""]
    for sec in a["sections"]:
        lines += [sec["heading"].upper(), sec["body"], ""]
    lines += ["DECISION TABLE", ""]
    for d in a["decision_table"]:
        lines.append("- " + d["condition"] + " -> " + d["action"] + " (" + d["status"] + ")")
    lines += ["", "EXCEPTIONS", ""]
    for e in a["exceptions"]:
        lines.append("- " + e["name"] + ": " + e["handling"])
    if p.get("signature"):
        lines += ["", "SIGNED: " + p["signature"]["name"] + " on " + p["signature"]["signed_at"]]
    return Response("\n".join(lines), media_type="text/plain", headers={"Content-Disposition": f'attachment; filename="{pid}-sop-v{a["version"]}.txt"'})


@app.get("/process/{pid}/export/process.json")
def export_json(pid: str):
    p = process_or_404(pid)
    return Response(json.dumps(p["artefact"]["process_json"], indent=2), media_type="application/json", headers={"Content-Disposition": f'attachment; filename="{pid}-process-v{p["artefact"]["version"]}.json"'})


@app.get("/process/{pid}/artefact", response_class=HTMLResponse)
def artefact(request: Request, pid: str):
    p = process_or_404(pid)
    pack = load_pack(p)
    return templates.TemplateResponse(request, "artefact.html", {"p": p, "pack": pack})
