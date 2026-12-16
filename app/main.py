"""AI Business Analyst — local-first MVP.

A generic process-documentation workflow with two synthetic industry packs.
No client data; fixtures only.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
import uuid
from datetime import date
from collections import defaultdict
from pathlib import Path
from typing import Any

from app.extract import extract_claims
from app.fsutil import write_private
from app.module1.routes import router as module1_router

from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = ROOT / "examples"
PACKS = ROOT / "packs"
_CURRENT: dict | None = None
STATE_DIR = Path(os.environ.get("AIBA_STATE_DIR", str(Path.home() / ".aiba")))
STATE_FILE = STATE_DIR / "state.json"

app = FastAPI(title="AI Business Analyst", docs_url=None, redoc_url=None, openapi_url=None)

MAX_BODY = 262144
LOOPBACK = {"127.0.0.1", "::1"}
# Defaults suit "run it on this computer". For Docker, WSL or a home server you can opt out:
#   AIBA_ALLOW_REMOTE=1        accept clients that are not on this computer (you accept the risk: there is no login)
#   AIBA_ALLOWED_HOSTS=a,b     extra Host names the app answers to (e.g. the name you browse to)
ALLOW_REMOTE = os.environ.get("AIBA_ALLOW_REMOTE") == "1"
ALLOWED_HOSTS = ["127.0.0.1", "localhost"] + [h.strip() for h in os.environ.get("AIBA_ALLOWED_HOSTS", "").split(",") if h.strip()]
SESSION_COOKIE = "aiba_session"
# Random per run unless pinned. A browser gets it on its first page load; a POST without it is refused.
SESSION_SECRET = os.environ.get("AIBA_SESSION_SECRET") or secrets.token_urlsafe(32)
UNSAFE = ("POST", "PUT", "PATCH", "DELETE")


class BodyLimit:
    """Refuse request bodies over MAX_BODY by counting bytes as they arrive.

    A Content-Length check alone is bypassed by chunked uploads, which carry no length.
    """

    def __init__(self, inner, limit: int = MAX_BODY):
        self.inner, self.limit = inner, limit

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] in ("GET", "HEAD", "OPTIONS"):
            return await self.inner(scope, receive, send)
        declared = dict(scope["headers"]).get(b"content-length")
        try:
            if declared is not None and int(declared) > self.limit:
                return await self._refuse(send, 413, "request body too large")
        except ValueError:
            return await self._refuse(send, 400, "invalid content-length")
        seen = 0
        over = False
        started = False

        async def counted():
            nonlocal seen, over
            msg = await receive()
            if msg["type"] == "http.request":
                seen += len(msg.get("body", b""))
                if seen > self.limit:
                    over = True
                    return {"type": "http.disconnect"}
            return msg

        async def watch(msg):
            nonlocal started
            if over:
                # The app saw a dropped connection and answered with its own error. Say what happened.
                if msg["type"] == "http.response.start" and not started:
                    started = True
                    await self._refuse(send, 413, "request body too large")
                return
            if msg["type"] == "http.response.start":
                started = True
            await send(msg)

        try:
            await self.inner(scope, counted, watch)
        except Exception:
            if not over:
                raise
        if over and not started:
            await self._refuse(send, 413, "request body too large")

    @staticmethod
    async def _refuse(send, status: int, message: str):
        body = json.dumps({"error": message}).encode()
        await send({"type": "http.response.start", "status": status,
                    "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]})
        await send({"type": "http.response.body", "body": body})


@app.middleware("http")
async def security_guard(request, call_next):
    """Local-demo hardening: loopback clients only, a per-run session cookie on every write,
    an exact same-origin check, safe headers.

    This is not authentication. The trust boundary is still your own computer, but a page on
    another site, or another local web app on a different port, can no longer change your data.
    """
    client = request.client.host if request.client else ""
    if not ALLOW_REMOTE and client not in LOOPBACK:
        return JSONResponse({"error": "this app only answers requests from the same computer"}, status_code=403)
    has_session = hmac.compare_digest(request.cookies.get(SESSION_COOKIE, ""), SESSION_SECRET)
    if request.method in UNSAFE:
        origin = (request.headers.get("origin") or "").strip()
        own = "http://" + (request.headers.get("host") or "")
        if origin and origin != own and not (origin == "null" and request.headers.get("sec-fetch-site") == "same-origin"):
            return JSONResponse({"error": "cross-origin request refused"}, status_code=403)
        if not has_session:
            return JSONResponse({"error": "session missing or expired: reload the page and try again"}, status_code=403)
    response = await call_next(request)
    if not has_session and request.method == "GET":
        response.set_cookie(SESSION_COOKIE, SESSION_SECRET, httponly=True, samesite="strict", path="/")
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "same-origin")
    response.headers.setdefault("Content-Security-Policy", "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'")
    return response


app.add_middleware(TrustedHostMiddleware, allowed_hosts=ALLOWED_HOSTS)
app.add_middleware(BodyLimit)

app.include_router(module1_router)
app.mount("/static", StaticFiles(directory=ROOT / "app" / "static"), name="static")
templates = Jinja2Templates(directory=ROOT / "app" / "templates")


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def pack_ids() -> set[str]:
    return {p.stem for p in PACKS.glob("*.json")}


def load_pack(process: dict) -> dict:
    """Only an id from packs/*.json is accepted; a tampered state value falls back safely."""
    valid = pack_ids()
    pid = str(process.get("industry_pack") or "")
    if pid not in valid:
        pid = sorted(valid)[0] if valid else ""
    if not pid:
        return {"name": "Unknown pack", "id": "", "terminology": {}}
    return _read_json(PACKS / (pid + ".json"))


def _seed() -> dict:
    """Seed the two SYNTHETIC examples so they can be opened from /examples.
    They are marked example=True and are NOT shown in the workspace home."""
    processes = {}
    for path in sorted(EXAMPLES.glob("*.json")):
        p = _read_json(path)
        p["example"] = True
        processes[p["id"]] = p
    return {"processes": processes}


def load_state() -> dict:
    global _CURRENT
    if _CURRENT is not None:
        return _CURRENT
    if STATE_FILE.exists():
        try:
            _CURRENT = _read_json(STATE_FILE)
            # Old state files may have seeded examples without the marker; always mark them.
            example_ids = {p.stem for p in EXAMPLES.glob("*.json")}
            for pid, proc in (_CURRENT.get("processes") or {}).items():
                if pid in example_ids:
                    proc["example"] = True
            return _CURRENT
        except (OSError, ValueError):
            pass
    _CURRENT = _seed()
    return _CURRENT


def save_state(state: dict) -> None:
    global _CURRENT
    _CURRENT = state
    try:
        write_private(STATE_FILE, json.dumps(state, indent=2))
    except OSError:
        # The demo still works in memory when the host denies a write.
        pass


def state() -> dict:
    return load_state()


def today() -> str:
    return date.today().isoformat()


def artefact_digest(p: dict) -> str:
    """SHA-256 of the signed process record, so a later change to it can be seen."""
    canonical = json.dumps(p["artefact"]["process_json"], sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def signature_intact(p: dict) -> bool | None:
    sig = p.get("signature")
    if not sig or not sig.get("sha256"):
        return None
    return hmac.compare_digest(sig["sha256"], artefact_digest(p))


def process_or_404(pid: str) -> dict:
    p = state()["processes"].get(pid)
    if not p:
        raise HTTPException(status_code=404, detail="process not found")
    return p


@app.get("/health")
def health() -> dict:
    return {"ok": True, "processes": len(state()["processes"])}


QUESTION_BANK = [
    ("Trigger", "What starts this process, and who or what triggers it?"),
    ("Main path", "Walk me through one recent case from start to finish."),
    ("Decisions", "Where does someone have to make a choice, and what rule do they use?"),
    ("Exceptions", "What goes wrong or deviates most often, and what happens then?"),
    ("Handoffs", "Where does work pass between people, teams or systems?"),
    ("Timing", "What timing, service level or cut-off applies?"),
]


def slugify(text: str) -> str:
    value = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return value[:48] or "process"


def generate_claims(p: dict) -> None:
    """Deterministic v0.1 comparator for user-created processes.

    Each interview answer is split into atomic claims. Claims that match across
    SMEs become agreed; any difference creates needs-input claims and one open
    point per area. The LLM adapter can replace extraction without changing the
    claim/review model.
    """
    groups: dict[str, list[dict]] = defaultdict(list)
    for qa in p["interviews"]:
        if qa.get("answer", "").strip() and qa.get("status") != "skipped":
            for idx, text in enumerate(extract_claims(qa["answer"]) or [qa["answer"].strip()]):
                groups[qa["area"]].append({
                    "sme_id": qa["sme_id"], "area": qa["area"],
                    "text": text, "index": idx,
                })

    claims, open_points = [], []
    for area, entries in groups.items():
        unique = {e["text"].strip().lower() for e in entries}
        for e in entries:
            same = len(unique) == 1
            claim = {
                "id": f"c-{e['sme_id']}-{slugify(area)}-{e['index']}",
                "sme_id": e["sme_id"], "area": area, "step": slugify(area),
                "text": e["text"], "basis": "did",
                "confidence": 0.8 if same else 0.6,
                "status": "agreed" if same else "needs_input",
            }
            if not same:
                claim.update(label="variant", note="More than one account; compare before publishing.")
            claims.append(claim)
        if len(unique) > 1:
            open_points.append({
                "id": f"op-{slugify(area)}", "title": area, "label": "variant",
                "summary": f"{len(unique)} different accounts for {area.lower()}; needs review.",
                "claims": [c["id"] for c in claims if c["area"] == area],
                "owner": p["owner"]["name"], "status": "open",
            })

    p["claims"] = claims
    p["open_points"] = open_points
    p["decisions"] = [{"id": f"d-{o['id']}", "title": o["title"], "summary": o["summary"],
                       "status": "open",
                       "options": ["Adopt one account as the baseline", "Keep both as a documented variant", "Request another interview"],
                       "decision": ""} for o in open_points]
    p["artefact"]["process_json"]["status"] = "draft"


def refresh_artefact(p: dict) -> None:
    """Regenerate the artefact from claims/decisions for a user-created process."""
    if not p.get("generated"):
        return
    claims = p.get("claims", [])
    by_area: dict[str, list[str]] = defaultdict(list)
    steps: list[str] = []
    for c in claims:
        by_area[c["area"]].append(c["text"])
        step = c.get("step") or slugify(c["area"])
        if step not in steps:
            steps.append(step)
    sections = [{"heading": "Scope", "body": p.get("description", "To be documented.")}]
    for area, texts in by_area.items():
        sections.append({"heading": area, "body": " ".join(texts)})
    if len(sections) == 1:
        sections.append({"heading": "Main path", "body": "Pending reconciliation."})
    decision_table = [{"condition": d["title"], "action": d.get("decision") or "Open",
                       "status": d["status"]} for d in p.get("decisions", [])]
    p["artefact"].update({
        "sections": sections,
        "decision_table": decision_table,
        "exceptions": p["artefact"].get("exceptions", []),
        "process_json": {
            "process": slugify(p["title"]),
            "version": p["artefact"].get("version", "0.1"),
            "status": p["artefact"].get("status", "draft"),
            "steps": steps,
            "claims": [{k: c.get(k) for k in ("area", "text", "status", "label")} for c in claims],
            "decisions": [{k: d.get(k) for k in ("title", "status", "decision")} for d in p.get("decisions", [])],
        },
    })


@app.get('/new')
def new_process(request: Request):
    packs = [_read_json(p) for p in sorted(PACKS.glob('*.json'))]
    return templates.TemplateResponse(request, 'new.html', {'packs': packs})

@app.post('/new')
def create_process(title: str = Form(...), industry_pack: str = Form(...), description: str = Form(''), owner_name: str = Form(...), sme_names: str = Form('')):
    if industry_pack not in pack_ids():
        raise HTTPException(status_code=400, detail="unknown industry pack")
    title, description, owner_name, sme_names = title[:160], description[:20000], owner_name[:120], sme_names[:2000]
    s = state()
    pid = slugify(title) + '-' + uuid.uuid4().hex[:16]
    names = [n.strip() for n in sme_names.splitlines() if n.strip()] or ['SME 1', 'SME 2', 'SME 3']
    smes = [{'id': 'sme-' + slugify(n) + '-' + str(i), 'name': n, 'role': 'Subject-matter expert', 'tenure': '', 'coverage': 0, 'readback': 'Not started', 'last_seen': ''} for i, n in enumerate(names)]
    interviews = [{'sme_id': sme['id'], 'area': area, 'question': q, 'answer': '', 'basis': 'did', 'status': 'unanswered'} for sme in smes for area, q in QUESTION_BANK]
    process = {'id': pid, 'title': title.strip(), 'industry_pack': industry_pack, 'description': description.strip() or 'A process defined in the workspace.', 'owner': {'id': 'owner', 'name': owner_name.strip(), 'role': 'Process owner'}, 'generated': True, 'status': 'in_progress', 'smes': smes, 'interviews': interviews, 'claims': [], 'review_feedback': {}, 'open_points': [], 'decisions': [], 'artefact': {'title': title.strip(), 'version': '0.1', 'status': 'draft', 'sections': [{'heading': 'Scope', 'body': description.strip() or 'To be documented.'}], 'decision_table': [], 'exceptions': [], 'process_json': {'process': slugify(title), 'version': '0.1', 'status': 'draft', 'steps': []}}}
    s['processes'][pid] = process
    save_state(s)
    return RedirectResponse(f'/process/{pid}/interviews', status_code=303)

@app.get('/', response_class=HTMLResponse)
def home(request: Request):
    s = state()
    cards = []
    for p in s["processes"].values():
        if p.get("example"):
            continue
        pack = load_pack(p)
        cards.append({"p": p, "pack": pack})
    return templates.TemplateResponse(request, "index.html", {"cards": cards})


@app.get("/examples", response_class=HTMLResponse)
def examples(request: Request):
    rows = []
    for path in sorted(EXAMPLES.glob("*.json")):
        p = _read_json(path)
        rows.append({"p": p, "pack": load_pack({"industry_pack": p.get("industry_pack", "")})})
    return templates.TemplateResponse(request, "examples.html", {"rows": rows})


@app.get("/guide", response_class=HTMLResponse)
def guide(request: Request):
    return templates.TemplateResponse(request, "guide.html", {})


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
        raise HTTPException(status_code=404, detail="SME not found")
    items = [qa for qa in p["interviews"] if qa["sme_id"] == sid]
    if not items:
        raise HTTPException(status_code=404, detail="no interview items")
    q = max(0, min(q, len(items) - 1))
    item = items[q]
    return templates.TemplateResponse(request, "interview.html", {
        "p": p, "pack": pack, "sme": sme, "item": item, "q": q,
        "total": len(items), "last": q == len(items) - 1,
    })


@app.post("/process/{pid}/interview/{sid}")
def save_answer(pid: str, sid: str, q: int = Form(...), answer: str = Form(""), skip: str = Form("")):
    s = state()
    p = process_or_404(pid)
    answer = answer[:20000]
    items = [qa for qa in p["interviews"] if qa["sme_id"] == sid]
    if q < 0 or q >= len(items):
        return RedirectResponse(f"/process/{pid}/interviews", status_code=303)
    if not skip:
        items[q]["answer"] = answer.strip()
        items[q]["status"] = "answered"
    sme = next((x for x in p["smes"] if x["id"] == sid), None)
    if sme:
        sme["last_seen"] = today()
        answered = sum(1 for qa in items if qa.get("answer", "").strip() and qa.get("status") != "skipped")
        sme["coverage"] = round(100 * answered / len(items))
        if answered == len(items):
            sme["readback"] = "Ready to review"
    save_state(s)
    if q + 1 >= len(items):
        return RedirectResponse(f"/process/{pid}/interviews?completed=1", status_code=303)
    return RedirectResponse(f"/process/{pid}/interview/{sid}?q={q + 1}", status_code=303)


@app.post("/process/{pid}/interview/{sid}/confirm")
def confirm_interview(pid: str, sid: str):
    s = state()
    p = process_or_404(pid)
    sme = next((x for x in p["smes"] if x["id"] == sid), None)
    if sme:
        sme["readback"] = "Confirmed"
        sme["coverage"] = max(sme.get("coverage", 0), 90)
        sme["last_seen"] = today()
    if p.get("generated"):
        generate_claims(p)
        refresh_artefact(p)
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
    items = [{"id": o["id"], "title": o["title"], "label": o["label"], "summary": o["summary"],
              "feedback": p.get("review_feedback", {}).get(o["id"], "")}
             for o in p.get("open_points", [])]
    return templates.TemplateResponse(request, "review.html", {"p": p, "pack": pack, "items": items})


@app.post("/process/{pid}/review/{item_id}")
def save_review_feedback(pid: str, item_id: str, feedback: str = Form("")):
    s = state()
    p = process_or_404(pid)
    if not any(o["id"] == item_id for o in p.get("open_points", [])):
        raise HTTPException(status_code=404, detail="open point not found")
    feedback = feedback[:4000]
    p.setdefault("review_feedback", {})[item_id] = feedback.strip()
    save_state(s)
    return RedirectResponse(f"/process/{pid}/review", status_code=303)


@app.get("/process/{pid}/owner", response_class=HTMLResponse)
def owner(request: Request, pid: str, error: str = ""):
    p = process_or_404(pid)
    pack = load_pack(p)
    return templates.TemplateResponse(request, "owner.html", {"p": p, "pack": pack, "error": error,
                                                               "sig_intact": signature_intact(p)})


@app.post("/process/{pid}/decision/{did}")
def decide(pid: str, did: str, choice: str = Form(...)):
    s = state()
    p = process_or_404(pid)
    if p.get("status") == "signed":
        raise HTTPException(status_code=409, detail="signed records are frozen")
    for d in p["decisions"]:
        if d["id"] == did:
            if choice not in d.get("options", []):
                raise HTTPException(status_code=400, detail="choice is not one of the options")
            d["decision"] = choice
            d["status"] = "decided"
            for o in p.get("open_points", []):
                if o["title"] == d["title"]:
                    o["status"] = "decided"
            break
    refresh_artefact(p)
    save_state(s)
    return RedirectResponse(f"/process/{pid}/owner", status_code=303)


@app.post("/process/{pid}/sign")
def sign(pid: str, name: str = Form(...)):
    s = state()
    p = process_or_404(pid)
    name = name[:120]
    if p.get("status") == "signed":
        raise HTTPException(status_code=409, detail="already signed")
    if any(d["status"] == "open" for d in p["decisions"]):
        return RedirectResponse(f"/process/{pid}/owner?error=Resolve+all+owner+decisions+before+signing", status_code=303)
    p["status"] = "signed"
    p["artefact"]["status"] = "signed"
    p["artefact"]["version"] = "1.0"
    refresh_artefact(p)
    p["artefact"]["process_json"]["status"] = "signed"
    p["artefact"]["process_json"]["version"] = "1.0"
    p["signature"] = {"name": name.strip() or p["owner"]["name"], "signed_at": today(),
                      "sha256": artefact_digest(p)}
    save_state(s)
    return RedirectResponse(f"/process/{pid}/artefact", status_code=303)


@app.post("/reset")
def reset():
    save_state(_seed())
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
        if p["signature"].get("sha256"):
            lines += ["FINGERPRINT (SHA-256 of process.json): " + p["signature"]["sha256"]]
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
