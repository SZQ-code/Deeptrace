"""HTTP response models for research tasks."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from deeptrace.domain.models import EventType, ResearchPlan, ResearchTask, RunEvent, TaskStatus
from deeptrace.graph.contracts import ResearchState


class TaskSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID
    question: str
    status: TaskStatus
    progress: float
    mode: str
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_state(cls, state: ResearchState) -> TaskSummary:
        task = ResearchTask.model_validate(state["task"])
        return cls(
            id=task.id,
            question=task.request.question,
            status=task.status,
            progress=task.progress,
            mode=task.request.mode.value,
            created_at=task.created_at,
            updated_at=task.updated_at,
        )


class TaskDetail(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task: ResearchTask
    plan: ResearchPlan | None
    evidence: tuple[dict[str, Any], ...]
    claims: tuple[dict[str, Any], ...]
    claim_evidence: tuple[dict[str, Any], ...]
    report: dict[str, Any] | None
    quality: dict[str, Any] | None
    limitations: tuple[str, ...]
    research_round: int
    search_queries_used: int
    report_revisions: int

    @classmethod
    def from_state(cls, state: ResearchState) -> TaskDetail:
        return cls(
            task=ResearchTask.model_validate(state["task"]),
            plan=ResearchPlan.model_validate(state["plan"]) if state["plan"] else None,
            evidence=state["evidence"],
            claims=state["claims"],
            claim_evidence=state["claim_evidence"],
            report=state["report"],
            quality=state["quality"],
            limitations=state["limitations"],
            research_round=state["research_round"],
            search_queries_used=state["search_queries_used"],
            report_revisions=state["report_revisions"],
        )


class PlanApprovalRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    approved: bool
    plan: dict[str, object] | None = None


class AcceptedResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task_id: UUID
    accepted: bool = True


class EventResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID
    sequence: int
    type: EventType
    actor: str
    summary: str
    data: dict[str, Any]
    created_at: datetime

    @classmethod
    def from_stored(cls, value: dict[str, object]) -> EventResponse:
        event = RunEvent.model_validate(value)
        return cls(
            id=event.id,
            sequence=event.sequence,
            type=event.event_type,
            actor=event.actor,
            summary=event.summary,
            data=event.payload,
            created_at=event.created_at,
        )
