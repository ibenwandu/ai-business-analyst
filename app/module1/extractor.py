"""Deterministic first-slice extraction for Module 1.

The extractor turns a free-text description (typed or browser-transcribed) into
a small process model. It is intentionally conservative: it never invents an
actor, system or decision that the description does not support.
"""
from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone
from typing import Any


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def clean_input(text: str) -> str:
    """Remove common spoken-language filler and repair obvious typos."""
    value = re.sub(r"\s+", " ", (text or "")).strip()
    value = re.sub(r"^(?:and\s+)?where the process works is that\s*", "", value, flags=re.I)
    value = re.sub(r"\b(?:um+|uh+|you know|basically|sort of|kind of)\b[,\s]*", "", value, flags=re.I)
    value = re.sub(r"\bpatients has\b", "patient has", value, flags=re.I)
    value = re.sub(r"\bthe patients\b", "the patient", value, flags=re.I)
    value = re.sub(r"\bdefination\b", "definition", value, flags=re.I)
    value = re.sub(r"\s+([,.;:!?])", r"\1", value)
    value = re.sub(r"\s+", " ", value).strip()
    if value:
        value = value[0].upper() + value[1:]
    return value


def _sentences(text: str) -> list[str]:
    text = clean_input(text)
    text = re.sub(r"\r\n?", "\n", text).strip()
    # Spoken descriptions often have no punctuation. Treat discourse markers as
    # sentence boundaries so a transcript does not become one giant step.
    text = re.sub(r"\s+(so|then|next|after that|finally|following that)\s+", r". \1 ", text, flags=re.I)
    chunks: list[str] = []
    for block in re.split(r"\n\s*\n|\n", text):
        block = block.strip(" \t-*•")
        if not block:
            continue
        block = re.sub(r"^\d+[.)]\s*", "", block)
        for sentence in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9“\"'])", block):
            sentence = sentence.strip()
            if sentence:
                chunks.append(sentence)
    return chunks


def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip(" \t-*•;:,")


def _wrap_label(s: str, limit: int = 72) -> str:
    s = _clean(s)
    return s if len(s) <= limit else s[: limit - 1].rstrip() + "…"


ROLE_WORDS = [
    "manager", "finance", "hr", "legal", "team", "analyst", "owner",
    "director", "clerk", "agent", "customer", "approver", "coordinator",
    "operator", "supervisor", "employee", "requestor", "requester",
]
SYSTEM_WORDS = [
    "email", "erp", "crm", "ticket", "portal", "spreadsheet", "database",
    "form", "dashboard", "slack", "teams", "sharepoint", "phone",
]


def _role(text: str) -> str:
    lowered = text.lower()
    for role in ROLE_WORDS:
        if re.search(r"\b" + re.escape(role) + r"\b", lowered):
            return role.capitalize()
    return ""


ACRONYMS = {"erp": "ERP", "crm": "CRM", "hr": "HR", "it": "IT", "api": "API", "sap": "SAP", "kpi": "KPI"}


def _system(text: str) -> str:
    lowered = text.lower()
    for system in SYSTEM_WORDS:
        if re.search(r"\b" + re.escape(system) + r"\b", lowered):
            return ACRONYMS.get(system, system.capitalize())
    return ""


def _is_exception(text: str) -> bool:
    lowered = text.lower()
    return bool(re.search(
        r"\b(exception|except|if .{0,40}(missing|late|not|fails?|wrong|urgent|error|reject|declin|cancel)|escalat|fallback|rework|reopen)\b",
        lowered,
    ))


def _is_decision(text: str) -> bool:
    lowered = text.lower()
    return bool(re.search(
        r"\b(if|whether|approve|approval|decide|decision|check|verify|review|choice|sign off|sign-off)\b",
        lowered,
    ))


def _is_question(text: str) -> bool:
    return text.rstrip().endswith("?") or bool(re.match(r"^(who|what|when|where|why|how|which|does|do|is|are|can)\b", text.lower()))


def _first_sentence_trigger(text: str) -> bool:
    lowered = text.lower()
    return bool(re.search(r"\b(when|after|before|once|upon|request|ticket|order|application|trigger|starts?|signs?|submits?|arrives?|receives?|requests?|calls?|emails?|contacts?|files?|books?|places?|sends?)\b", lowered))


