"""In-memory repository used by tests and the no-database development path."""

from __future__ import annotations

import asyncio
from copy import deepcopy
from uuid import UUID

from deeptrace.graph.contracts import ResearchState


class InMemoryTaskRepository:
    def __init__(self) -> None:
        self._states: dict[UUID, ResearchState] = {}
        self._lock = asyncio.Lock()

    async def setup(self) -> None:
        return None

    async def save_state(self, state: ResearchState) -> None:
        task_id = UUID(str(state["task"]["id"]))
        async with self._lock:
            self._states[task_id] = deepcopy(state)

    async def get_state(self, task_id: UUID) -> ResearchState | None:
        async with self._lock:
            state = self._states.get(task_id)
            return deepcopy(state) if state is not None else None

    async def list_states(self) -> tuple[ResearchState, ...]:
        async with self._lock:
            states = sorted(
                self._states.values(),
                key=lambda state: str(state["task"]["created_at"]),
                reverse=True,
            )
            return tuple(deepcopy(state) for state in states)

    async def list_events(
        self,
        task_id: UUID,
        *,
        after_sequence: int = 0,
    ) -> tuple[dict[str, object], ...]:
        state = await self.get_state(task_id)
        if state is None:
            return ()
        return tuple(
            deepcopy(event) for event in state["events"] if int(event["sequence"]) > after_sequence
        )
