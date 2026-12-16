"""FastAPI routes for Module 1."""
from __future__ import annotations

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates
from functools import wraps
from pathlib import Path
from urllib.parse import quote

from app.module1 import extractor, graph, interview, interview_store, llm, reconcile, store

ROOT = Path(__file__).resolve().parent.parent
templates = Jinja2Templates(directory=str(ROOT / "templates"))
router = APIRouter(prefix="/m1", tags=["module1"])


def serialized(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        with store.LOCK:
            return fn(*args, **kwargs)
    return wrapper


@router.get("", response_class=HTMLResponse)
@router.get("/", response_class=HTMLResponse)
def home(request: Request):
    return templates.TemplateResponse(request, "module1_home.html", {"sessions": store.all_sessions()})


@router.post("")
@serialized
def create(title: str = Form(""), description: str = Form(...), description_b: str = Form(""),
           label_a: str = Form(""), label_b: str = Form("")):
    title, description, description_b = title[:120], description[:20000], description_b[:20000]
    label_a, label_b = label_a[:40], label_b[:40]
    model = llm.extract_process_llm(description, title) if llm.status()["configured"] else extractor.extract_process(description, title)
    if description_b.strip():
        model = reconcile.compare_models(model, description_b, label_a or "Account A", label_b or "Account B", title=title)
    else:
        model = reconcile.annotate_single(model, label_a or "Your account")
    session = store.create(title or model["title"], model)
    return RedirectResponse(f"/m1/{session['id']}", status_code=303)


@router.get("/llm", response_class=HTMLResponse)
def llm_settings(request: Request):
    return templates.TemplateResponse(request, "module1_llm.html", {
        "status": llm.status(), "error": request.query_params.get("error") or "", "saved": request.query_params.get("saved") or ""})


@router.post("/llm")
def llm_save(provider: str = Form(""), model: str = Form(""), api_key: str = Form("")):
    try:
        llm.save_config(provider, model, api_key)
    except llm.LLMError as exc:
        return RedirectResponse("/m1/llm?error=" + quote(str(exc)[:120]), status_code=303)
    return RedirectResponse("/m1/llm?saved=1", status_code=303)


@router.post("/llm/clear")
def llm_clear():
    llm.clear_config()
    return RedirectResponse("/m1/llm", status_code=303)


@router.get("/guided", response_class=HTMLResponse)
def guided_form(request: Request):
    return templates.TemplateResponse(request, "module1_guided.html", {})


@router.post("/guided")
@serialized
def guided_create(
    title: str = Form(""),
    trigger: str = Form(...),
    steps: str = Form(...),
    decisions: str = Form(""),
    exceptions: str = Form(""),
    roles: str = Form(""),
    systems: str = Form(""),
):
    model = extractor.guided_model(title[:120], trigger[:2000], steps[:6000], decisions[:4000], exceptions[:4000], roles[:2000], systems[:2000])
    model = reconcile.annotate_single(model, "Your account")
    session = store.create(title or model["title"], model)
    return RedirectResponse(f"/m1/{session['id']}", status_code=303)


@router.get("/ai")
def ai_start_page():
    # A GET must not create anything: a web page could otherwise trigger it with an image tag.
    return RedirectResponse("/m1", status_code=303)


@router.post("/ai")
@serialized
def ai_start():
    s = interview_store.create()
    return RedirectResponse(f"/m1/ai/{s['id']}", status_code=303)


@router.get("/ai/{iid}", response_class=HTMLResponse)
def ai_page(request: Request, iid: str):
    s = interview_store.get(iid)
    if not s:
        return RedirectResponse("/m1/ai", status_code=303)
    return templates.TemplateResponse(request, "module1_ai.html", {"s": s})


@router.post("/ai/{iid}/answer")
@serialized
def ai_answer(iid: str, text: str = Form(...)):
    text = text[:4000]
    s = interview_store.get(iid)
    if not s:
        return RedirectResponse("/m1/ai", status_code=303)
    s = interview.respond(s, text)
    if not s.get("done") and s.get("history") and s["history"][-1].get("role") == "assistant" and llm.status()["configured"]:
        s["history"][-1]["text"] = llm.interviewer_message(s, s["history"][-1]["text"])
    if s.get("done") and s.get("model"):
        s["model"] = reconcile.annotate_single(s["model"], "Your account")
        session = store.create(s["answers"].get("title") or s["model"].get("title", "Process"), s["model"])
        interview_store.save(s)
        return RedirectResponse(f"/m1/{session['id']}", status_code=303)
    interview_store.save(s)
    return RedirectResponse(f"/m1/ai/{iid}", status_code=303)


@router.post("/ai/{iid}/restart")
@serialized
def ai_restart(iid: str):
    old = interview_store.get(iid)
    s = interview_store.create((old or {}).get("answers", {}).get("title", ""))
    return RedirectResponse(f"/m1/ai/{s['id']}", status_code=303)


@router.get("/{sid}", response_class=HTMLResponse)
def session_page(request: Request, sid: str, v: int = 0):
    session = store.get(sid)
    if not session:
        return RedirectResponse("/m1", status_code=303)
    version = int(v or session["current_version"])
    snap = next((x for x in session["versions"] if int(x["version"]) == version), session["versions"][-1])
    latest = version == int(session["current_version"])
    return templates.TemplateResponse(request, "module1_session.html", {
        "s": session,
        "snap": snap,
        "model": snap["model"],
        "svg": graph.render_svg(snap["model"]),
        "latest": latest,
        "versions": session["versions"],
    })


@router.post("/{sid}/step/{step_id}")
@serialized
def edit_step(sid: str, step_id: str, text: str = Form(...)):
    text = text[:500]
    session = store.get(sid)
    if not session:
        return RedirectResponse("/m1", status_code=303)
    current = next(x for x in session["versions"] if int(x["version"]) == int(session["current_version"]))["model"]
    import copy
    model = copy.deepcopy(current)
    step = next((s for s in model["steps"] if s["id"] == step_id), None)
    if not step:
        return RedirectResponse(f"/m1/{sid}", status_code=303)
    step["text"] = text.strip()[:140]
    step["actor"] = extractor._role(step["text"])
    step["system"] = extractor._system(step["text"])
    model["roles"] = sorted({s["actor"] for s in model["steps"] if s["actor"]})
    model["systems"] = sorted({s["system"] for s in model["steps"] if s["system"]})
    if model.get("conflicts") or model.get("gaps"):
        model["review_stale"] = True
    store.add_version(sid, model, "Edited one step individually.", text.strip(), "Updated that step.")
    return RedirectResponse(f"/m1/{sid}", status_code=303)


@router.post("/{sid}/correct")
@serialized
def correct(sid: str, text: str = Form(...)):
    text = text[:1000]
    session = store.get(sid)
    if not session:
        return RedirectResponse("/m1", status_code=303)
    current = next(x for x in session["versions"] if int(x["version"]) == int(session["current_version"]))["model"]
    model, message, ok = extractor.apply_correction(current, text)
    if ok:
        if model.get("conflicts") or model.get("gaps"):
            model["review_stale"] = True
        store.add_version(sid, model, message, text.strip(), message)
    else:
        # Keep the failed request visible without creating a version.
        state = store.load()
        state["sessions"][sid]["messages"].append({"role": "user", "text": text.strip(), "at": extractor._now(), "version": int(session["current_version"])})
        state["sessions"][sid]["messages"].append({"role": "system", "text": message, "at": extractor._now(), "version": int(session["current_version"])})
        store.save(state)
    return RedirectResponse(f"/m1/{sid}#correct", status_code=303)


@router.get("/{sid}/export.json")
def export_json(sid: str, v: int = 0):
    session = store.get(sid)
    if not session:
        return JSONResponse({"error": "not found"}, status_code=404)
    version = int(v or session["current_version"])
    snap = next((x for x in session["versions"] if int(x["version"]) == version), session["versions"][-1])
    return Response(
        __import__("json").dumps({"session": sid, "version": version, "process": snap["model"]}, indent=2),
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="{sid}-v{version}.json"'},
    )


@router.get("/{sid}/export.txt")
def export_txt(sid: str, v: int = 0):
    session = store.get(sid)
    if not session:
        return Response("Not found", status_code=404, media_type="text/plain")
    version = int(v or session["current_version"])
    snap = next((x for x in session["versions"] if int(x["version"]) == version), session["versions"][-1])
    return Response(
        graph.outline_text(snap["model"]),
        media_type="text/plain; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{sid}-v{version}.txt"'},
    )


@router.get("/{sid}/export.html")
def export_html(sid: str, v: int = 0):
    session = store.get(sid)
    if not session:
        return HTMLResponse("Not found", status_code=404)
    version = int(v or session["current_version"])
    snap = next((x for x in session["versions"] if int(x["version"]) == version), session["versions"][-1])
    return HTMLResponse(graph.standalone_html(snap["model"]))
