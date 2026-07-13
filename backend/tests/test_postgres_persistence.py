from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from deeptrace.domain.models import ResearchMode, ResearchRequest, TaskStatus
from deeptrace.graph.workflow import build_research_graph
from deeptrace.providers.demo import DemoLLMProvider, DemoSearchProvider
from deeptrace.repositories.postgres import PostgresTaskRepository, create_postgres_pool
from deeptrace.services.task_runner import ResearchTaskRunner

DATABASE_URL = os.getenv("DEEPTRACE_TEST_DATABASE_URL")
pytestmark = [
    pytest.mark.postgres,
    pytest.mark.skipif(not DATABASE_URL, reason="DEEPTRACE_TEST_DATABASE_URL is not set"),
]


@pytest.fixture(scope="module", autouse=True)
def migrate_test_database() -> Iterator[None]:
    if DATABASE_URL is None:
        yield
        return
    monkeypatch = pytest.MonkeyPatch()
    try:
        monkeypatch.setenv("DEEPTRACE_DATABASE_URL", DATABASE_URL)
        backend_root = Path(__file__).resolve().parents[1]
        command.upgrade(Config(backend_root / "alembic.ini"), "head")
        yield
    finally:
        monkeypatch.undo()


@pytest.mark.asyncio
async def test_repository_and_checkpoint_survive_runner_restart() -> None:
    assert DATABASE_URL is not None
    pool = create_postgres_pool(DATABASE_URL)
    await pool.open(wait=True)
    repository = PostgresTaskRepository(pool)
    await repository.setup()

    try:
        async with AsyncPostgresSaver.from_conn_string(DATABASE_URL) as first_saver:
            await first_saver.setup()
            first_graph = build_research_graph(
                llm=DemoLLMProvider(),
                search=DemoSearchProvider(),
                checkpointer=first_saver,
            )
            first_runner = ResearchTaskRunner(graph=first_graph, repository=repository)
            task = await first_runner.create(
                ResearchRequest(
                    question="服务重启后，DeepTrace 如何恢复等待审批的研究任务？",
                    mode=ResearchMode.REVIEW_PLAN,
                )
            )
            await first_runner.wait_for_status(task.id, TaskStatus.WAITING_APPROVAL)
            await first_runner.wait(task.id)
            await first_runner.close()

        persisted = await repository.get_state(task.id)
        assert persisted is not None
        assert persisted["task"]["status"] == TaskStatus.WAITING_APPROVAL

        async with AsyncPostgresSaver.from_conn_string(DATABASE_URL) as second_saver:
            second_graph = build_research_graph(
                llm=DemoLLMProvider(),
                search=DemoSearchProvider(),
                checkpointer=second_saver,
            )
            second_runner = ResearchTaskRunner(graph=second_graph, repository=repository)
            await second_runner.approve(task.id, approved=True)
            completed = await second_runner.wait(task.id)
            await second_runner.close()

        events = await repository.list_events(task.id)
        assert completed["task"]["status"] == TaskStatus.COMPLETED
        assert [event["sequence"] for event in events] == list(range(1, len(events) + 1))
    finally:
        await pool.close()
