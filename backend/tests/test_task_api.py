from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import UUID

import httpx
import pytest
from fastapi import FastAPI
from langgraph.checkpoint.memory import InMemorySaver

from deeptrace.api.app import create_app
from deeptrace.core.settings import Settings
from deeptrace.domain.models import TaskStatus
from deeptrace.graph.workflow import build_research_graph
from deeptrace.providers.base import SearchProvider, SearchQuery, SearchResult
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


@asynccontextmanager
async def api_client(
    *, search: SearchProvider | None = None
) -> AsyncIterator[tuple[httpx.AsyncClient, ResearchTaskRunner]]:
    repository = InMemoryTaskRepository()
    await repository.setup()
    graph = build_research_graph(
        llm=DemoLLMProvider(),
        search=search or DemoSearchProvider(),
        checkpointer=InMemorySaver(),
    )
    runner = ResearchTaskRunner(graph=graph, repository=repository)
    app: FastAPI = create_app(Settings(environment="test"), task_runner=runner)
    transport = httpx.ASGITransport(app=app)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=transport, base_url="http://test") as client,
    ):
        yield client, runner


@pytest.mark.asyncio
async def test_auto_task_runs_to_completion_and_can_be_listed() -> None:
    async with api_client() as (client, runner):
        created = await client.post("/api/v1/research-tasks", json={"question": QUESTION})
        assert created.status_code == 202
        task_id = UUID(created.json()["id"])

        await runner.wait(task_id)
        detail = await client.get(f"/api/v1/research-tasks/{task_id}")
        listing = await client.get("/api/v1/research-tasks")
        evidence = await client.get(
            f"/api/v1/research-tasks/{task_id}/evidence",
            params={"subquestion_id": "sq-foundations"},
        )
        report = await client.get(f"/api/v1/research-tasks/{task_id}/report")
        quality = await client.get(f"/api/v1/research-tasks/{task_id}/quality")

    assert detail.status_code == 200
    assert detail.json()["task"]["status"] == TaskStatus.COMPLETED
    assert detail.json()["report"]["markdown"].startswith("# DeepTrace")
    assert detail.json()["quality"]["total_score"] == 100
    assert listing.status_code == 200
    assert [item["id"] for item in listing.json()] == [str(task_id)]
    assert evidence.status_code == 200
    assert len(evidence.json()) == 2
    assert report.json()["markdown"].startswith("# DeepTrace")
    assert quality.json()["total_score"] == 100


@pytest.mark.asyncio
async def test_review_task_waits_for_approval_then_resumes() -> None:
    async with api_client() as (client, runner):
        created = await client.post(
            "/api/v1/research-tasks",
            json={"question": QUESTION, "mode": "REVIEW_PLAN"},
        )
        task_id = UUID(created.json()["id"])
        waiting = await runner.wait_for_status(task_id, TaskStatus.WAITING_APPROVAL)

        approval = await client.post(
            f"/api/v1/research-tasks/{task_id}/approve",
            json={"approved": True},
        )
        completed = await runner.wait(task_id)

    assert waiting["plan"] is not None
    assert approval.status_code == 202
    assert completed["task"]["status"] == TaskStatus.COMPLETED


@pytest.mark.asyncio
async def test_waiting_task_can_be_cancelled_but_terminal_task_cannot() -> None:
    async with api_client() as (client, runner):
        created = await client.post(
            "/api/v1/research-tasks",
            json={"question": QUESTION, "mode": "REVIEW_PLAN"},
        )
        task_id = UUID(created.json()["id"])
        await runner.wait_for_status(task_id, TaskStatus.WAITING_APPROVAL)

        cancelled = await client.post(f"/api/v1/research-tasks/{task_id}/cancel")
        conflict = await client.post(f"/api/v1/research-tasks/{task_id}/cancel")

    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == TaskStatus.CANCELLED
    assert conflict.status_code == 409


@pytest.mark.asyncio
async def test_running_task_can_be_paused_and_resumed_from_checkpoint() -> None:
    search = BlockingSearchProvider()
    async with api_client(search=search) as (client, runner):
        created = await client.post("/api/v1/research-tasks", json={"question": QUESTION})
        task_id = UUID(created.json()["id"])
        await asyncio.wait_for(search.started.wait(), timeout=2)

        paused = await client.post(f"/api/v1/research-tasks/{task_id}/pause")
        search.release.set()
        resumed = await client.post(f"/api/v1/research-tasks/{task_id}/resume")
        completed = await runner.wait(task_id)
        history = await client.get(f"/api/v1/research-tasks/{task_id}/events/history")

    event_types = [event["type"] for event in history.json()]
    assert paused.status_code == 200
    assert paused.json()["status"] == TaskStatus.PAUSED
    assert resumed.status_code == 202
    assert completed["task"]["status"] == TaskStatus.COMPLETED
    assert "TASK_PAUSED" in event_types
    assert "TASK_RESUMED" in event_types


@pytest.mark.asyncio
async def test_event_history_and_sse_are_ordered_and_replayable() -> None:
    async with api_client() as (client, runner):
        created = await client.post("/api/v1/research-tasks", json={"question": QUESTION})
        task_id = UUID(created.json()["id"])
        await runner.wait(task_id)

        history = await client.get(f"/api/v1/research-tasks/{task_id}/events/history")
        replay = await client.get(
            f"/api/v1/research-tasks/{task_id}/events",
            headers={"Last-Event-ID": "1"},
        )

    events = history.json()
    sequences = [event["sequence"] for event in events]
    assert history.status_code == 200
    assert sequences == list(range(1, len(events) + 1))
    assert replay.status_code == 200
    assert "event: TASK_CREATED" not in replay.text
    assert "event: TASK_COMPLETED" in replay.text
    assert replay.headers["content-type"].startswith("text/event-stream")
