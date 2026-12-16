"""Small dependency-free SVG renderer for a Module 1 process model."""
from __future__ import annotations

import html
import textwrap
from typing import Any


def _esc(value: str) -> str:
    return html.escape(value or "", quote=True)


def _lines(text: str, width: int = 54) -> list[str]:
    return textwrap.wrap(text, width=width) or [""]


def _node_height(label: str) -> int:
    return 58 + 18 * (min(len(_lines(label, 58)), 3) - 1)


def _node_svg(x: int, y: int, w: int, h: int, label: str, sub: str, kind: str = "step") -> str:
    fill = "#ffffff"
    stroke = "#d3d8e3"
    if kind == "trigger":
        fill, stroke = "#e6f6ef", "#7fcdae"
    elif kind == "decision":
        fill, stroke = "#fff7e6", "#f0b44c"
    elif kind == "end":
        fill, stroke = "#f1f3f8", "#b8c0d4"
    lines = _lines(label, 58)
    body = ""
    start_y = y + 25
    for i, line in enumerate(lines[:3]):
        body += f'<text x="{x + 18}" y="{start_y + i * 18}" font-family="ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, sans-serif" font-size="14" font-weight="600" fill="#0f1729">{_esc(line)}</text>'
    if sub:
        body += f'<text x="{x + 18}" y="{y + h - 11}" font-family="ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, sans-serif" font-size="11.5" fill="#5f6b85">{_esc(sub[:80])}</text>'
    badge = ""
    if kind == "decision":
        badge = f'<rect x="{x + w - 84}" y="{y + 8}" width="70" height="18" rx="9" fill="#fde8b8" stroke="#f0b44c"/><text x="{x + w - 49}" y="{y + 20.5}" text-anchor="middle" font-family="ui-sans-serif, system-ui, sans-serif" font-size="10" font-weight="700" fill="#8a4508">DECISION</text>'
    accent = {"trigger": "#12a06f", "decision": "#e89b1c", "end": "#8a94ab"}.get(kind, "#475569")
    return (f'<g><rect x="{x}" y="{y + 2}" width="{w}" height="{h}" rx="12" fill="#0f1729" opacity=".05"/>'
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{fill}" stroke="{stroke}" stroke-width="1.2"/>'
            f'<rect x="{x}" y="{y + 10}" width="4" height="{h - 20}" rx="2" fill="{accent}"/>{body}{badge}</g>')


def render_svg(model: dict[str, Any]) -> str:
    steps = model.get("steps", [])
    w = 580
    x = 44
    top = 26
    gap = 44
    exceptions = model.get("exceptions", [])
    ex_by_step: dict[str, list[dict[str, Any]]] = {}
    for ex in exceptions:
        ex_by_step.setdefault(ex.get("step_id") or "", []).append(ex)

    rows = []
    y = top
    # Trigger
    trig = model.get("trigger", "Process starts")
    rows.append((y, "trigger", trig, "Trigger", "", _node_height(trig)))
    y += _node_height(trig) + gap
    for i, step in enumerate(steps):
        kind = "decision" if step.get("decision") else "step"
        sub = " · ".join(v for v in [step.get("actor", ""), step.get("system", "")] if v) or "Step " + str(i + 1)
        hh = _node_height(step.get("text", ""))
        rows.append((y, kind, step.get("text", ""), sub, step.get("id", ""), hh))
        y += hh + gap
    rows.append((y, "end", "End", "Process complete", "", 58))
    total_h = y + 58 + 40

    vb_w = 900 if exceptions else 690
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {vb_w} {total_h}" width="100%" role="img" aria-label="Process workflow">',
             '<defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M 0 0 L 10 5 L 0 10 z" fill="#8a94ab"/></marker>',
             '<marker id="arrow-dash" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M 0 0 L 10 5 L 0 10 z" fill="#8b5fd6"/></marker></defs>',
             '<rect width="%d" height="%d" fill="#fafbfc"/>' % (vb_w, total_h)]
    for idx, (yy, kind, label, sub, step_id, h) in enumerate(rows):
        parts.append(_node_svg(x, yy, w, h, label, sub, kind))
        if idx < len(rows) - 1:
            next_y = rows[idx + 1][0]
            parts.append(f'<line x1="{x + w / 2}" y1="{yy + h}" x2="{x + w / 2}" y2="{next_y}" stroke="#8a94ab" stroke-width="1.5" marker-end="url(#arrow)"/>')
        exs = ex_by_step.get(step_id, []) if step_id else ex_by_step.get("", [])
        if exs:
            off = 0
            for ex in exs[:2]:
                ex_y = yy + off
                parts.append(f'<line x1="{x + w}" y1="{yy + h / 2}" x2="660" y2="{ex_y + 28}" stroke="#8b5fd6" stroke-width="1.3" stroke-dasharray="4 3" marker-end="url(#arrow-dash)"/>')
                parts.append(f'<rect x="660" y="{ex_y}" width="220" height="56" rx="8" fill="#f2ecfd" stroke="#c4a8ef" stroke-width="1.2"/>')
                for j, line in enumerate(_lines(ex.get("when", "Exception"), 30)[:2]):
                    parts.append(f'<text x="672" y="{ex_y + 23 + j * 16}" font-family="ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, sans-serif" font-size="11.5" fill="#4b2a8f">{_esc(line)}</text>')
                off += 64
    parts.append('</svg>')
    return "\n".join(parts)


