# Security changelog

## 2026-12-16 hardening
Found in a pre-publication review of the public repository.

| Area | Change |
|---|---|
| Network exposure | Requests from any address other than loopback are refused; the `testserver` host is no longer accepted. |
| Writes from other sites or local apps | Every POST/PUT/PATCH/DELETE needs the per-run session cookie (set on the first page load) and an `Origin` that equals the app's own origin. A missing cookie, another localhost port, or `Origin: null` without same-origin context is refused. |
| State change on GET | `GET /m1/ai` no longer creates a record; starting an AI-led intake is now a POST. |
| Request size | The 256 KB cap now counts bytes as they arrive, so chunked uploads cannot bypass it (413). |
| Input limits and errors | Answers, feedback and signer names are length-capped; unknown process/review/decision IDs return 404 instead of 500; a decision must be one of its listed options; a signed record is frozen. |
| Signing | The sign date is the real date; the signature stores a SHA-256 fingerprint of the process record and the owner page shows whether the record still matches it. The hardcoded `last_seen` date was removed. |
| Files | State, interview and LLM-key files are written owner-only (0600 file, 0700 folder). |
| Dependencies | Minimum versions raised past published advisories (jinja2, python-multipart, starlette, fastapi); `requirements.lock` pins the tested set; Dependabot and a CI job (tests plus `pip-audit`) added. |
| Documentation | `SECURITY.md` now gives a private reporting route; this file and `RED-TEAM.md` replace the earlier detailed review notes. |

Tests: `tests/test_hardening.py`.
