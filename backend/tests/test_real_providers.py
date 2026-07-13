from __future__ import annotations

import json
from typing import Any
from uuid import uuid4

import httpx
import pytest
from pydantic import SecretStr

from deeptrace.domain.models import StrictModel
from deeptrace.providers.base import LLMCall, ProviderError, SearchQuery
from deeptrace.providers.deepseek import DeepSeekLLMProvider
from deeptrace.providers.http import JsonHttpClient, RetryPolicy
from deeptrace.providers.tavily import TavilySearchProvider


class Answer(StrictModel):
    answer: str


def completion(content: str) -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "choices": [
                {
                    "finish_reason": "stop",
                    "message": {"role": "assistant", "content": content},
                }
            ]
        },
    )


@pytest.mark.asyncio
async def test_deepseek_requests_json_output_and_validates_response() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        payload = json.loads(request.content)
        assert payload["model"] == "deepseek-v4-flash"
        assert payload["response_format"] == {"type": "json_object"}
        assert payload["thinking"] == {"type": "disabled"}
        assert request.headers["authorization"] == "Bearer test-secret"
        return completion('{"answer":"grounded"}')

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        provider = DeepSeekLLMProvider(
            api_key=SecretStr("test-secret"),
            base_url="https://api.deepseek.com",
            model="deepseek-v4-flash",
            http=JsonHttpClient(client, provider_name="deepseek"),
        )
        result = await provider.generate_structured(
            LLMCall(operation="create_plan", payload={"question": "test"}),
            Answer,
        )

    assert result == Answer(answer="grounded")
    assert len(requests) == 1
    assert b"test-secret" not in requests[0].content


@pytest.mark.asyncio
async def test_deepseek_repairs_invalid_structured_output_once() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        payload: dict[str, Any] = json.loads(request.content)
        if calls == 1:
            return completion('{"wrong":"field"}')
        user_payload = json.loads(payload["messages"][1]["content"])
        assert "repair" in user_payload
        return completion('{"answer":"repaired"}')

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        provider = DeepSeekLLMProvider(
            api_key=SecretStr("test-secret"),
            base_url="https://api.deepseek.com",
            model="deepseek-v4-flash",
            http=JsonHttpClient(client, provider_name="deepseek"),
        )
        result = await provider.generate_structured(
            LLMCall(operation="create_plan", payload={"question": "test"}),
            Answer,
        )

    assert result.answer == "repaired"
    assert calls == 2


@pytest.mark.asyncio
async def test_tavily_respects_retry_after_and_limits_content() -> None:
    calls = 0
    delays: list[float] = []

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(429, headers={"retry-after": "0.25"}, json={"error": "slow"})
        payload = json.loads(request.content)
        assert payload["search_depth"] == "basic"
        assert payload["include_raw_content"] is False
        return httpx.Response(
            200,
            json={
                "request_id": "request-safe-id",
                "response_time": 0.4,
                "results": [
                    {
                        "title": "Official source",
                        "url": "https://example.gov/research",
                        "content": "A   sufficiently long evidence excerpt.",
                        "score": 0.92,
                        "published_date": "2026-07-13",
                    }
                ],
            },
        )

    async def sleeper(delay: float) -> None:
        delays.append(delay)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        provider = TavilySearchProvider(
            api_key=SecretStr("tavily-secret"),
            base_url="https://api.tavily.com",
            search_depth="basic",
            max_excerpt_chars=20,
            http=JsonHttpClient(
                client,
                provider_name="tavily",
                retry_policy=RetryPolicy(max_attempts=3),
                sleeper=sleeper,
            ),
        )
        results = await provider.search(
            SearchQuery(
                task_id=uuid4(),
                subquestion_id="sq-provider",
                query="official provider documentation",
                max_results=3,
            )
        )

    assert calls == 2
    assert delays == [0.25]
    assert len(results) == 1
    assert results[0].excerpt == "A sufficiently long"
    assert results[0].metadata["request_id"] == "request-safe-id"
    assert results[0].metadata["published_date"] == "2026-07-13"


@pytest.mark.asyncio
async def test_non_retryable_provider_error_never_exposes_secret() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(401, json={"error": "tavily-secret"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        provider = TavilySearchProvider(
            api_key=SecretStr("tavily-secret"),
            base_url="https://api.tavily.com",
            search_depth="basic",
            http=JsonHttpClient(client, provider_name="tavily"),
        )
        with pytest.raises(ProviderError) as captured:
            await provider.search(
                SearchQuery(
                    task_id=uuid4(),
                    subquestion_id="sq-auth",
                    query="authentication behavior",
                )
            )

    assert captured.value.code == "provider_authentication_failed"
    assert captured.value.retryable is False
    assert "tavily-secret" not in str(captured.value)
    assert calls == 1