def extract_process(description: str, title: str = "") -> dict[str, Any]:
    """Extract a conservative process model from a description."""
    raw = clean_input(description or "")
    if not raw:
        raise ValueError("Describe the process first.")

    sentences = _sentences(raw)
    if not sentences:
        raise ValueError("Describe the process first.")

    trigger = ""
    body = list(sentences)
    if _first_sentence_trigger(sentences[0]):
        first = sentences[0]
        split = re.split(r",\s*", first, maxsplit=1)
        if len(split) == 2 and 4 <= len(split[0]) <= 90:
            trigger = _clean(split[0])
            body = [_clean(split[1])] + sentences[1:]
        else:
            trigger = _clean(first)
            body = sentences[1:]
    if not trigger:
        trigger = "Process starts when a request or need arises"
        # Keep the first sentence as a step when it is not clearly a trigger.
        body = list(sentences)

    steps: list[dict[str, Any]] = []
    exceptions: list[dict[str, Any]] = []
    open_questions: list[str] = []

    for sentence in body:
        text = _clean(sentence)
        if not text:
            continue
        if _is_question(text):
            open_questions.append(text)
            continue
        if _is_exception(text):
            exceptions.append({
                "id": "ex-" + uuid.uuid4().hex[:6],
                "when": _wrap_label(text, 90).rstrip("."),
                "handling": "Handle as described; confirm the owner and outcome.",
                "step_id": steps[-1]["id"] if steps else "",
            })
            continue
        step = {
            "id": "st-" + uuid.uuid4().hex[:6],
            "text": _wrap_label(text, 140),
            "actor": _role(text),
            "system": _system(text),
            "decision": _is_decision(text),
        }
        steps.append(step)

    if not steps:
        # A single long sentence: split on clear sequencing words as a fallback.
        clauses = [c.strip() for c in re.split(r";|\bthen\b|,\s*(?=(?:the|a|an|finance|manager|team|it)\b)", raw) if c.strip()]
        for clause in clauses:
            steps.append({
                "id": "st-" + uuid.uuid4().hex[:6],
                "text": _wrap_label(clause, 140),
                "actor": _role(clause),
                "system": _system(clause),
                "decision": _is_decision(clause),
            })
    if not steps:
        steps.append({
            "id": "st-" + uuid.uuid4().hex[:6],
            "text": "Describe the first step",
            "actor": "",
            "system": "",
            "decision": False,
        })

    if not any(s["decision"] for s in steps):
        open_questions.append("Where does someone make a decision or choose a branch?")
    if not exceptions:
        open_questions.append("What happens when the normal path fails or something is missing?")
    if not any(s["actor"] for s in steps):
        open_questions.append("Who performs each step?")

    return {
        "title": (title or "Untitled process").strip()[:120],
        "trigger": _wrap_label(trigger, 140),
        "steps": steps,
        "exceptions": exceptions,
        "roles": sorted({s["actor"] for s in steps if s["actor"]}),
        "systems": sorted({s["system"] for s in steps if s["system"]}),
        "open_questions": list(dict.fromkeys(open_questions)),
        "source_text": raw,
    }


def apply_correction(model: dict[str, Any], text: str) -> tuple[dict[str, Any], str, bool]:
    """Apply one common natural-language correction.

    Returns (model, message, ok). Unknown requests do not mutate the model.
    """
    import copy
    m = copy.deepcopy(model)
    instruction = _clean(text)
    if not instruction:
        return m, "Type a correction first.", False
    low = instruction.lower()

    add = re.match(r"^(?:add|insert)(?: a)? (?:new )?step(?: after step (\d+))?[:,]?\s+(.+)$", instruction, re.I)
    if add:
        after = int(add.group(1)) if add.group(1) else len(m["steps"])
        value = _clean(add.group(2))
        step = {"id": "st-" + uuid.uuid4().hex[:6], "text": _wrap_label(value, 500), "actor": _role(value), "system": _system(value), "decision": _is_decision(value)}
        m["steps"].insert(max(0, min(after, len(m["steps"]))), step)
        return m, f"Added step after {after}.", True

    remove = re.match(r"^(?:remove|delete) step (\d+)$", instruction, re.I)
    if remove:
        idx = int(remove.group(1)) - 1
        if 0 <= idx < len(m["steps"]):
            removed = m["steps"].pop(idx)["text"]
            return m, f"Removed step {idx + 1}: {removed}", True
        return m, "That step number does not exist.", False

    rename = re.match(r"^(?:rename|change|rewrite) step (\d+) (?:to|as)[:,]?\s+(.+)$", instruction, re.I)
    if rename:
        idx = int(rename.group(1)) - 1
        if 0 <= idx < len(m["steps"]):
            m["steps"][idx]["text"] = _clean(rename.group(2))
            m["steps"][idx]["actor"] = _role(m["steps"][idx]["text"])
            m["steps"][idx]["system"] = _system(m["steps"][idx]["text"])
            return m, f"Updated step {idx + 1}.", True
        return m, "That step number does not exist.", False

    move = re.match(r"^move step (\d+) (?:to )?after step (\d+)$", instruction, re.I)
    if move:
        src, dst = int(move.group(1)) - 1, int(move.group(2)) - 1
        if 0 <= src < len(m["steps"]) and 0 <= dst < len(m["steps"]):
            step = m["steps"].pop(src)
            if src < dst:
                dst -= 1
            m["steps"].insert(min(dst + 1, len(m["steps"])), step)
            return m, f"Moved step {src + 1} after step {dst + 1}.", True
        return m, "That step number does not exist.", False

    trigger = re.match(r"^set trigger (?:to|as)[:,]?\s+(.+)$", instruction, re.I)
    if trigger:
        m["trigger"] = _clean(trigger.group(1))
        return m, "Updated the trigger.", True

    exception = re.match(r"^add exception(?: when)?[:,]?\s+(.+)$", instruction, re.I)
    if exception:
        value = _clean(exception.group(1))
        m.setdefault("exceptions", []).append({"id": "ex-" + uuid.uuid4().hex[:6], "when": value, "handling": "Confirm the handling and owner.", "step_id": ""})
        return m, "Added an exception.", True

    actor = re.match(r"^(?:set )?(?:the )?(?:actor|role) (?:for )?step (\d+) (?:is|to)[:,]?\s+(.+)$", instruction, re.I)
    if actor:
        idx = int(actor.group(1)) - 1
        if 0 <= idx < len(m["steps"]):
            m["steps"][idx]["actor"] = _clean(actor.group(2))
            m["roles"] = sorted({s["actor"] for s in m["steps"] if s["actor"]})
            return m, f"Set the actor for step {idx + 1}.", True
        return m, "That step number does not exist.", False

    # "step 2 should be ..." and "step 2 is ..." are common shorthand.
    shorthand = re.match(r"^step (\d+) (?:should be|is|becomes)[:,]?\s+(.+)$", instruction, re.I)
    if shorthand:
        idx = int(shorthand.group(1)) - 1
        if 0 <= idx < len(m["steps"]):
            m["steps"][idx]["text"] = _clean(shorthand.group(2))
            return m, f"Updated step {idx + 1}.", True

    return m, "I can change a step, add/remove one, move one, set the actor or trigger, or add an exception. Try: “rename step 2 to Finance approves” or “add exception when the document is missing”.", False


