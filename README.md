# Tenkatsu ✍️

**Tenkatsu is a stateless, LAN-only, multilanguage proofreading tool.** Paste text
on the left, pick a language and register (Du vs. Sie, keigo, …), press
*Proofread*, and get corrected text plus explained corrections on the right —
powered by your own OpenAI-compatible local LLM. The name comes from 添削
(*tenkatsu*, "correction").

AI tools were used during development.

## 🧭 How it works

```mermaid
flowchart LR
    A[Zola-built web page] -->|POST /proofread| B[FastAPI]
    B --> C[Pydantic AI agent]
    C -->|structured output| D[OpenAI-compatible local LLM]
    C -->|corrected text + corrections| B
```

One request, one structured response: the corrected text plus a numbered list
of corrections, each tagged with a category (spelling, grammar, punctuation,
style, register) and a short explanation in the explanation language you
choose. Nothing is stored — every run is stateless.

### Register and politeness

The register control tells the agent which speech level to use:

| Setting | Behavior |
|---|---|
| Keep as written (default) | The agent detects and preserves the input's register. |
| Informal | Casual register: German *Du*, Japanese plain form, … |
| Neutral | Polite but neither distinctly formal nor casual. |
| Formal | Respectful register: German *Sie* (never *Du*), Japanese keigo, French *vous*, Spanish *usted*, … |

Every register change is explained and tagged with the `register` category, so
you can study exactly when and why formality shifts.

## 🚀 Quick start (local)

1. Point the agent at your local LLM: copy `example.env` to `.env` and set
   `LLM_URL` (e.g. `http://localhost:8080/v1` for llama-server) and
   `LLM_MODEL_NAME`.
2. Run the app:

   ```sh
   uv sync --locked
   just site   # optional; only needed after editing site/
   just run    # serves the site and API on http://localhost:9030
   ```

3. Open <http://localhost:9030>, paste text, press *Proofread*.

## 🐳 Quick start (Docker)

```sh
cp example.env .env   # set LLM_URL and LLM_MODEL_NAME
docker compose up -d --build
```

The container serves the built site and API on `${TENKATSU_PORT:-9030}`.

## 📥 API

`POST /proofread` accepts JSON and returns the structured proofreading result.
Text is capped at 2000 characters. See the [API reference](docs/api.md) for
payloads and error behavior.

`GET /api/health` responds `{"status": "ok"}` when the service is up.

## 🔒 Privacy and access

Tenkatsu has no authentication; it is meant for a trusted LAN. Text you paste
is sent to your configured LLM endpoint and nowhere else, and nothing is
persisted. If you expose it beyond your LAN, restrict access with a host
firewall or an authenticating reverse proxy.

## 🛠️ Development

Use Python 3.12, [`uv`](https://github.com/astral-sh/uv), [`just`](https://just.systems/man/en/), and [Zola](https://www.getzola.org):

```sh
just          # format, lint, and sort imports
just check    # type check (ty) and verify formatting/linting
just test     # run the test suite
just run      # run the app in developer mode
just site     # rebuild the Zola site into site/public
```

The agent's structured output and the API contract are covered by tests that
never touch the network (`pydantic-ai` `TestModel`).

## 📄 License

Licensed under the [GNU Affero General Public License v3.0](LICENSE).
