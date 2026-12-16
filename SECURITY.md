# Security

This repository is a **local-first, single-user demo**. It is not built for public hosting.

- Run it on this computer only by default. The app answers loopback requests only and refuses any other client address.
- There is no login. The trust boundary is your own computer and user account.
- Every change (POST) needs the session cookie the app hands out on your first page load, and a browser `Origin` that matches the app exactly. Other sites and other local web apps are refused.
- LLM keys: prefer the `AIBA_LLM_*` environment variables. A saved key is written owner-only (0600) on macOS/Linux; on Windows file permissions are not enforced, so use the environment variables there.
- Local state is written owner-only. It is still plaintext: do not put anything in it you would not keep in a text file.

## Running it somewhere other than your own computer

Docker, WSL or a home server need two settings, because the app otherwise refuses non-local clients:

    AIBA_ALLOW_REMOTE=1
    AIBA_ALLOWED_HOSTS=the-name-you-browse-to

There is no login. Only do this on a network you trust, never on the public internet, and put it behind a reverse proxy with authentication if others can reach it. Bind to `127.0.0.1` on the host side of a Docker port mapping (`-p 127.0.0.1:8900:8900`).

## Reporting a problem

Please report security issues **privately** through GitHub: *Security → Report a vulnerability* on this repository (https://github.com/ibenwandu/ai-business-analyst/security/advisories/new). Do not open a public issue with exploit details.

## What changed and what is still open

See [docs/SECURITY-CHANGELOG.md](docs/SECURITY-CHANGELOG.md) for fixes and [docs/RED-TEAM.md](docs/RED-TEAM.md) for scope and known limits.
