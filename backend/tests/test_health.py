import httpx
import pytest
from pydantic import SecretStr

from deeptrace.api.app import create_app
from deeptrace.core.settings import Settings


@pytest.mark.asyncio
async def test_health_reports_fake_providers_ready() -> None:
    app = create_app(Settings(environment="test"))
    transport = httpx.ASGITransport(app=app)

    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "deeptrace-api",
        "version": "0.1.0",
        "environment": "test",
        "llm": {"provider": "fake", "status": "ready"},
        "search": {"provider": "fake", "status": "ready"},
    }


@pytest.mark.asyncio
async def test_health_never_exposes_provider_secrets() -> None:
    settings = Settings(
        environment="test",
        llm_provider="deepseek",
        search_provider="tavily",
        deepseek_api_key=SecretStr("deepseek-secret"),
        tavily_api_key=SecretStr("tavily-secret"),
    )
    app = create_app(settings)
    transport = httpx.ASGITransport(app=app)

    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/api/v1/health")
    response_text = response.text

    assert response.status_code == 200
    assert response.json()["llm"]["status"] == "ready"
    assert response.json()["search"]["status"] == "ready"
    assert "deepseek-secret" not in response_text
    assert "tavily-secret" not in response_text
