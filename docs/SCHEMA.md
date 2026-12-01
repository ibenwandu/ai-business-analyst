# Core schema (v0.1)

The same record serves the UI, the review packs and the exported process JSON. Industry packs change labels and templates, never these structures.

## Process

- id, title, industry_pack, description
- owner: {id, name, role}
- status: in_progress | signed
- smes[]: {id, name, role, tenure, coverage, readback, last_seen}
- interviews[]: {sme_id, area, question, answer, basis, status}
- claims[]: {id, sme_id, area, step, text, basis, confidence, status, label?, note?}
- open_points[]: {id, title, label, summary, claims[], owner, status}
- decisions[]: {id, title, summary, status, options[], decision}
- artefact: {title, version, status, sections[], decision_table[], exceptions[], process_json}
- signature?: {name, signed_at}

## Claim status

- agreed
- needs_input
- owner_decision
- decided

## Difference labels

- variant — a legitimate branch
- vantage_point — different roles see different slices
- out_of_date — one account describes an older process
- as_designed_vs_practiced — official version differs from practice
- real_disagreement — only the process owner can decide

## Evidence basis

did | saw | told | official | document

## Rules

- Every claim belongs to a known SME.
- Every published sentence traces to a claim or an owner decision.
- Review packs are projections; they contain no contributor names or raw transcript.
- A signed artefact is immutable; later changes create a new version.
- The process owner signs; the tool never signs or decides on their behalf.
