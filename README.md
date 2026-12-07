# Xpound

Xpound is a desktop application scaffold for turning a short summary into draft content. The UI is built with React and Vite, the desktop shell uses Tauri, and the API uses FastAPI.

## Requirements

- Node.js 20 or newer
- Python 3.11 or newer
- Rust and the Tauri v2 platform prerequisites

## Run everything at once

`dev.cmd` starts both halves: the API in its own window, then the desktop app in the current one. Set the key once, in a new terminal:

```powershell
setx AI_API_KEY "your-key"
```

Then double-click `dev.cmd` (or run `dev.cmd` from a terminal). Close the "Xpound API" window to stop the backend.

## Run the API

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
uvicorn app.main:app --reload
```

The API is available at `http://127.0.0.1:8000`; its interactive docs are at `/docs`.

## Connect a model provider

The backend calls an OpenAI-compatible chat completions API through `backend/app/services/ai.py`. Set these environment variables before starting the API:

```powershell
$env:AI_API_KEY = "your-key"
```

`AI_BASE_URL` and `AI_MODEL` are optional; they default to Google Gemini's OpenAI-compatible endpoint (`https://generativelanguage.googleapis.com/v1beta/openai`) and its free `gemini-3.5-flash-lite` model. Create a key at <https://aistudio.google.com/apikey>. Point the variables at another OpenAI-compatible provider (for example `https://api.openai.com/v1` with `gpt-4o-mini`) to switch. If the chosen model is temporarily overloaded (HTTP 503) the backend retries once with `gemini-3.5-flash-lite`. Without `AI_API_KEY` the API falls back to the deterministic placeholder draft, so nothing breaks locally.

## Run the desktop UI

```powershell
cd desktop
npm install
npm run tauri dev
```

Set `VITE_API_URL` in `desktop/.env.local` to override the API URL. The current backend service is a deterministic placeholder; connect a model provider in `backend/app/services/ai.py` when ready.