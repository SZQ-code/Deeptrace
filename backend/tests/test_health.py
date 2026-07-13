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


@pytest.mark.asyncio
async def test_missing_real_provider_keys_do_not_block_startup_but_reject_new_tasks() -> None:
    settings = Settings(
        environment="test",
        llm_provider="deepseek",
        search_provider="tavily",
        database_backend="memory",
    )
    app = create_app(settings)
    transport = httpx.ASGITransport(app=app)

    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=transport, base_url="http://test") as client,
    ):
        health = await client.get("/api/v1/health")
        created = await client.post(
            "/api/v1/research-tasks",
            json={"question": "DeepTrace 如何安全处理缺失的 Provider 密钥？"},
        )

    assert health.status_code == 200
    assert health.json()["llm"]["status"] == "missing_credentials"
    assert health.json()["search"]["status"] == "missing_credentials"
    assert created.status_code == 503
    detail = created.json()["detail"]
    assert "DEEPTRACE_DEEPSEEK_API_KEY" in detail
    assert "DEEPTRACE_TAVILY_API_KEY" in detail
