# Usability test — 20 minutes

Goal: confirm an SME, an analyst and an owner can complete their part without a manual.

## Setup

Run the demo with the service process in draft:

    python -m uvicorn app.main:app --reload --port 8900

Open http://127.0.0.1:8900/process/service-request

## Test 1 — SME (8 minutes)

Give them only the SME name and the link to the interview page.

Observe:
- Can they answer the first question without asking what is expected?
- Do they understand “skip / not sure”?
- Can they reach the read-back and confirm it?
- Do they ask what happens to their name?

Pass: completes the interview and confirms the read-back; no help beyond opening the link.

## Test 2 — Analyst (6 minutes)

Ask them to find the open points and explain what needs owner input.

Pass: reaches reconciliation, identifies the two open points, and understands that one is a variant and one is as-designed vs practiced.

## Test 3 — Owner (6 minutes)

Ask them to resolve the urgent-job decision and sign version 1.0.

Pass: records the decision, sees the sign button enable, signs, and downloads the process JSON. They do not sign before the decision.

## Record

For each participant, record:
- completed / blocked
- where they hesitated
- exact words they used for “process”, “SME”, “owner”, “review pack”
- whether they trusted the anonymity claim

Do not explain the UI during the test. Fix the flow, not the person.
