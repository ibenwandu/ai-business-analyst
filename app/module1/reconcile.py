"""Conflict and gap detection for Module 1.

This is deliberately a *review* layer, not an averager:
  * steps from two accounts are aligned by text similarity;
  * differences in order, actor or decision are surfaced as conflicts with both
    sources, never merged;
  * steps only one account mentions become coverage gaps;
  * a step with no exception path is flagged as a gap, and an exception path
    present in one account is flagged as missing from the other.

Deterministic and local. No LLM calls here; the LLM adapter only ever supplies
the primary extract, and the second account is extracted deterministically.
"""
from __future__ import annotations

import re
import uuid
from typing import Any

_STOP = {
    "the", "a", "an", "and", "or", "to", "for", "of", "in", "on", "at", "by", "with",
    "is", "are", "was", "were", "be", "been", "it", "its", "this", "that", "then",
    "when", "where", "who", "what", "how", "if", "as", "from", "into", "their", "they",
    "has", "have", "had", "will", "would", "should", "can", "could", "does", "do", "did",
}
_ACTOR_GENERIC = {"", "team", "owner", "analyst", "employee", "operator", "supervisor", "requestor", "requester", "customer", "agent"}


def _tokens(text: str) -> set[str]:
    out = set()
    for w in re.findall(r"[a-z0-9]+", (text or "").lower()):
        if w in _STOP or len(w) < 2:
            continue
        if len(w) > 4 and w.endswith("ies"):
            w = w[:-3] + "y"
        elif len(w) > 4 and w.endswith("s") and not w.endswith("ss"):
            w = w[:-1]
        out.add(w)
    return out


def _sim(a: str, b: str) -> tuple[float, int]:
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return 0.0, 0
    shared = len(ta & tb)
    return shared / len(ta | tb), shared


def _match(a_steps: list[dict], b_steps: list[dict]) -> dict[int, int]:
    """Greedy one-to-one alignment; only confident text matches."""
    pairs: dict[int, int] = {}
    used: set[int] = set()
    for i, sa in enumerate(a_steps):
        best, best_score = None, 0.0
        for j, sb in enumerate(b_steps):
            if j in used:
                continue
            score, shared = _sim(sa.get("text", ""), sb.get("text", ""))
            if shared >= 2 and score >= 0.45 and score > best_score:
                best, best_score = j, score
        if best is not None:
            pairs[i] = best
            used.add(best)
    return pairs


def _label(label: str, fallback: str) -> str:
    return (str(label or "").strip() or fallback)[:40]


def _source_brief(label: str, text: str, actor: str = "") -> dict[str, str]:
    return {"source": label, "text": text, "actor": actor}


def annotate_single(model: dict[str, Any], label: str = "Your account") -> dict[str, Any]:
    """Add the account label and exception-path gaps to a one-account model."""
    la = _label(label, "Your account")
    model["accounts"] = [{"label": la, "source_text": str(model.get("source_text") or "")[:4000],
                          "steps": [{"text": s.get("text", ""), "actor": s.get("actor", ""), "system": s.get("system", ""),
                                     "decision": bool(s.get("decision"))} for s in model.get("steps", [])],
                          "exceptions": [{"when": e.get("when", ""), "step_id": e.get("step_id", "")} for e in model.get("exceptions", [])]}]
    for s in model.get("steps", []):
        s["source"] = la
    model["conflicts"] = []
    model["gaps"] = _gaps_for(model.get("steps", []), model.get("exceptions", []), la, None, None, None)
    return model


