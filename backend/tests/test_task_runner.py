from __future__ import annotations

import asyncio

import pytest
from langgraph.checkpoint.memory import InMemorySaver

from deeptrace.domain.models import ResearchRequest, TaskStatus
from deeptrace.graph.workflow import build_research_graph
from deeptrace.providers.base import SearchQuery, SearchResult
from deeptrace.providers.demo import DemoLLMProvider, DemoSearchProvider
from deeptrace.repositories.memory import InMemoryTaskRepository
from deeptrace.services.task_runner import ResearchTaskRunner

QUESTION = "DeepTrace 如何通过证据链提高深度研究报告的可信度？"


class BlockingSearchProvider:
    name = "blocking-demo-search"

    def __init__(self) -> None:
        self.started = asyncio.Event()
        self.release = asyncio.Event()
        self._delegate = DemoSearchProvider()

    async def search(self, query: SearchQuery) -> tuple[SearchResult, ...]:
        self.started.set()
        await self.release.wait()
        return await self._delegate.search(query)


@pytest.mark.asyncio
async def test_recover_incomplete_resumes_running_checkpoint() -> None:
    repository = InMemoryTaskRepository()
    await repository.setup()
    checkpointer = InMemorySaver()
    search = BlockingSearchProvider()
    first_graph = build_research_graph(
        llm=DemoLLMProvider(),
        search=search,
        checkpointer=checkpointer,
    )
    first_runner = ResearchTaskRunner(graph=first_graph, repository=repository)
    task = await first_runner.create(ResearchRequest(question=QUESTION))
    await asyncio.wait_for(search.started.wait(), timeout=2)
    await first_runner.close()

    search.release.set()
    second_graph = build_research_graph(
        llm=DemoLLMProvider(),
        search=search,
        checkpointer=checkpointer,
    )
    second_runner = ResearchTaskRunner(graph=second_graph, repository=repository)
    recovered = await second_runner.recover_incomplete()
    completed = await second_runner.wait(task.id)
    await second_runner.close()

    assert recovered == (task.id,)
    assert completed["task"]["status"] == TaskStatus.COMPLETED
