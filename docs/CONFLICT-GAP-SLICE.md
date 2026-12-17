# Conflict & gap review slice (Module 1)

Module 1 now supports an optional **second account** on the free-text form (`/m1`). It compares two descriptions of the same process and shows the disagreements and missing coverage instead of silently averaging them.

## What it does

- **Accounts:** optional label for the main description (default "Your account") and a second labelled description (e.g. Ops / Finance).
- **Order conflicts:** when two shared steps appear in opposite order in the two accounts, each pair is shown with both sources ("Ops puts A before B; Finance puts B before A").
- **Owner conflicts:** the same shared step has two different non-empty actors (Manager vs Director).
- **Decision-branch conflicts:** one account treats a shared step as a decision and the other as a plain step.
- **Coverage gaps:** a step mentioned by only one account is flagged as "Step only in ..."; it is not merged away.
- **Exception gaps:** a step with no exception path in either account is flagged "No exception path"; an exception defined in only one account is flagged "Exception path missing in ..." with the source's exception.
- **First screen:** conflicts and gaps render above the workflow graph, before the map. The same content is in text, HTML and JSON exports.
- **Single account:** gaps are still shown; there is no conflict list because there is nothing to compare.

## Deliberate limits

- Deterministic, local only; no LLM call in comparison. The second account is extracted with the local extractor; the primary may use the configured LLM adapter.
- Step alignment is conservative text-token matching (Jaccard >= 0.45 with at least 2 shared tokens); it does **not** understand arbitrary paraphrase or semantic contradiction. If it cannot align two steps, it reports a missing-step gap rather than a conflict.
- Conflicts are **not auto-resolved**. Editing a step or adding an exception marks the existing signals as stale; start a new comparison for a fresh record.
- Still single-user and local-first. No shared workspace, access control, audit trail or sign-off layer is added by this slice.
- Not multi-user concurrency-safe beyond the existing single-process store lock.

## Verify locally

Run `.venv\Scripts\python.exe -m pytest -q`. The suite has 51 passed / 1 skipped on Windows (52 on Linux/CI).

See `tests/test_reconcile.py` for order/actor conflict, exception-gap, route/export and HTML-escaping tests. The workspace capture is `deliverables/AI-BA-conflict-gap-first-screen.png`.
