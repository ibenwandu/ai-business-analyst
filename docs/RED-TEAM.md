# Red-team analysis — 2026-12-15

**Scope:** entire build (Module 1 + full v0.1 app + LLM adapters + templates/exports + git/deps), repo at commit after LLM adapter `4661ab2` plus hardening changes.  
**Method:** independent source audit (redteam-sec), independent adversarial live testing of http://127.0.0.1:8900 (redteam-app), and maintainer verification (tests + live probes).  
**No code was changed by the red-team agents.**

## Findings and disposition

| # | Severity | Finding | Status |
|---|---|---|---|
| R1 | **High** | No auth / Host validation / CSRF on the local app; all state global; any visitor could read sessions or overwrite/clear LLM settings; DNS-rebinding with spoofed `Host` returned 200. | **Fixed (partly):** `TrustedHostMiddleware` allows only 127.0.0.1/localhost/testserver; cross-origin browser POSTs refused; CSP + X-Frame-Options/nosniff/Referrer-Policy added; docs/openapi disabled; session/interview IDs widened to 128-bit. **Residual:** no login — it is a single-user local demo; keep bound to 127.0.0.1 and do not expose it as a shared/public service without auth/TLS. |
| R2 | **Medium** | Path traversal: `POST /new` accepted `industry_pack=..\examples\invoice-approval` or an absolute path and parsed the JSON. | **Fixed:** pack id must be in `packs/*.json`; traversal returns 400; `load_pack` falls back safely for tampered state. Test added. |
| R3 | **Medium** | Unbounded input/state (description, titles, corrections, guided fields) and no body cap. | **Fixed:** 256 KB request cap (413), field caps for create/guided/AI/corrections, store title cap, 128-bit IDs. **Residual:** no rate limiter; local-only. |
| R4 | **Medium** | Key storage plaintext `llm.json`, best-effort chmod ineffective on Windows; HEAD put Google key in URL. | **Fixed:** Google key now sent as `x-goog-api-key` header (not URL); key never returned/echoed; env override; file best-effort 0600. **Residual:** no OS keyring/DPAPI; use env vars or a restricted account if local key theft matters. |
| R5 | **Medium** | Concurrent edits lost one update (unlocked read-modify-write). | **Fixed:** mutation routes serialized with a process-wide re-entrant lock (`store.LOCK`); IDs widened. Lock is single-process only. |
| R6 | **Low** | Prompt injection / untrusted LLM output can mislabel a process or phrase a misleading interviewer message. | **Accepted + constrained:** output is schema-validated / capped / HTML-escaped; no tools/code/file access; readback remains deterministic; documented. |
| R7 | **Low** | `GET /m1/ai` creates an interview (state mutation on GET); error paths; docs exposed. | **Partly fixed:** unknown process now 404 (was 500); docs disabled; headers added. GET side effect remains (low, local); starting page could require POST in a future pass. |
| R8 | **Low** | Dependency ranges unpinned; pytest was in runtime deps; .gitignore missed env/state files; error/docs headers. | **Fixed:** pytest moved to `[project.optional-dependencies] dev`; .gitignore covers env/state/llm/tmp; no keys/state ever tracked (git history scan clean). **Residual:** no lock/SBOM; pin before production. |

## Held (attempted, no exploit)

- **XSS/HTML/JS:** `<script>`, `<img onerror>`, `<svg onload>`, template syntax and attribute-break payloads in title/trigger/steps/decisions/exceptions/roles/systems/edited step text are escaped on session page, home, graph SVG and `export.html`; inert in `.txt`/`.json` attachments. CSP blocks external script/img. Tests cover SVG/HTML escaping.
- **Session IDs / path traversal / header injection:** `..%2f`, `..%5c`, CRLF and quote payloads → 404/303; `Content-Disposition` safe.
- **LLM allowlist:** unknown provider, cross-provider model, arbitrary base URL, >4096-char key and blank key for a new provider rejected; Ollama fixed to 127.0.0.1:11434; key not in `/m1/llm`, redirects or errors; Google key moved out of URL; redirects refused.
- **CSRF:** `Origin: https://evil.example` / `Origin: null` POSTs → 403; same-origin allowed.
- **Prompt injection:** no live model key/Ollama was used; static analysis only — treated as untrusted and escaped/validated.

## Verification

- **35/35 tests pass** (`pytest -q`): functional Module 1, AI-led intake, text export, LLM allowlist/key handling, XSS escaping, traversal, Host, 404, body cap, CSRF.
- Live after fixes: `/m1` 200; `/docs` 404; `/process/nope` 404; `Host: evil.example` → 400; traversal POST → 400; evil-Origin POST → 403; LLM save/clear/allowlist tested.
- Git: no keys/state tracked; history scan for key patterns clean; repo **PRIVATE**.

## Verdict

- **Source repo:** publishable after these fixes; no secrets/state; all High/Medium findings addressed or explicitly residual and documented.
- **Running app:** acceptable as a **single-user localhost demo only**; **not safe as a shared/public service** until authentication, TLS and a shared-state lock/DB are added. Do not expose 8900.
- **Before public:** decide whether to accept the local-only residual (no auth, plaintext local key, single-process lock) and whether the AI-tester usability pilot counts, or complete 3 human sessions. Repo remains **PRIVATE** until Ibe decides.