def guided_model(title: str, trigger: str, steps_text: str, decisions_text: str = "", exceptions_text: str = "", roles_text: str = "", systems_text: str = "") -> dict[str, Any]:
    """Build a model from the structured guided-intake fields.

    Each line is one step; this prevents a long spoken transcript from becoming
    a single step. Decisions are lines whose text appears in the decisions box.
    """
    def lines(value: str) -> list[str]:
        return [clean_input(x) for x in re.split(r"\n+", value or "") if clean_input(x)]

    steps = []
    decision_lines = [x.lower().rstrip(".") for x in lines(decisions_text)]

    def _decision_link(low: str, d: str) -> bool:
        if not d:
            return False
        if low == d or low in d or d in low:
            return True
        stop = {"the", "a", "an", "it", "is", "are", "to", "for", "of", "and", "then", "if", "when", "this", "that"}
        lw = [w for w in re.findall(r"[a-z0-9]+", low) if w not in stop]
        dw = [w for w in re.findall(r"[a-z0-9]+", d) if w not in stop]
        return len(lw) >= 2 and all(w in dw for w in lw[:3])

    for text in lines(steps_text):
        low = text.lower().rstrip(".")
        matched = any(_decision_link(low, d) for d in decision_lines)
        steps.append({
            "id": "st-" + uuid.uuid4().hex[:6],
            "text": _wrap_label(text, 140),
            "actor": _role(text),
            "system": _system(text),
            "decision": matched or _is_decision(text),
        })
    exceptions = [
        {"id": "ex-" + uuid.uuid4().hex[:6], "when": _wrap_label(text, 90), "handling": "Confirm the handling and owner.", "step_id": steps[-1]["id"] if steps else ""}
        for text in lines(exceptions_text)
    ]
    open_questions = []
    if not steps:
        open_questions.append("Add at least one step.")
    if not any(s["decision"] for s in steps):
        open_questions.append("Where does someone make a decision or choose a branch?")
    if not exceptions:
        open_questions.append("What happens when the normal path fails or something is missing?")
    def items(value: str) -> list[str]:
        return [x for line in lines(value) for x in (clean_input(p) for p in re.split(r"\s*,\s*", line)) if x]

    return {
        "title": (title or "Untitled process").strip()[:120],
        "trigger": _wrap_label(clean_input(trigger), 140),
        "steps": steps,
        "exceptions": exceptions,
        "roles": items(roles_text) or sorted({s["actor"] for s in steps if s["actor"]}),
        "systems": items(systems_text) or sorted({s["system"] for s in steps if s["system"]}),
        "open_questions": open_questions,
        "source_text": "Guided intake",
    }
