"""Draft generation for the /api/generate route.

Set ``AI_API_KEY`` to call an OpenAI-compatible chat completions endpoint.
Without a key the service returns a deterministic placeholder so the app stays
runnable offline. When the configured model is temporarily unavailable, the
request is retried once with ``AI_FALLBACK_MODEL`` (or the default fallback).
"""

import os

import httpx

DEFAULT_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai"
DEFAULT_MODEL = "gemini-3.5-flash-lite"
DEFAULT_FALLBACK_MODEL = "gemini-3.5-flash-lite"
REQUEST_TIMEOUT_SECONDS = 30.0
RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}

SYSTEM_PROMPT = (
    "You are a careful editor for a writing app called Xpound. "
    "Turn the user's rough summary into a draft they can share. "
    "Preserve their intent and any concrete details, keep their voice, and do "
    "not invent facts. Reply with plain text only: two to four sentences in a "
    "single paragraph, no markdown, no headings, no preamble."
    "If possible, refer to portuguese textbooks with their actual pages."
)


class AIServiceError(RuntimeError):
    """The configured provider did not return a usable draft."""


def _configured_fallback_model() -> str:
    return os.environ.get("AI_FALLBACK_MODEL", DEFAULT_FALLBACK_MODEL).strip() or DEFAULT_FALLBACK_MODEL


def _model_chain(primary: str) -> list[str]:
    """Try ``primary`` first, then the fallback unless it is the same model."""
    models = [primary]
    fallback = _configured_fallback_model()
    if fallback not in models:
        models.append(fallback)
    return models


def _request_draft(base_url: str, api_key: str, model: str, summary: str) -> str:
    response = httpx.post(
        f"{base_url}/chat/completions",
        headers={"Authorization": f"Bearer {api_key}"},
        json={
            "model": model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": summary},
            ],
            "temperature": 0.7,
        },
        timeout=REQUEST_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    content = response.json()["choices"][0]["message"]["content"]
    return (content or "").strip()


def create_draft(summary: str) -> str:
    """Return an edited draft for ``summary``."""
    summary = summary.strip()
    api_key = os.environ.get("AI_API_KEY", "").strip()
    if not api_key:
        return f"A thought worth sharing: {summary}"

    base_url = os.environ.get("AI_BASE_URL", DEFAULT_BASE_URL).rstrip("/")
    primary_model = os.environ.get("AI_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL

    last_error: Exception | None = None
    for model in _model_chain(primary_model):
        try:
            draft = _request_draft(base_url, api_key, model, summary)
        except httpx.HTTPStatusError as exc:
            status_code = exc.response.status_code
            if status_code in RETRYABLE_STATUS_CODES:
                last_error = exc
                continue
            raise AIServiceError(f"The model provider rejected the request (HTTP {status_code})") from exc
        except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as exc:
            raise AIServiceError("The model provider request failed") from exc

        if draft:
            return draft
        raise AIServiceError("The model provider returned an empty draft")

    raise AIServiceError("Every configured model is unavailable") from last_error
