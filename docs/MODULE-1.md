# Module 1 — Process description to graphical workflow

**Status:** Module 1 prototype implemented, 2026-12-09; AI-led adaptive oral intake + standalone text-outline export added 2026-12-15  
**Correction:** the product is sector-agnostic and user/team-led. "SME interview" is not a mandatory layer in the core product; it is one possible source later. Module 1 has only **the user/team** and **the system**.

## Purpose

Take an oral or written description of how a process works and turn it into a clear graphical workflow that the user can inspect, correct and keep iterating — without needing a business analyst, a workshop or a separate SME round.

## User

An individual or team member who knows the process and can describe it. No analyst role required.

## Inputs

- Oral description (voice note or live speech)
- Written description (free text, notes, existing SOP, chat message)
- Optional supporting material: forms, screenshots, system names, examples

## Outputs

- A **step-wise text outline**: numbered trigger, steps, decisions, exceptions, roles and systems
- A graphical workflow: the same process rendered visually
- A structured process JSON behind both views
- A visible change history: what the user corrected, when, and which version is current
- Exportable visual (HTML/PNG) and JSON for documentation or later AI grounding

## Core loop

1. **Capture** — user describes the process in their own words.
2. **Extract** — system parses candidate process elements and flags what is missing or ambiguous. This is internal structure, not the user-facing presentation.
3. **Step-wise text outline** — system presents the process as a numbered, readable outline. The user checks the sequence and wording here before seeing the graph.
4. **Draft visual** — system renders the same structure as a graphical workflow.
5. **Review** — user reads the graph and points at what is wrong or missing.
6. **Correct** — user says, for example, "no, finance approves after the manager", "add an exception when the document is missing", or "that step is two steps".
7. **Patch + version** — system applies the correction to both the outline and graph, shows the diff, and keeps the previous version.
8. **Repeat** until the user accepts the workflow.

## Behaviour rules

- **Never invent a step.** Missing information is shown as an open question, not filled in silently.
- **Preserve the user's language.** Sector terms stay as the user says them; no forced ontology.
- **Every correction is a patch**, not a silent rewrite. The user can see what changed.
- **The graph and the structured model stay in sync.** A visual edit updates the JSON; a JSON change updates the visual.
- **Unknowns are visible.** "Not stated" and "assumed" must be distinguishable.
- **One process at a time.** Module 1 does not try to reconcile multiple contributors.

## Non-goals for Module 1

- Separate SME interviews
- Anonymous multi-person review
- Owner sign-off / frozen governance baseline
- Cross-organization benchmarking
- Automated decisions about which account is "correct"

Those belong to later modules, if needed.

## Acceptance criteria

1. From a 3–5 minute oral description, the system produces a readable workflow with at least trigger, 3+ steps, one decision and one exception.
2. The user sees a numbered step-wise text outline before the graph, and can correct it in natural language.
3. The user can correct a step and see both the outline and graph change without editing JSON.
4. A correction creates a new version with a visible diff; the prior version remains available.
5. Missing information appears as an explicit question or unknown marker.
6. The output exports as a text outline, a visual, and structured JSON.
7. The same build can represent two unrelated sectors by changing only the user's words and configuration — no code fork.


## Intake — guided + AI-led (both implemented)

Two ways to produce the same description, both feeding the same process model, outline, graph and correction loop:

1. **Guided questionnaire** (`/m1/guided`) — one field at a time: trigger, one step per line, decisions, exceptions, roles and systems. Every field has a browser-speech microphone.
2. **AI-led adaptive oral intake** (`/m1/ai`) — a local adaptive interviewer asks one section at a time, follows up when steps are thin, reads the process back, accepts natural-language corrections, and only then builds the workflow. Voice uses the browser speech API; the adaptive policy is local and deterministic (no external model or data leaves the machine).

After intake, each step can be edited individually by typing or speaking a replacement. Spoken text is cleaned of common fillers and typo patterns before extraction.

## Exports

- `/m1/<session>/export.txt` — standalone step-wise text outline
- `/m1/<session>/export.html` — standalone visual
- `/m1/<session>/export.json` — structured process model

## Known limits (Module 1 prototype)

- The AI-led interviewer uses a local deterministic policy, not an external LLM; an LLM adapter is a later option.
- No real **human** usability test yet. Three independent AI-tester pilot sessions were run (2 completed end-to-end, 1 partial due to wrap-up; see `USABILITY-MODULE-1-RESULTS.md`); 24 tests pass. A human test needs 3 first-time participants.
- One process at a time; no SME interviews, anonymous review, owner sign-off or frozen baseline (full-product DoD).
