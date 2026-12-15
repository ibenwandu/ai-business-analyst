# Module 1 usability test

**Goal:** confirm a first-time user can describe a process, review the outline and graph,
correct it in plain language, and export it — without a manual or facilitator help.

## Participants

- **3 first-time users** who have not seen the build. No BA or product-training required.
- One participant may be the process owner; the others can be operators or team leads.
- Record only role/context; do not store participant names in the repo.

## Session — 15 minutes

1. **Open** http://127.0.0.1:8900/m1 — give only the URL and the task.
2. **Describe** a real process they know using the **AI-led oral intake** (`/m1/ai`): trigger,
   at least three steps, one decision, one exception, roles and systems. Voice or typing.
3. **Review** the step-wise outline before the graph; confirm or correct one step in plain
   language (e.g. "rename step 2 to Finance approves").
4. **Correct** one more item from the graph or outline; check that a new version appears and
   the previous version is still available.
5. **Export** the text outline, the visual HTML and the JSON.
6. Ask: "In your own words, what does this tool do?" and "What would stop you using it?"

## Pass criteria

- Completes the description → outline → graph → correction → export loop with **no help**
  beyond opening the link.
- Sees the outline before relying on the graph.
- A correction produces a visible new version, and the prior version remains viewable.
- Finds all three exports without prompting.
- Says the tool turns a process description into a reviewable workflow (not "a form" or "a chatbot").

## Record

For each participant:
- completed / blocked
- where they hesitated or asked for help
- exact words used for the tool and for "outline", "graph", "version"
- whether they trusted the output and why
- one fix that would remove the biggest friction

Do not explain the UI during the test. Fix the flow, not the person.

## Status

- **Automated/E2E:** 22/22 tests pass; AI-led intake + exports exercised end-to-end.
- **Pilot sessions:** 3 independent tester sessions (AI agents acting as first-time users) —
  see `docs/USABILITY-MODULE-1-RESULTS.md`.
- **Human participants:** **not yet run.** A real human usability test needs 3 first-time
  human participants; it cannot be truthfully claimed from automated or AI-tester sessions.
