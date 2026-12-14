from fastapi import FastAPI

from app.api.routes.generate import router as generate_router

app = FastAPI(title="Xpound API", version="0.1.0")
app.include_router(generate_router, prefix="/api")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}