# AI Business Analyst

**Turn how work actually happens into one signed, version-controlled, AI-ready record.**

Most organizations want to become AI-ready, but the process knowledge they need is undocumented, scattered across files, or living in the heads of long-serving subject-matter experts. Ask three SMEs about the same process and you often get three different accounts.

This tool runs a structured method to fix that:

1. interview each SME separately
2. capture claims with source and evidence
3. build one draft that separates agreement, variant, stale account and genuine disagreement
4. run an anonymous review round
5. let the process owner decide and sign version 1.0
6. export a process guide, decision table, exception list and machine-readable process JSON

The contradiction handling is a mechanism. **The deliverable is the signed artefact.**

## Industry-agnostic by design

The core schema is generic: process, trigger, actor/role, step, decision, exception, handoff, system, input/output, timing, variant, evidence, artefact. Industry packs only change terminology, roles and sample templates.

The open-source build ships with two unrelated **synthetic examples** (fictional, not client data):

- **Service request to close-out** — service operations pack
- **Invoice approval and payment** — finance approvals pack

If a second industry needs a code change, the architecture has failed.

## Module 1 — describe → visualize → correct

Module 1 is the user/team-led slice of the product: describe a process in text or browser speech, get a step-wise outline and a graphical workflow, correct it in plain language, and export the current version.

- `/m1` — optional **second account**: compare two descriptions, show order/owner/decision conflicts with sources and gap-marked missing exception paths; nothing is auto-merged
- `/m1/ai` — AI-led adaptive oral intake (local adaptive policy; browser speech; optional LLM phrasing)
- `/m1/llm` — connect an LLM from a closed allow-list (OpenAI, Anthropic, Google, Mistral, Groq, local Ollama)
- `/m1/guided` — guided questionnaire
- `/m1` — start a process from a typed/spoken description
- `/m1/<session>` — outline, graph, correction chat, version history
- `/m1/<session>/export.txt` — standalone step-wise text outline
- `/m1/<session>/export.json` — structured process model
- `/m1/<session>/export.html` — standalone visual

See [docs/MODULE-1.md](docs/MODULE-1.md). The deterministic extractor and the AI-led adaptive interviewer are deliberately conservative; an external LLM adapter is a later layer, not a requirement for the first slice.

## Run it locally only — important limits

This is a **single-user localhost demo**, not a hosted service. Keep it on `127.0.0.1`; do not expose it to a network or run it as a shared/public app.

- **No login.** The app only answers requests from this computer, and every change needs a per-run session cookie plus a same-origin check. Anything running as you on your computer can still use it.
- **LLM keys:** prefer the `AIBA_LLM_*` environment variables. A saved key (`<AIBA_STATE_DIR>/llm.json`) is owner-only on macOS/Linux; Windows does not enforce it.
- **LLM output is untrusted** input: validated, capped and escaped, but prompt injection can still mislabel a process — review the readback.
- **Human usability test is still open.** Three independent AI-tester sessions were run (2 completed end-to-end); the human protocol is in `docs/USABILITY-MODULE-1.md`.
- Security scope, fixes and known limits: [docs/RED-TEAM.md](docs/RED-TEAM.md), [docs/SECURITY-CHANGELOG.md](docs/SECURITY-CHANGELOG.md). LLM adapters: [docs/LLM-ADAPTERS.md](docs/LLM-ADAPTERS.md).

## Run it locally

    python -m venv .venv
    # Windows: .venv\Scripts\activate     macOS/Linux: source .venv/bin/activate
    pip install -r requirements.lock
    python -m uvicorn app.main:app --reload --port 8900

Python 3.11 or newer. `requirements.lock` is the tested set of dependency versions. To run the tests, also `pip install pytest` and run `python -m pytest`. Do not use `pip install -e .`: the repository is not packaged.

To keep the demo state inside a particular directory:

    AIBA_STATE_DIR=/path/to/state python -m uvicorn app.main:app --port 8900

Open http://127.0.0.1:8900

The examples are synthetic. No client data is included.

## What is in v0.1

- Local-first FastAPI + Jinja server-rendered UI
- Two industry packs and two synthetic processes
- New-process setup wizard: choose a pack, name the owner, add SMEs, answer the six generic questions
- Atomic claim extractor: interview answers split into statements; agreeing claims become agreed, divergent claims become open points and owner decisions
- Interview transcripts with coverage and read-back
- Analyst reconciliation board
- Anonymous review pack with saved SME feedback
- Owner decision queue and sign-off
- Draft/signed artefact page and process JSON
- Local persistent state at `~/.aiba/state.json` by default; set `AIBA_STATE_DIR` to relocate it
- State survives restart; **Reset workspace** clears your processes (synthetic examples are on a separate Examples page)

## The DoD

A process is done when scope, separate interviews, coverage, traceability, differences, anonymous review, owner sign-off, complete outputs and a downstream AI check are all in place. See [docs/DOD.md](docs/DOD.md) for the canonical Definition of Done.

## Status

Prototype. 51 tests pass, 1 skipped on Windows (52 on Linux/CI); see docs/RED-TEAM.md for the security scope and local-only limits. Three independent AI-tester usability sessions run (2 completed end-to-end; human participant test still open). No client data, no external sends. Apache-2.0.
