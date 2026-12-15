# Security

This repository is a **local-first, single-user demo**. It is not hardened for public hosting.

- Run on 127.0.0.1 only; do not expose to untrusted networks.
- No authentication; the local machine/user is the trust boundary.
- LLM keys are stored locally (best-effort 0600) or in environment variables; no keyring/DPAPI.
- Cross-origin POSTs are refused and Host is allow-listed, but these are defence-in-depth, not authentication.
- Report security issues privately to the repository owner rather than opening a public exploit issue.
- See [docs/RED-TEAM.md](docs/RED-TEAM.md) for the full assessment and residual risks.
