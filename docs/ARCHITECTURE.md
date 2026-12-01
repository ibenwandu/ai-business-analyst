# AI Business Analyst — industry-agnostic architecture

## The invariant

Every industry has the same underlying problem:

1. Work is performed but not documented consistently.
2. Knowledge sits with individuals and in scattered files.
3. Accounts disagree or are out of date.
4. The organization needs one curated, sanitized, version-controlled, signed record it can use — for people, audit, onboarding and AI grounding.

The product solves that invariant. It does not solve "the Ontario Health service blueprint" or "a healthcare process."

## Generic core model

| Concept | Meaning | Examples across industries |
|---|---|---|
| Process | One bounded way of work | claim intake, loan approval, change request, onboarding, machine changeover |
| Trigger | What starts it | ticket, application, order, incident, scheduled date |
| Actor / role | Who does a step | analyst, technician, approver, coordinator, operator |
| Step | A unit of work | verify, triage, approve, hand off, close |
| Decision | A branch with a rule | approve/reject, escalate, rework, route |
| Exception | The non-standard path | missing document, failed check, no stock, urgent case |
| Handoff | Transfer of responsibility | team → team, system → person, shift change |
| System | Tool/data used | ERP, CRM, inbox, spreadsheet, paper form, legacy app |
| Input / output | What enters and leaves the process | form, case file, PO, work order, report |
| Timing | SLA, queue time, cycle time, cut-off | 2 days, same shift, before month-end |
| Variant | A legitimate branch | region, client type, product, channel |
| Evidence | Why a claim is believed | did it, saw it, told, official version, document |
| Artefact | The signed, versioned output | SOP, process guide, decision table, exception list, JSON |

## Configuration, not forks

- **Industry pack** = terminology + common roles + sample process templates + compliance fields.
- It never changes the schema. A bank and a hospital use the same tables and the same review lifecycle.
- A pack can add labels such as "patient" or "claimant" for display only; the core stores actor, subject and case.
- Process templates are editable examples, not hard-coded product behaviour.

## Ingestion should be source-agnostic

The common input is **unstructured material**, not interviews alone:

- SME interviews (text first, voice later)
- existing SOPs, policies, forms, checklists
- screenshots and system exports
- email/chat excerpts (sanitized)
- workshop notes

The same pipeline applies: extract claims → preserve source/provenance → compare → reconcile → review → sign.

## Sanitization is a first-class stage

Before any shared review pack:
- remove names, emails, phone numbers, account numbers and customer identifiers
- flag role/team/shift details that could identify a contributor
- separate the raw source record (analyst-only) from the generated review projection
- keep an audit of what was redacted and why

Sanitization is not "strip names at the end"; it is a projection step with an anonymity check.

## Versioning and sign-off are generic

Every artefact has:
- version number
- author/contributor record (protected)
- owner sign-off
- decision log
- change summary
- immutable baseline; later edits create a new version

## Required generality test

Before publishing the MVP, run **two unrelated synthetic processes in two industries** through the same build, changing only configuration. For example:

1. A service operation: request → triage → schedule → deliver → close.
2. A finance operation: invoice → validation → approval → payment → reconciliation.

If either needs a code change, the architecture is not industry-agnostic enough.