def _signals_html(model: dict[str, Any]) -> str:
    """Escaped conflict/gap summary for the standalone HTML export (same content as the app's first screen)."""
    accounts = model.get("accounts") or []
    conflicts = model.get("conflicts") or []
    gaps = model.get("gaps") or []
    if not accounts:
        return ""
    out = ['<section class="signals"><span class="tag">Review signals</span>',
           '<h2>Conflicts &amp; gaps</h2>',
           '<p class="meta">Accounts: ' + " · ".join(_esc(str(a.get("label", ""))) for a in accounts) + '</p>',
           '<p><strong>' + str(len(conflicts)) + '</strong> conflict' + ('' if len(conflicts) == 1 else 's') +
           ' · <strong>' + str(len(gaps)) + '</strong> gap' + ('' if len(gaps) == 1 else 's') + '</p>']
    if conflicts:
        out.append('<h3>Conflicts — shown, not averaged</h3>')
        for c in conflicts:
            out.append('<div class="item conflict"><strong>' + _esc(str(c.get("title", "Conflict"))) + '</strong><p>' + _esc(str(c.get("detail", ""))) + '</p>')
            for e in c.get("evidence") or []:
                out.append('<p class="src"><span>' + _esc(str(e.get("source", ""))) + '</span> ' + _esc(str(e.get("text", ""))) + (' · ' + _esc(str(e.get("actor"))) if e.get("actor") else '') + '</p>')
            out.append('</div>')
    if gaps:
        out.append('<h3>Gaps — missing coverage</h3>')
        for gg in gaps:
            out.append('<div class="item gap"><strong>' + _esc(str(gg.get("title", "Gap"))) + '</strong><p>' + _esc(str(gg.get("detail", ""))) + '</p>')
            for e in gg.get("evidence") or []:
                out.append('<p class="src"><span>' + _esc(str(e.get("source", ""))) + '</span> ' + _esc(str(e.get("text", ""))) + '</p>')
            out.append('</div>')
    out.append('</section>')
    return "\n".join(out)


