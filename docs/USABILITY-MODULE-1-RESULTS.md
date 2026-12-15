# Module 1 usability sessions — 2026-12-15

**Type:** independent tester pilot (3 sessions, AI agents acting as first-time users).  
**Not a human-participant usability test** — no human users were available for this run; see the protocol in `USABILITY-MODULE-1.md`.

**Build tested:** Module 1 after AI-led adaptive intake + text export (commit `41498c2` plus bug fixes).

## Sessions

| # | Tester | Mode | Result | Notes |
|---|---|---|---|---|
| 1 | tester-ai | AI-led oral intake (`/m1/ai`) | **Partial** | Reached exceptions prompt; stopped on wrap-up request before readback/export. Trigger, 4 steps, decision accepted without app errors. Hesitations: conditions vs steps overlap; no progress indicator or mid-intake review; “AI-led” next to “local policy” created doubt. |
| 2 | tester-free | Free-text (`/m1`) | **Completed** | Built “Client onboarding”, corrected step 3 → v2, exported HTML and JSON. Hesitations: “Edit this step” is hidden/small; JSON download silent; visual opens as HTML not image. |
| 3 | tester-guided | Guided (`/m1/guided`) | **Completed** | Built “Vendor invoice exception process”, edited step 2 → v2, viewed v1, exported text. |

## Bugs/contradictions found and fixed after the sessions

1. **Guided decisions lost** — a decision line (“Manager approves if over $1,000”) did not mark the matching step, so the page still asked for a decision. Fixed in `guided_model`; test added.
2. **Roles/systems with commas not split** — “clerk, manager” / “email, ERP” became one item. Fixed; acronyms preserved (**ERP** not “Erp”).
3. **“Invoice” treated as a system** — step labels rendered “Clerk · Invoice”. Removed from system vocabulary.
4. **Exception double period** — trailing period stripped.
5. **Generic trigger** — free text starting “A new client signs the contract…” now becomes the trigger; test added.

## Remaining friction (not fixed)

- “Edit this step” is a collapsed, low-salience control.
- No progress indicator / mid-intake review of earlier answers in AI-led intake; “done” to close the step list is easy to miss.
- Exporting while viewing an older version exports that version (by design; could be clearer).
- “AI-led” is a **local adaptive policy** (no external LLM); the label can raise expectations — docs state this explicitly.
- Exception handling text is generic (“Confirm the handling and owner”); exceptions render as a branch to End in the graph.

## Verdict

- Module 1 loop is **functionally complete for the prototype slice** and was completed end-to-end in 2 of 3 pilot sessions; the partial session was stopped by the wrap-up request, not an app error.
- **Real human usability test remains open**: 3 first-time human participants are still needed to claim it truthfully.
