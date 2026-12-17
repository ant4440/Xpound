# Xpound

Xpound is a Python desktop app for turning a short summary into a draft you can share. The interface is built with [Flet](https://flet.dev), and the draft logic lives in a small FastAPI-ready backend package.

## Requirements

- Python 3.11 or newer

## Run the desktop app

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
pip install -r ../desktop/requirements.txt
cd ..
python desktop/main.py
```

## Connect a model provider

The draft generator calls an OpenAI-compatible chat completions API through `backend/app/services/ai.py`. Set these environment variables before starting the app:

```powershell
$env:AI_API_KEY = "your-key"
```

`AI_BASE_URL` and `AI_MODEL` are optional; they default to Google Gemini's OpenAI-compatible endpoint (`https://generativelanguage.googleapis.com/v1beta/openai`) and the `gemini-3.5-flash-lite` model. Create a key at <https://aistudio.google.com/apikey>. Point the variables at another OpenAI-compatible provider (for example `https://api.openai.com/v1` with `gpt-4o-mini`) to switch. If the primary model returns a transient error (429/5xx), the backend retries once with `AI_FALLBACK_MODEL` (default: `gemini-3.5-flash-lite`). Without `AI_API_KEY` the app falls back to a deterministic placeholder draft, so it works offline.

## Reference books

Local reference books live in `backend/reference_books/`. The chat assistant can call the `search_reference_books` tool to find relevant passages when a question needs a book, and draft generation adds matching excerpts to the prompt. Set `REFERENCE_BOOKS_DIR` to use a different folder. Search works offline and needs no extra packages.

## Run the API (optional)

The backend can still be served over HTTP:

```powershell
cd backend
.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload
```

The API is available at `http://127.0.0.1:8000`; its interactive docs are at `/docs`.

## Tests

```powershell
cd backend
.venv\Scripts\Activate.ps1
python -m pytest
```