def standalone_html(model: dict[str, Any]) -> str:
    svg = render_svg(model)
    title = _esc(model.get("title", "Process"))
    signals = _signals_html(model)
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title} — workflow</title>
<style>*{{box-sizing:border-box}}body{{margin:0;background:#f4f5f8;color:#0f1729;font:15px/1.55 ui-sans-serif,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}}main{{max-width:980px;margin:0 auto;padding:40px 24px}}.tag{{display:inline-block;font-size:12px;font-weight:650;letter-spacing:.08em;text-transform:uppercase;color:#b45309;margin-bottom:8px}}h1{{font-size:28px;letter-spacing:-.02em;margin:0 0 4px}}p{{color:#5f6b85;margin:0 0 24px}}.card{{background:#fff;border:1px solid #e3e6ee;border-radius:16px;padding:20px;box-shadow:0 1px 2px rgba(15,23,41,.05)}}footer{{margin-top:18px;font-size:12.5px;color:#8a94ab}}.signals{{background:#fffdf8;border:1px solid #f1d9ae;border-radius:16px;padding:20px;margin-top:18px}}h2{{font-size:20px;margin:4px 0 6px}}h3{{font-size:14px;margin:14px 0 6px}}p.meta{{margin:0 0 4px;font-size:13px;color:#5f6b85}}.item{{border:1px solid #e3e6ee;border-left:4px solid #d97706;border-radius:10px;padding:10px 12px;margin:8px 0;background:#fff}}.item.gap{{border-left-color:#8b5fd6}}.item p{{margin:4px 0}}.src{{font-size:13px}}.src span{{display:inline-block;background:#eef2f8;border-radius:999px;padding:1px 8px;font-weight:650;font-size:11.5px;margin-right:4px}}</style></head>
<body><main><span class="tag">Process workflow</span><h1>{title}</h1><p>Generated by AI Business Analyst — Module 1</p><div class="card">{svg}</div>{signals}<footer>AI Business Analyst · Module 1 export</footer></main></body></html>"""


def outline_text(model: dict) -> str:
    """Standalone step-wise text outline (tab-free, copy/paste friendly)."""
    steps = model.get("steps", [])
    lines = [str(model.get("title") or "Untitled process"), "=" * 48, ""]
    accounts = model.get("accounts") or []
    if accounts:
        lines += ["Accounts compared: " + ", ".join(str(a.get("label", "")) for a in accounts)]
        if len(accounts) == 1:
            lines[-1] = "Account: " + str(accounts[0].get("label", ""))
        lines.append("")
    lines += ["Trigger: " + str(model.get("trigger") or "Not stated"), ""]
    conflicts = model.get("conflicts") or []
    gaps = model.get("gaps") or []
    if conflicts:
        lines += ["Conflicts (shown, not auto-resolved):"] + ["  - " + str(c.get("detail", "")) + " [" + " | ".join(str(e.get("source", "")) + ": " + str(e.get("text", "")) for e in (c.get("evidence") or [])) + "]" for c in conflicts] + [""]
    if gaps:
        lines += ["Gaps (missing coverage / exception paths):"] + ["  - " + str(g.get("detail", "")) for g in gaps] + [""]
    lines += ["Steps:"]
    n = 0
    for s in steps:
        n += 1
        tag = " [decision]" if s.get("decision") else ""
        src = s.get("source") if len(accounts) > 1 else ""
        lines.append(f"  {n}. {s.get('text', '')}{tag}" + (f"  [{src}]" if src else ""))
    if not steps:
        lines.append("  (no steps captured)")
    decisions = [s.get("text", "") for s in steps if s.get("decision")]
    if decisions:
        lines += ["", "Decisions:"] + ["  - " + d for d in decisions]
    exc = model.get("exceptions", [])
    if exc:
        lines += ["", "Exceptions:"] + ["  - " + str(e.get("when", "")) for e in exc]
    if model.get("roles"):
        lines += ["", "Roles: " + ", ".join(str(x) for x in model["roles"])]
    if model.get("systems"):
        lines += ["", "Systems: " + ", ".join(str(x) for x in model["systems"])]
    if model.get("open_questions"):
        lines += ["", "Open questions:"] + ["  - " + str(q) for q in model["open_questions"]]
    lines += ["", "Source: " + str(model.get("source_text") or "Module 1"), "Generated by AI Business Analyst - Module 1."]
    return "\n".join(lines) + "\n"
