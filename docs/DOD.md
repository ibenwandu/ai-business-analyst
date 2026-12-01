# AI Business Analyst — Definition of Done

## Product purpose

The tool is **industry-agnostic**. It does not encode Ontario Health, healthcare, public sector or any one process. Any organization with undocumented ways of work can configure a process and use the same core engine.



Turn the tacit knowledge of subject-matter experts into a **signed, version-controlled, AI-ready record of how the organization actually works** — processes, procedures, operational guides and ways of work — so an AI transformation can be built on one agreed artefact instead of conflicting memories.

**The outcome is the artefact, not the argument.** Contradiction handling is one mechanism used to produce a trustworthy artefact; it is not the product's purpose.

## Done for one process — signed baseline

A process is **Done** only when all of these are true:

1. **Scope and ownership are explicit** — process boundary, process owner and SME list are recorded and approved by the analyst.
2. **Every SME is heard separately** — each interview covers context, a real recent case, gaps, edge cases and a read-back.
3. **The coverage tracker is closed or consciously carried** — main path, decision rules, exceptions, handoffs, systems, inputs/outputs and timings have no unaddressed critical gap.
4. **Every statement is traceable** — each published statement links to a claim, its source, when it was said and how the SME knew it (did it / saw it / was told / official version).
5. **Differences are classified and dispositioned** — agreement, variant, vantage point, out of date, as-designed vs as-practiced, or real disagreement. Real disagreements go to the process owner; the tool records the decision and never invents one.
6. **The anonymous review round is complete** — a name-free review pack was generated from the ledger, SMEs reviewed only their relevant points, feedback was incorporated, and no contributor names leaked into shared material.
7. **The process owner signs version 1.0** — the baseline is frozen, versioned and accompanied by a decision log. Later changes create a new version; they do not silently edit the signed baseline.
8. **The outputs are complete and usable** — process map/SOP, decision table, exception list, roles/handoffs/systems/inputs/outputs/timings, and a machine-readable process JSON. A human can follow it; an AI can be grounded in it.
9. **A downstream check passes** — a small set of scenario questions can be answered correctly from the artefact by someone who did not run the interviews, and the AI test set confirms the model is specific enough to use.

## Done for the MVP test

- **Two unrelated synthetic processes**, in two different industries, run through the same build with configuration only — no code forks and no hard-coded roles, steps or document types.

- One real process, **3–4 SMEs**, one analyst.
- The manual baseline is recorded **before** the tool run: interviews, rounds, meetings, analyst hours, rework.
- The tool produces a signed baseline with the outputs above.
- The comparison shows whether it reduced rounds and analyst hours **without reducing completeness or traceability**.
- The result is usable as an AI grounding artefact, not only a readable document.

## Done for the open-source release

- Synthetic three-SME fixture with a hand-built gold process.
- One-command demo that goes **from interviews to a signed process artefact**, not “watch a contradiction resolved.”
- README states the purpose and DoD clearly; no client data; Apache-2.0 licence; schema, tests and contribution guide.
- A reader can see the full artefact: process model, open points, review pack, change summary and final SOP/JSON.

## Done for the paid concierge engagement

- The client receives a signed baseline, the decision log, the SOP/process guide, decision table, exception list and JSON.
- The client’s process owner has signed; the client can hand the artefact to an AI team without reconstructing the process from interviews.
- The engagement report states rounds, hours, open points and limitations — no claim of “fully automated documentation.”

## Done for the MVP interface

- An SME with no training can finish a guided text interview on a phone in one sitting, or resume from a link.
- The SME sees one question at a time, a plain-language explanation of why it is asked, and a read-back of what the tool understood.
- The analyst can see, in one board, what is agreed, what is open, what changed and what needs the owner.
- The process owner can decide the genuine disagreements and sign the baseline without reading raw transcripts.
- No shared screen exposes a contributor name; the anonymity status is visible before any review pack is sent.
- A three-person usability test (at least two non-technical) reaches the signed artefact without hand-holding.

## Industry-agnostic rules

- The core schema uses neutral concepts: process, actor/role, step, decision, exception, handoff, system, input, output, timing, variant, evidence.
- Industry terminology is a **language pack**, not a schema change: e.g. customer/client/patient/member; ticket/case/order/job.
- No hard-coded process names, departments, regulatory terms or document templates in the engine.
- The demo may use one example process, but it is labelled as an example and is replaceable by another pack.
- The same UI and artefact lifecycle work for a service process, a finance approval flow, a manufacturing changeover, a claims process or an HR onboarding flow.

## Non-goals

- Not a contradiction-resolution chatbot.
- Not process mining or log/ticket verification in v1.
- Not a replacement for the analyst, process owner or SME judgment.
- Not a generic “AI transformation” chatbot with no signed artefact.
- Not a tool that publishes anything without analyst and owner approval.

## Success measures

- **100% traceability** from published output to claim/decision.
- **Signed baseline** achieved for the process.
- **Rounds and analyst hours** lower than the manual baseline.
- **Coverage** of main path, decisions, exceptions, handoffs and systems.
- **SME correction rate** falls across read-backs.
- **Downstream AI Q&A/scenario accuracy** on the signed artefact.

## Guardrail

If the team is optimizing the conflict demo, the interview experience or the UI before the signed artefact exists, the project is off-track. The artefact is the deliverable; everything else supports it.
