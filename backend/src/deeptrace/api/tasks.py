"""Research task REST endpoints and replayable SSE event stream."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from uuid import UUID

from fastapi import APIRouter, Header, HTTPException, Request, Response, status
from fastapi.responses import StreamingResponse

from deeptrace.api.schemas import (
    AcceptedResponse,
    EventResponse,
    PlanApprovalRequest,
    TaskDetail,
    TaskSummary,
)
from deeptrace.domain.models import (
    EvidenceItem,
    QualityReport,
    Report,
    ResearchRequest,
    ResearchTask,
    SourceType,
)
from deeptrace.repositories.base import TERMINAL_STATUSES
from deeptrace.services.task_runner import (
    InvalidTaskTransitionError,
    ResearchTaskRunner,
    TaskNotFoundError,
)

router = APIRouter(prefix="/research-tasks", tags=["research"])


def get_runner(request: Request) -> ResearchTaskRunner:
    runner = getattr(request.app.state, "task_runner", None)
    if not isinstance(runner, ResearchTaskRunner):
        raise HTTPException(status_code=503, detail="research runtime is not ready")
    return runner


def ensure_providers_ready(request: Request) -> None:
    detail = getattr(request.app.state, "provider_configuration_error", None)
    if isinstance(detail, str) and detail:
        raise HTTPException(status_code=503, detail=detail)


def translate_service_error(error: Exception) -> HTTPException:
    if isinstance(error, TaskNotFoundError):
        return HTTPException(status_code=404, detail="research task not found")
    if isinstance(error, InvalidTaskTransitionError):
        return HTTPException(status_code=409, detail=str(error))
    return HTTPException(status_code=500, detail="research task operation failed")


@router.post("", response_model=TaskSummary, status_code=status.HTTP_202_ACCEPTED)
async def create_task(payload: ResearchRequest, request: Request) -> TaskSummary:
    ensure_providers_ready(request)
    task = await get_runner(request).create(payload)
    state = await get_runner(request).get_state(task.id)
    return TaskSummary.from_state(state)


@router.get("", response_model=tuple[TaskSummary, ...])
async def list_tasks(request: Request) -> tuple[TaskSummary, ...]:
    states = await get_runner(request).list_states()
    return tuple(TaskSummary.from_state(state) for state in states)


@router.get("/{task_id}", response_model=TaskDetail)
async def get_task(task_id: UUID, request: Request) -> TaskDetail:
    try:
        return TaskDetail.from_state(await get_runner(request).get_state(task_id))
    except (TaskNotFoundError, InvalidTaskTransitionError) as error:
        raise translate_service_error(error) from error


@router.get("/{task_id}/evidence", response_model=tuple[EvidenceItem, ...])
async def get_evidence(
    task_id: UUID,
    request: Request,
    subquestion_id: str | None = None,
    source_type: SourceType | None = None,
) -> tuple[EvidenceItem, ...]:
    try:
        state = await get_runner(request).get_state(task_id)
    except TaskNotFoundError as error:
        raise translate_service_error(error) from error
    evidence = tuple(EvidenceItem.model_validate(item) for item in state["evidence"])
    return tuple(
        item
        for item in evidence
        if (subquestion_id is None or item.subquestion_id == subquestion_id)
        and (source_type is None or item.source_type is source_type)
    )


@router.get("/{task_id}/report", response_model=Report)
async def get_report(task_id: UUID, request: Request) -> Report:
    try:
        state = await get_runner(request).get_state(task_id)
    except TaskNotFoundError as error:
        raise translate_service_error(error) from error
    if state["report"] is None:
        raise HTTPException(status_code=404, detail="research report is not available")
    return Report.model_validate(state["report"])


@router.get("/{task_id}/quality", response_model=QualityReport)
async def get_quality(task_id: UUID, request: Request) -> QualityReport:
    try:
        state = await get_runner(request).get_state(task_id)
    except TaskNotFoundError as error:
        raise translate_service_error(error) from error
    if state["quality"] is None:
        raise HTTPException(status_code=404, detail="quality report is not available")
    return QualityReport.model_validate(state["quality"])


@router.post(
    "/{task_id}/approve",
    response_model=AcceptedResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def approve_plan(
    task_id: UUID,
    payload: PlanApprovalRequest,
    request: Request,
) -> AcceptedResponse:
    ensure_providers_ready(request)
    try:
        await get_runner(request).approve(
            task_id,
            approved=payload.approved,
            plan=payload.plan,
        )
    except (TaskNotFoundError, InvalidTaskTransitionError) as error:
        raise translate_service_error(error) from error
    return AcceptedResponse(task_id=task_id)


@router.post("/{task_id}/cancel", response_model=TaskSummary)
async def cancel_task(task_id: UUID, request: Request) -> TaskSummary:
    try:
        await get_runner(request).cancel(task_id)
        return TaskSummary.from_state(await get_runner(request).get_state(task_id))
    except (TaskNotFoundError, InvalidTaskTransitionError) as error:
        raise translate_service_error(error) from error


@router.post("/{task_id}/pause", response_model=TaskSummary)
async def pause_task(task_id: UUID, request: Request) -> TaskSummary:
    try:
        await get_runner(request).pause(task_id)
        return TaskSummary.from_state(await get_runner(request).get_state(task_id))
    except (TaskNotFoundError, InvalidTaskTransitionError) as error:
        raise translate_service_error(error) from error


@router.post(
    "/{task_id}/resume",
    response_model=AcceptedResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def resume_task(task_id: UUID, request: Request) -> AcceptedResponse:
    ensure_providers_ready(request)
    try:
        await get_runner(request).resume(task_id)
    except (TaskNotFoundError, InvalidTaskTransitionError) as error:
        raise translate_service_error(error) from error
    return AcceptedResponse(task_id=task_id)


@router.get("/{task_id}/events/history", response_model=tuple[EventResponse, ...])
async def get_event_history(
    task_id: UUID,
    request: Request,
    after_sequence: int = 0,
) -> tuple[EventResponse, ...]:
    try:
        events = await get_runner(request).list_events(task_id, after_sequence=after_sequence)
        return tuple(EventResponse.from_stored(event) for event in events)
    except TaskNotFoundError as error:
        raise translate_service_error(error) from error


@router.get("/{task_id}/events")
async def stream_events(
    task_id: UUID,
    request: Request,
    last_event_id: int | None = Header(default=None, alias="Last-Event-ID"),
) -> Response:
    runner = get_runner(request)
    try:
        await runner.get_state(task_id)
    except TaskNotFoundError as error:
        raise translate_service_error(error) from error

    async def generate() -> AsyncIterator[str]:
        sequence = last_event_id or 0
        idle_ticks = 0
        while True:
            if await request.is_disconnected():
                return
            events = await runner.list_events(task_id, after_sequence=sequence)
            for stored_event in events:
                event = EventResponse.from_stored(stored_event)
                sequence = event.sequence
                event_data = json.dumps(
                    event.model_dump(mode="json"),
                    ensure_ascii=False,
                    separators=(",", ":"),
                )
                yield (f"id: {sequence}\nevent: {event.type.value}\ndata: {event_data}\n\n")
            state = await runner.get_state(task_id)
            task = ResearchTask.model_validate(state["task"])
            if task.status.value in TERMINAL_STATUSES and not events:
                return
            idle_ticks += 1
            if idle_ticks % 40 == 0:
                yield ": keep-alive\n\n"
            await asyncio.sleep(0.25)

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
