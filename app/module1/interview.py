"""AI-led adaptive oral intake for Module 1.

A local, deterministic conversational interviewer. It asks one section at a time,
follows up when a section is thin (steps, decisions), reads back the whole process,
and turns the answers into the same Module 1 process model as the guided form.
No external model or network call is used; the adaptive policy is local and testable.
"""
from __future__ import annotations

import re
from typing import Any

from app.module1 import extractor

YES = re.compile(r"^(?:yes|yep|yeah|yup|correct|right|sounds good|looks good|that(?:'s| is) right|ship it|good)\b", re.I)
NO = re.compile(r"^(?:no|nope|not quite|wrong|fix|change|actually|wait|update|correct)\b", re.I)
DONE = re.compile(r"^(?:done|that(?:'s| is) all|thats all|no more|finished|next|nothing else|all done)[.!]?$", re.I)
NONE = re.compile(r"^(?:none|no|nope|nothing|n/?a|not applicable)[.!]?$", re.I)


def _clean(text: str) -> str:
    return extractor.clean_input(text)


def _steps_from(text: str) -> list[str]:
    """Allow several steps in one message (one per line, or a short 'then' list)."""
    parts = [p.strip(" -•\t") for p in re.split(r"\n+", text or "") if p.strip(" -•\t")]
    if len(parts) == 1 and len(parts[0]) > 80:
        # A spoken paragraph: split on sentence boundaries and "then".
        sentence = [s.strip() for s in re.split(r"(?<=[.!?])\s+(?:then\s+)?|\s+then\s+", parts[0], flags=re.I) if s.strip()]
        if len(sentence) >= 2:
            parts = sentence
    return [_clean(p) for p in parts if _clean(p)]


def _summary(model: dict[str, Any]) -> str:
    steps = model.get("steps", [])
    lines = [f"Trigger: {model.get('trigger') or 'not stated'}"]
    lines.append("Steps: " + ("; ".join(f"{i+1}. {s['text']}" for i, s in enumerate(steps)) or "not stated"))
    if model.get("roles"):
        lines.append("Roles: " + ", ".join(model["roles"]))
    if model.get("systems"):
        lines.append("Systems: " + ", ".join(model["systems"]))
    exc = model.get("exceptions", [])
    if exc:
        lines.append("Exceptions: " + "; ".join(e["when"] for e in exc))
    if model.get("open_questions"):
        lines.append("Still open: " + "; ".join(model["open_questions"]))
    return "\n".join(lines)


def start(title: str = "") -> dict[str, Any]:
    answers = {"title": title.strip() or "Process", "trigger": "", "steps": [], "decisions": [], "exceptions": [], "roles": [], "systems": []}
    first = "What starts the process? One sentence is fine — you can type or use the microphone."
    return {"stage": "trigger", "answers": answers, "done": False, "model": None,
            "history": [{"role": "assistant", "text": first}]}


def _build(state: dict[str, Any]) -> dict[str, Any]:
    a = state["answers"]
    model = extractor.guided_model(
        a.get("title") or "Process", a.get("trigger", ""), "\n".join(a.get("steps", [])),
        "\n".join(a.get("decisions", [])), "\n".join(a.get("exceptions", [])),
        "\n".join(a.get("roles", [])), "\n".join(a.get("systems", [])),
    )
    model["source_text"] = "AI-led oral intake"
    return model


def respond(state: dict[str, Any], text: str) -> dict[str, Any]:
    """Advance the conversation. Mutates a copy of state; returns it with the reply appended."""
    import copy
    s = copy.deepcopy(state)
    said = (text or "").strip()
    a = s["answers"]
    stage = s.get("stage", "trigger")
    if not said:
        s["history"].append({"role": "assistant", "text": "I did not catch that — could you say it again?"})
        return s

    def say(reply: str) -> None:
        s["history"].append({"role": "assistant", "text": reply})

    s["history"].append({"role": "user", "text": said})

    if stage == "trigger":
        a["trigger"] = said
        if not a.get("title") or a.get("title") == "Process":
            a["title"] = " ".join(said.split()[:8]).strip(" .,:;")
        s["stage"] = "steps"
        say("Got it. Now walk me through the main steps in order — one step per message. Say “done” when you have listed them all.")
        return s

    if stage == "steps":
        if DONE.match(said):
            if len(a.get("steps", [])) < 2:
                say("I need at least two steps before I can draw the workflow. What happens after the trigger?")
                return s
            s["stage"] = "decisions"
            say("Steps captured. Are there any decisions or approvals? Tell me the condition and who decides — or say “none”.")
            return s
        new = _steps_from(said)
        a.setdefault("steps", []).extend(new)
        if len(a["steps"]) < 2:
            say("What happens after that?")
        else:
            say("Added. What happens next? Say “done” when you have listed all the steps.")
        return s

    if stage == "decisions":
        if not NONE.match(said):
            a.setdefault("decisions", []).append(said)
        s["stage"] = "exceptions"
        say("What can go wrong, or what exceptions should I capture? Say “none” if there are none.")
        return s

    if stage == "exceptions":
        if not NONE.match(said):
            a.setdefault("exceptions", []).append(said)
        s["stage"] = "roles"
        say("Who is involved — roles or teams? Say “none” if you would rather not list them.")
        return s

    if stage == "roles":
        if not NONE.match(said):
            a.setdefault("roles", []).extend([x.strip() for x in re.split(r"[,\n]+", said) if x.strip()])
        s["stage"] = "systems"
        say("Which systems or tools are involved? Say “none” if none.")
        return s

    if stage == "systems":
        if not NONE.match(said):
            a.setdefault("systems", []).extend([x.strip() for x in re.split(r"[,\n]+", said) if x.strip()])
        model = _build(s)
        s["model"] = model
        s["stage"] = "readback"
        say("Here is what I heard:\n\n" + _summary(model) + "\n\nDoes that sound right? Say “yes” to build the workflow, or tell me what to fix.")
        return s

    if stage == "readback":
        model = s.get("model") or _build(s)
        if YES.match(said):
            s["done"] = True
            s["model"] = model
            say("Building your workflow and outline now.")
            return s
        if len(said.strip(" .!?")) > 2:
            correction = re.sub(r"^(?:no|nope|not quite|actually|wait)[,:\s-]+", "", said, flags=re.I).strip()
            updated, message, ok = extractor.apply_correction(model, correction or said)
            if ok:
                s["model"] = updated
                say("Updated: " + message + "\n\n" + _summary(updated) + "\n\nDoes it look right now? Say “yes” or tell me what else to fix.")
            else:
                say(message + " Say “yes” when it looks right, or tell me a specific change.")
            return s
        say("Tell me what to change (for example, “rename step 2 to Finance approves” or “add exception when the document is missing”), or say “yes” to build it.")
        return s

    say("Something went off-script. Say “restart” if you want to begin again.")
    return s
