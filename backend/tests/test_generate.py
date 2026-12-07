import httpx
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_generate_returns_a_draft(monkeypatch) -> None:
    monkeypatch.delenv("AI_API_KEY", raising=False)

    response = client.post("/api/generate", json={"summary": "A neighborhood book swap"})

    assert response.status_code == 200
    assert response.json() == {"content": "A thought worth sharing: A neighborhood book swap"}


def test_generate_rejects_an_empty_summary() -> None:
    response = client.post("/api/generate", json={"summary": " "})

    assert response.status_code == 422


def test_generate_uses_the_configured_provider(monkeypatch) -> None:
    monkeypatch.setenv("AI_API_KEY", "test-key")
    captured: dict[str, object] = {}

    def fake_post(url: str, **kwargs: object) -> httpx.Response:
        captured["url"] = url
        captured["json"] = kwargs["json"]
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "  A polished draft.  "}}]},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr("app.services.ai.httpx.post", fake_post)

    response = client.post("/api/generate", json={"summary": "A neighborhood book swap"})

    assert response.status_code == 200
    assert response.json() == {"content": "A polished draft."}
    assert str(captured["url"]).endswith("/chat/completions")
    payload = captured["json"]
    assert isinstance(payload, dict)
    assert payload["messages"][-1] == {"role": "user", "content": "A neighborhood book swap"}


def test_generate_reports_a_provider_failure(monkeypatch) -> None:
    monkeypatch.setenv("AI_API_KEY", "test-key")

    def failing_post(url: str, **kwargs: object) -> httpx.Response:
        raise httpx.ConnectError("provider unreachable")

    monkeypatch.setattr("app.services.ai.httpx.post", failing_post)

    response = client.post("/api/generate", json={"summary": "A neighborhood book swap"})

    assert response.status_code == 502
    assert response.json()["detail"] == "The draft service is unavailable. Please try again."

def test_generate_falls_back_when_the_model_is_overloaded(monkeypatch) -> None:
    monkeypatch.setenv("AI_API_KEY", "test-key")
    monkeypatch.setenv("AI_MODEL", "gemini-3.8-flash")
    tried: list[str] = []

    def fake_post(url: str, **kwargs: object) -> httpx.Response:
        model = kwargs["json"]["model"]
        tried.append(model)
        if model == "gemini-3.8-flash":
            return httpx.Response(
                503,
                json={"error": {"code": 503, "status": "UNAVAILABLE"}},
                request=httpx.Request("POST", url),
            )
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "  A fallback draft.  "}}]},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr("app.services.ai.httpx.post", fake_post)

    response = client.post("/api/generate", json={"summary": "A neighborhood book swap"})

    assert response.status_code == 200
    assert response.json() == {"content": "A fallback draft."}
    assert tried == ["gemini-3.8-flash", "gemini-3.5-flash-lite"]


def test_generate_does_not_retry_other_failures(monkeypatch) -> None:
    monkeypatch.setenv("AI_API_KEY", "test-key")
    monkeypatch.setenv("AI_MODEL", "gemini-3.8-flash")
    tried: list[str] = []

    def fake_post(url: str, **kwargs: object) -> httpx.Response:
        tried.append(kwargs["json"]["model"])
        return httpx.Response(
            401,
            json={"error": {"code": 401, "status": "UNAUTHENTICATED"}},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr("app.services.ai.httpx.post", fake_post)

    response = client.post("/api/generate", json={"summary": "A neighborhood book swap"})

    assert response.status_code == 502
    assert tried == ["gemini-3.8-flash"]
