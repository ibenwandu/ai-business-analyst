# AI Business Analyst — UX brief (v0.1)

The UI is the product surface. Both a non-technical SME and a technical transformation lead must be able to use it without a manual.

## People and screens

### 1. Analyst — setup
A short wizard: process name and boundary → process owner → SME list → interview guide → review rounds. Shows exactly what will be asked and who will see it.

### 2. SME — interview
One question at a time, with:
- a plain-language “why we’re asking” line
- a progress strip for the coverage areas (main path, decisions, exceptions, handoffs, systems, timings)
- “skip / not sure” without penalty
- a final read-back: “here is what I understood — correct me”
- resume by link; no account/password required
- mobile-first, large type, no jargon, no blank screens

### 3. Analyst — reconciliation board
Three columns/lanes:
- **Agreed**
- **Needs input** (variant, vantage point, stale, as-designed vs as-practiced)
- **Owner decision** (true disagreement)
Each item shows evidence without exposing names in shared views. Analyst can generate the next review pack.

### 4. SME — review round
Only their relevant questions, in plain language, with the current merged draft excerpt. One answer per point; no other SME’s raw comments.

### 5. Owner — decisions and sign-off
Decision queue with both accounts and evidence. One decision per item. Sign-off screen shows coverage, unresolved items and version 1.0 summary.

### 6. Analyst — artefact preview and export
Readable process guide, decision table, exception list and JSON. “What will change in v1.1” is visible before publishing.

## Interaction rules

- One primary action per screen.
- Plain language; define “handoff”, “exception”, “variant” inline the first time.
- Save after every answer; never lose a session.
- Show what the tool understood, not just a success state.
- No names in shared/review views; show a clear anonymity indicator.
- Owner decisions are explicit; the tool never auto-resolves a real disagreement.
- Empty states always say what to do next.

## Technical shape for v0.1

- **FastAPI + Jinja/HTMX + SQLite** for a local-first, low-dependency app; no React build step needed to test the flow.
- One tenant per workspace; no client data in the public repo.
- The same data model serves UI and JSON export.
- Accessibility: keyboard-complete, visible focus, WCAG AA contrast, mobile layout.

## First usability test

Three users: one SME, one analyst, one owner. Task: take one synthetic process from setup to signed artefact. Success = all three reach their screens and the analyst exports the signed package without help.
