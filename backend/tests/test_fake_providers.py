from uuid import uuid4

import pytest

from deeptrace.domain import ResearchPlan, SubQuestion
from deeptrace.providers import (
    FakeLLMProvider,
    FakeSearchProvider,
    LLMCall,
    ProviderError,
    SearchQuery,
)


@pytest.mark.asyncio
async def test_fake_llm_returns_validated_structured_output() -> None:
    task_id = uuid4()
    provider = FakeLLMProvider(
        {
            "create_plan": [
                {
                    "task_id": task_id,
                    "summary": "比较 Agent 框架的可靠性设计。",
                    "subquestions": [
                        {
                            "id": "sq-checkpoints",
                            "question": "框架是否支持持久化检查点？",
                            "completion_criteria": ["找到官方说明"],
                        }
                    ],
                    "completion_criteria": ["至少覆盖两个独立来源"],
                }
            ]
        }
    )

    response = await provider.generate_structured(
        LLMCall(operation="create_plan", payload={"question": "compare"}),
        ResearchPlan,
    )

    assert response.task_id == task_id
    assert response.subquestions[0] == SubQuestion(
        id="sq-checkpoints",
        question="框架是否支持持久化检查点？",
        completion_criteria=("找到官方说明",),
    )
    assert len(provider.calls) == 1


@pytest.mark.asyncio
async def test_fake_llm_can_inject_retryable_failure() -> None:
    failure = ProviderError(
        "rate limited",
        code="rate_limited",
        retryable=True,
        retry_after_seconds=0.1,
    )
    provider = FakeLLMProvider({"create_plan": [failure]})

    with pytest.raises(ProviderError) as captured:
        await provider.generate_structured(
            LLMCall(operation="create_plan", payload={}),
            ResearchPlan,
        )

    assert captured.value.retryable is True
    assert captured.value.code == "rate_limited"


@pytest.mark.asyncio
async def test_fake_search_is_scripted_and_bounded() -> None:
    query_text = "LangGraph persistence official docs"
    provider = FakeSearchProvider(
        {
            query_text: [
                [
                    {
                        "provider": "fake-search",
                        "query": query_text,
                        "url": "https://example.com/one",
                        "title": "One",
                        "excerpt": "First result",
                        "rank": 1,
                    },
                    {
                        "provider": "fake-search",
                        "query": query_text,
                        "url": "https://example.com/two",
                        "title": "Two",
                        "excerpt": "Second result",
                        "rank": 2,
                    },
                ]
            ]
        }
    )

    results = await provider.search(
        SearchQuery(
            task_id=uuid4(),
            subquestion_id="sq-persistence",
            query=query_text,
            max_results=1,
        )
    )

    assert [result.title for result in results] == ["One"]
    assert provider.call_count_by_query[query_text] == 1
