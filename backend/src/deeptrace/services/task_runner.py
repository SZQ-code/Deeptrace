"""Background execution, resume, cancellation, and snapshot persistence."""

from __future__ import annotations

import asyncio
from contextlib import suppress
from datetime import UTC, datetime
from typing import Any, cast
from uuid import UUID

from langgraph.types import Command

from deeptrace.domain.models import EventType, ResearchRequest, ResearchTask, RunEvent, TaskStatus
from deeptrace.graph.contracts import ResearchState
from deeptrace.graph.workflow import create_initial_state
from deeptrace.repositories.base import TaskRepository


class TaskNotFoundError(LookupError):
    pass


class InvalidTaskTransitionError(RuntimeError):
    pass


class ResearchTaskRunner:
    def __init__(self, *, graph: Any, repository: TaskRepository) -> None:
        self._graph = graph
        self._repository = repository
        self._running: dict[UUID, asyncio.Task[None]] = {}

    async def create(self, request: ResearchRequest) -> ResearchTask:
        state = create_initial_state(request)
        task = ResearchTask.model_validate(state["task"])
        await self._repository.save_state(state)
        self._start(task.id, state)
        return task

    async def get_state(self, task_id: UUID) -> ResearchState:
        state = await self._repository.get_state(task_id)
        if state is None:
            raise TaskNotFoundError(str(task_id))
        return state

    async def list_states(self) -> tuple[ResearchState, ...]:
        return await self._repository.list_states()

    async def list_events(
        self,
        task_id: UUID,
        *,
        after_sequence: int = 0,
    ) -> tuple[dict[str, object], ...]:
        await self.get_state(task_id)
        return await self._repository.list_events(task_id, after_sequence=after_sequence)

    async def approve(
        self,
        task_id: UUID,
        *,
        approved: bool,
        plan: dict[str, object] | None = None,
    ) -> None:
        state = await self.get_state(task_id)
        task = ResearchTask.model_validate(state["task"])
        if task.status is not TaskStatus.WAITING_APPROVAL:
            raise InvalidTaskTransitionError("task is not waiting for plan approval")
        active_run = self._running.get(task_id)
        if active_run is not None and not active_run.done():
            await asyncio.wait_for(asyncio.shield(active_run), timeout=1)
        payload: dict[str, object] = {"approved": approved}
        if plan is not None:
            payload["plan"] = plan
        self._start(task_id, Command(resume=payload))

    async def pause(self, task_id: UUID) -> ResearchTask:
        state = await self.get_state(task_id)
        task = ResearchTask.model_validate(state["task"])
        if task.status is not TaskStatus.RUNNING:
            raise InvalidTaskTransitionError("only a running task can be paused")
        await self._stop_active(task_id)

        state = await self.get_state(task_id)
        task = ResearchTask.model_validate(state["task"])
        if task.status is not TaskStatus.RUNNING:
            raise InvalidTaskTransitionError("task finished before it could be paused")
        now = datetime.now(UTC)
        paused = task.model_copy(update={"status": TaskStatus.PAUSED, "updated_at": now})
        event = RunEvent(
            task_id=task_id,
            sequence=len(state["events"]) + 1,
            event_type=EventType.TASK_PAUSED,
            actor="user",
            summary="Research task paused",
            created_at=now,
        )
        state["task"] = paused.model_dump(mode="json")
        state["events"] = (*state["events"], event.model_dump(mode="json"))
        await self._graph.aupdate_state(
            self._config(task_id),
            {"task": state["task"], "events": state["events"]},
        )
        await self._repository.save_state(state)
        return paused

    async def resume(self, task_id: UUID) -> None:
        state = await self.get_state(task_id)
        task = ResearchTask.model_validate(state["task"])
        if task.status is not TaskStatus.PAUSED:
            raise InvalidTaskTransitionError("only a paused task can be resumed")
        now = datetime.now(UTC)
        resumed = task.model_copy(update={"status": TaskStatus.RUNNING, "updated_at": now})
        event = RunEvent(
            task_id=task_id,
            sequence=len(state["events"]) + 1,
            event_type=EventType.TASK_RESUMED,
            actor="user",
            summary="Research task resumed",
            created_at=now,
        )
        state["task"] = resumed.model_dump(mode="json")
        state["events"] = (*state["events"], event.model_dump(mode="json"))
        await self._graph.aupdate_state(
            self._config(task_id),
            {"task": state["task"], "events": state["events"]},
        )
        await self._repository.save_state(state)
        self._start(task_id, None)

    async def recover_incomplete(self) -> tuple[UUID, ...]:
        recovered: list[UUID] = []
        for state in await self._repository.list_states():
            task = ResearchTask.model_validate(state["task"])
            if task.status is TaskStatus.CREATED:
                self._start(task.id, state)
                recovered.append(task.id)
            elif task.status in {TaskStatus.RUNNING, TaskStatus.RETRYING}:
                self._start(task.id, None)
                recovered.append(task.id)
        return tuple(recovered)

    async def cancel(self, task_id: UUID) -> ResearchTask:
        state = await self.get_state(task_id)
        task = ResearchTask.model_validate(state["task"])
        if task.status in {
            TaskStatus.COMPLETED,
            TaskStatus.PARTIAL,
            TaskStatus.FAILED,
            TaskStatus.CANCELLED,
        }:
            raise InvalidTaskTransitionError("terminal task cannot be cancelled")
        running = self._running.get(task_id)
        if running is not None and not running.done():
            await self._stop_active(task_id)
        now = datetime.now(UTC)
        cancelled = task.model_copy(
            update={
                "status": TaskStatus.CANCELLED,
                "updated_at": now,
                "completed_at": now,
            }
        )
        event = RunEvent(
            task_id=task_id,
            sequence=len(state["events"]) + 1,
            event_type=EventType.TASK_CANCELLED,
            actor="user",
            summary="Research task cancelled",
        )
        state["task"] = cancelled.model_dump(mode="json")
        state["events"] = (*state["events"], event.model_dump(mode="json"))
        await self._repository.save_state(state)
        return cancelled

    async def wait(self, task_id: UUID, *, timeout: float = 5) -> ResearchState:
        running = self._running.get(task_id)
        if running is not None:
            await asyncio.wait_for(asyncio.shield(running), timeout=timeout)
        return await self.get_state(task_id)

    async def wait_for_status(
        self,
        task_id: UUID,
        status: TaskStatus,
        *,
        timeout: float = 5,
    ) -> ResearchState:
        deadline = asyncio.get_running_loop().time() + timeout
        while asyncio.get_running_loop().time() < deadline:
            state = await self.get_state(task_id)
            task = ResearchTask.model_validate(state["task"])
            if task.status is status:
                return state
            await asyncio.sleep(0.01)
        raise TimeoutError(f"task {task_id} did not reach {status}")

    async def close(self) -> None:
        running = [task for task in self._running.values() if not task.done()]
        for task in running:
            task.cancel()
        for task in running:
            with suppress(asyncio.CancelledError):
                await task

    def _start(self, task_id: UUID, graph_input: object) -> None:
        running = self._running.get(task_id)
        if running is not None and not running.done():
            raise InvalidTaskTransitionError("task already has an active run")
        task = asyncio.create_task(self._run(task_id, graph_input))
        self._running[task_id] = task

    async def _stop_active(self, task_id: UUID) -> None:
        running = self._running.get(task_id)
        if running is None or running.done():
            return
        running.cancel()
        with suppress(asyncio.CancelledError):
            await running

    @staticmethod
    def _config(task_id: UUID) -> dict[str, dict[str, str]]:
        return {"configurable": {"thread_id": str(task_id)}}

    async def _run(self, task_id: UUID, graph_input: object) -> None:
        config = self._config(task_id)
        try:
            async for snapshot in self._graph.astream(
                graph_input,
                config=config,
                stream_mode="values",
            ):
                if isinstance(snapshot, dict) and "task" in snapshot:
                    domain_snapshot = {key: snapshot[key] for key in ResearchState.__annotations__}
                    await self._repository.save_state(cast(ResearchState, domain_snapshot))
        except asyncio.CancelledError:
            raise
        except Exception as error:
            state = await self.get_state(task_id)
            task = ResearchTask.model_validate(state["task"])
            if task.status not in {
                TaskStatus.COMPLETED,
                TaskStatus.PARTIAL,
                TaskStatus.CANCELLED,
                TaskStatus.FAILED,
            }:
                now = datetime.now(UTC)
                failed = task.model_copy(
                    update={
                        "status": TaskStatus.FAILED,
                        "updated_at": now,
                        "completed_at": now,
                        "failure_code": type(error).__name__[:100],
                        "failure_message": str(error)[:2_000] or "research task failed",
                    }
                )
                event = RunEvent(
                    task_id=task_id,
                    sequence=len(state["events"]) + 1,
                    event_type=EventType.TASK_FAILED,
                    actor="system",
                    summary="Research task failed",
                    payload={"code": failed.failure_code},
                    created_at=now,
                )
                state["task"] = failed.model_dump(mode="json")
                state["events"] = (*state["events"], event.model_dump(mode="json"))
                await self._repository.save_state(state)
        finally:
            current = asyncio.current_task()
            if self._running.get(task_id) is current:
                self._running.pop(task_id, None)
