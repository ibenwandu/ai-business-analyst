# Security review: scope and known limits

Last reviewed: 2026-12-16 (source review, live probing of a local instance, dependency and static scans).

## In scope
The local web app (`app/`), its LLM adapters, its on-disk state, and the repository's dependencies and history.

## Out of scope
Running the app as a shared or public service. It is not designed for that and has no user accounts.

## Known limits (accepted for a local demo)
- No login. Anything that runs as you on your computer can use the app.
- State and a saved LLM key are stored as plain files (owner-only permissions on macOS/Linux; not enforced on Windows).
- The content security policy still allows inline scripts, because the pages use them.
- Prompt injection into an LLM provider can make output misleading. Output is validated, capped and escaped, and has no access to tools or files.
- A signature is a name plus a SHA-256 fingerprint of the record. It shows that the record changed after signing. It is not a legal or cryptographic signature by the person.

Fixes are listed in [SECURITY-CHANGELOG.md](SECURITY-CHANGELOG.md). Report problems as described in [../SECURITY.md](../SECURITY.md).
