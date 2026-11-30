# Tenkatsu API reference

Tenkatsu exposes two endpoints. There is no authentication; the service is
intended for a trusted LAN only.

## `POST /proofread`

Proofreads plain text and returns the corrected text with explained
corrections. Non-streaming: the response arrives once the LLM has finished.

### Request

```json
{
  "text": "Hallo Peter, wie gehts? Kannst du mir morgen helfen?",
  "language": "German",
  "speech_register": "formal",
  "explanation_language": "English"
}
```

| Field | Type | Default | Notes |
|---|---|---|---|
| `text` | string | required | Plain text, 1–2000 characters. Line breaks are preserved; markup is treated as plain text. |
| `language` | string | `"auto"` | Language of the text as a name (e.g. `"German"`), or `"auto"` to detect it. |
| `speech_register` | string | `"auto"` | `"auto"`, `"informal"`, `"neutral"`, or `"formal"`. |
| `explanation_language` | string | `"auto"` | Language for the explanations, or `"auto"` to match the text. |

### Response — `200 OK`

```json
{
  "detected_language": "German",
  "register_used": "formal",
  "corrected_text": "Hallo Peter, wie geht es dir? …",
  "corrections": [
    {
      "original": "wie gehts? Kannst du",
      "corrected": "wie geht es dir? Können Sie",
      "category": "register",
      "explanation": "Formal address requires Sie instead of du."
    }
  ]
}
```

Each correction is tagged with exactly one category:

| Category | Meaning |
|---|---|
| `spelling` | Misspellings and typos |
| `grammar` | Grammar and conjugation errors |
| `punctuation` | Punctuation and spacing |
| `style` | Word choice and phrasing |
| `register` | Politeness and formality (Du/Sie, keigo, …) |

`corrected_text` is always the full corrected text, ready to copy.

### Errors

| Status | Meaning |
|---|---|
| `422` | Validation error: empty text, text over 2000 characters, or an unknown `speech_register`. The body is FastAPI's standard validation detail. |
| `503` | The proofreading agent is not configured (`LLM_URL`/`LLM_MODEL_NAME` missing) or the LLM is unreachable. The `detail` field says which. |

## `GET /api/health`

Returns `{"status": "ok"}` when the service is up. It does not check the LLM
connection.