def compare_models(primary: dict[str, Any], second_text: str, label_a: str = "Account A", label_b: str = "Account B",
                   title: str = "") -> dict[str, Any]:
    """Enrich the primary model with a second account, conflicts and gaps."""
    from app.module1 import extractor

    la, lb = _label(label_a, "Account A"), _label(label_b, "Account B")
    if la == lb:
        lb = lb + " (2)"
    b_model = extractor.extract_process(second_text, title or primary.get("title", ""))
    a_steps, b_steps = primary.get("steps", []), b_model.get("steps", [])
    a_ex = primary.get("exceptions", [])
    b_ex = b_model.get("exceptions", [])
    pairs = _match(a_steps, b_steps)
    b_to_a = {j: i for i, j in pairs.items()}
    matched_b = set(pairs.values())

    groups: list[dict[str, Any]] = []
    for i, sa in enumerate(a_steps):
        j = pairs.get(i)
        groups.append({"id": "g-" + uuid.uuid4().hex[:6], "a": (sa, i), "b": (b_steps[j], j) if j is not None else None,
                       "text": sa.get("text", "")})
    for j, sb in enumerate(b_steps):
        if j not in matched_b:
            groups.append({"id": "g-" + uuid.uuid4().hex[:6], "a": None, "b": (sb, j), "text": sb.get("text", "")})

    ex_a: dict[str, list[dict]] = {}
    for e in a_ex:
        ex_a.setdefault(str(e.get("step_id") or ""), []).append(e)
    ex_b: dict[str, list[dict]] = {}
    for e in b_ex:
        ex_b.setdefault(str(e.get("step_id") or ""), []).append(e)

    conflicts: list[dict[str, Any]] = []
    gaps: list[dict[str, Any]] = []

    def add_gap(kind: str, title: str, detail: str, step: str = "", missing_in: list[str] | None = None,
                evidence: list[dict] | None = None) -> None:
        gaps.append({"id": "gp-" + uuid.uuid4().hex[:6], "type": kind, "title": title, "detail": detail,
                     "step": step, "missing_in": missing_in or [], "evidence": evidence or []})

    def add_conflict(kind: str, title: str, detail: str, evidence: list[dict], step: str = "") -> None:
        conflicts.append({"id": "cf-" + uuid.uuid4().hex[:6], "type": kind, "title": title, "detail": detail,
                          "step": step, "evidence": evidence})

    matched_groups = [g for g in groups if g["a"] and g["b"]]
    # 1. Order conflicts: two shared steps appear in opposite order.
    for x in range(len(matched_groups)):
        for y in range(x + 1, len(matched_groups)):
            ga, gb = matched_groups[x], matched_groups[y]
            a_before = ga["a"][1] < gb["a"][1]
            b_before = ga["b"][1] < gb["b"][1]
            if a_before != b_before:
                first = ga["text"] if a_before else gb["text"]
                second = gb["text"] if a_before else ga["text"]
                b_first = ga["text"] if b_before else gb["text"]
                b_second = gb["text"] if b_before else ga["text"]
                add_conflict("order", "Order differs",
                             f"{la} puts “{first}” before “{second}”; {lb} puts “{b_first}” before “{b_second}”.",
                             [_source_brief(la, f"{first} → {second}"), _source_brief(lb, f"{b_first} → {b_second}")],
                             step=f"{first} / {second}")

    # 2. Actor / decision conflicts, and per-step exception coverage.
    for g in groups:
        a, b = g["a"], g["b"]
        sa, sb = (a[0] if a else None), (b[0] if b else None)
        if sa and sb:
            aa, ab = str(sa.get("actor") or "").strip(), str(sb.get("actor") or "").strip()
            if aa and ab and aa.lower() != ab.lower():
                add_conflict("actor", "Owner differs",
                             f"Same step, different owner: {la} says {aa}; {lb} says {ab}.",
                             [_source_brief(la, sa.get("text", ""), aa), _source_brief(lb, sb.get("text", ""), ab)],
                             step=sa.get("text", ""))
            if bool(sa.get("decision")) != bool(sb.get("decision")):
                da = "a decision" if sa.get("decision") else "a plain step"
                db = "a decision" if sb.get("decision") else "a plain step"
                add_conflict("decision", "Decision branch differs",
                             f"{la} treats this as {da}; {lb} treats it as {db}.",
                             [_source_brief(la, sa.get("text", ""), aa), _source_brief(lb, sb.get("text", ""), ab)],
                             step=sa.get("text", ""))
            ea = ex_a.get(str(sa.get("id") or ""), [])
            eb = ex_b.get(str(sb.get("id") or ""), [])
            if not ea and not eb:
                add_gap("no_exception", "No exception path",
                        f"No account says what happens if “{sa.get('text', '')}” is late, missing or wrong.",
                        step=sa.get("text", ""), missing_in=[la, lb])
            elif ea and not eb:
                add_gap("missing_exception_in_account", f"Exception path missing in {lb}",
                        f"{la} defines an exception path for “{sa.get('text', '')}”; {lb} does not.",
                        step=sa.get("text", ""), missing_in=[lb],
                        evidence=[_source_brief(la, str(e.get("when", "")), aa) for e in ea])
            elif eb and not ea:
                add_gap("missing_exception_in_account", f"Exception path missing in {la}",
                        f"{lb} defines an exception path for “{sa.get('text', '')}”; {la} does not.",
                        step=sa.get("text", ""), missing_in=[la],
                        evidence=[_source_brief(lb, str(e.get("when", "")), ab) for e in eb])
        elif sa and not sb:
            add_gap("missing_step", f"Step only in {la}",
                    f"{la} includes “{sa.get('text', '')}”; {lb} does not mention it.",
                    step=sa.get("text", ""), missing_in=[lb], evidence=[_source_brief(la, sa.get("text", ""), str(sa.get("actor") or ""))])
        elif sb and not sa:
            add_gap("missing_step", f"Step only in {lb}",
                    f"{lb} includes “{sb.get('text', '')}”; {la} does not mention it.",
                    step=sb.get("text", ""), missing_in=[la], evidence=[_source_brief(lb, sb.get("text", ""), str(sb.get("actor") or ""))])

    model = dict(primary)
    model["accounts"] = [
        {"label": la, "source_text": str(primary.get("source_text") or "")[:4000],
         "steps": [{"text": s.get("text", ""), "actor": s.get("actor", ""), "system": s.get("system", ""), "decision": bool(s.get("decision"))} for s in a_steps],
         "exceptions": [{"when": e.get("when", ""), "step_id": e.get("step_id", "")} for e in a_ex]},
        {"label": lb, "source_text": str(b_model.get("source_text") or "")[:4000],
         "steps": [{"text": s.get("text", ""), "actor": s.get("actor", ""), "system": s.get("system", ""), "decision": bool(s.get("decision"))} for s in b_steps],
         "exceptions": [{"when": e.get("when", ""), "step_id": e.get("step_id", "")} for e in b_ex]},
    ]
    for s in model.get("steps", []):
        s["source"] = la
    model["conflicts"] = conflicts
    model["gaps"] = gaps
    return model


def _gaps_for(steps: list[dict], exceptions: list[dict], label: str, _b: Any, _c: Any, _d: Any) -> list[dict[str, Any]]:
    ex: dict[str, list[dict]] = {}
    for e in exceptions:
        ex.setdefault(str(e.get("step_id") or ""), []).append(e)
    out: list[dict[str, Any]] = []
    for s in steps:
        if not ex.get(str(s.get("id") or "")):
            out.append({"id": "gp-" + uuid.uuid4().hex[:6], "type": "no_exception", "title": "No exception path",
                        "detail": f"{label} does not say what happens if “{s.get('text', '')}” is late, missing or wrong.",
                        "step": s.get("text", ""), "missing_in": [label], "evidence": []})
    return out
