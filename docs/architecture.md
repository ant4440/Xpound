# Architecture

Xpound is a Python application with a desktop UI and an HTTP API.

- `desktop/` contains the Flet desktop app, split into MVC folders:
  - `main.py` boots the app and wires dependencies.
  - `models/` contains draft-generation logic (calls the backend service).
  - `views/` contains the Flet UI.
  - `controllers/` coordinates user actions between model and view.
- `backend/` contains the core draft logic and a FastAPI application. The `/api/generate` route validates a summary and delegates draft creation to `app.services.ai`.
- `backend/app/services/ai.py` calls an OpenAI-compatible chat completions API when `AI_API_KEY` is configured, and falls back to a deterministic placeholder draft otherwise.

The desktop UI imports the backend service directly, so it can run as a standalone Python app without starting the HTTP server. The FastAPI route remains available for API use.
