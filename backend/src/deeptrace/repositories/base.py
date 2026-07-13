"""Persistence contract for research snapshots and event streams."""

from __future__ import annotations

from typing import Protocol
from uuid import UUID

from deeptrace.graph.contracts import ResearchState


class TaskRepository(Protocol):
    async def setup(self) -> None: ...

    async def save_state(self, state: ResearchState) -> None: ...

    async def get_state(self, task_id: UUID) -> ResearchState | None: ...

    async def list_states(self) -> tuple[ResearchState, ...]: ...

    async def list_events(
        self,
        task_id: UUID,
        *,
        after_sequence: int = 0,
    ) -> tuple[dict[str, object], ...]: ...


TERMINAL_STATUSES = frozenset({"COMPLETED", "PARTIAL", "FAILED", "CANCELLED"})
