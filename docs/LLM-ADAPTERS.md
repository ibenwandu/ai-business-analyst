# Connect your LLM — closed allow-list

Module 1 works with no model connected. Connecting one is optional and local-first.

## Allowed providers and models

| Provider | Models |
|---|---|
| OpenAI | gpt-4.1-mini, gpt-4.1, gpt-4o-mini, gpt-4o |
| Anthropic | claude-sonnet-4-5, claude-haiku-4-5, claude-opus-4-1 |
| Google Gemini | gemini-2.5-flash, gemini-2.5-pro, gemini-2.0-flash |
| Mistral | mistral-small-latest, mistral-medium-latest, mistral-large-latest |
| Groq | llama-3.3-70b-versatile, llama-3.1-8b-instant, openai/gpt-oss-120b |
| Ollama (local) | llama3.2, qwen2.5, mistral, phi4 |

Only these providers/models are accepted. **No arbitrary base URL, endpoint, or model name is accepted.**
Ollama is contacted only at http://127.0.0.1:11434 (local machine).

## Connect

1. Open /m1/llm and choose a provider + model.
2. Paste your API key (not needed for local Ollama) and Save.
3. Disconnect at any time; the local key file is removed.

Keys are stored locally at <AIBA_STATE_DIR>/llm.json (best-effort 0600; default ~/.aiba/llm.json), are **never committed**, never returned by the status page/API, and never written to logs. Environment variables AIBA_LLM_PROVIDER, AIBA_LLM_MODEL, AIBA_LLM_API_KEY override the file.

## What the LLM is used for

- **Free-text extraction** (/m1): the model structures the description into the Module 1 schema. Output is validated; any error/invalid JSON falls back to the local deterministic extractor.
- **AI-led interviewer phrasing** (/m1/ai): the model rephrases the next question. The state machine, required sections, readback and extraction remain local; invalid output falls back to the local prompt.

The LLM never chooses provider endpoints, never executes code, never writes files, and never has tools. Its output is treated as untrusted text: it is validated and HTML-escaped on display/export.

## Privacy

When connected, the process description and (for the interviewer) current interview answers are sent to the provider you chose under that provider's terms. Do not paste client-confidential or personal data unless your provider agreement allows it. With no LLM connected, no process data leaves the machine.

## Threat model (summary)

- **Prompt injection** in a description can influence the model's output; output is validated and escaped, so it can mislabel a process or add a misleading question, but cannot run code or access files. Review the readback.
- **Key theft** requires local access to your user profile / AIBA_STATE_DIR; use env vars or a restricted account if that matters.
- **CSRF**: cross-origin browser POSTs are refused by the same-origin guard; this is not authentication. Keep the app bound to 127.0.0.1 and do not expose it to untrusted networks.
- **Local app has no login**: it is a single-user local demo. Do not run it on a shared/public host without adding auth/TLS.
