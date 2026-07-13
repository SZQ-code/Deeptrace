"""Bounded LangGraph workflow for a DeepTrace research task."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from typing import Any, Literal, cast
from uuid import UUID, uuid4, uuid5

from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from deeptrace.domain.models import (
    Claim,
    ClaimEvidence,
    EventType,
    EvidenceItem,
    QualityReport,
    Report,
    ResearchMode,
    ResearchPlan,
    ResearchRequest,
    ResearchTask,
    RunEvent,
    TaskStatus,
)
from deeptrace.graph.contracts import ReportDraft, ResearchState, VerificationDraft
from deeptrace.providers.base import (
    LLMCall,
    LLMProvider,
    ProviderError,
    SearchProvider,
    SearchQuery,
    SearchResult,
)
from deeptrace.services.citations import append_citation_index
from deeptrace.services.evidence import normalize_search_results
from deeptrace.services.quality import calculate_quality

Clock = Callable[[], datetime]


def _utc_now() -> datetime:
    return datetime.now(UTC)


def create_initial_state(
    request: ResearchRequest,
    *,
    task_id: UUID | None = None,
    clock: Clock = _utc_now,
) -> ResearchState:
    now = clock()
    task = ResearchTask(id=task_id or uuid4(), request=request, created_at=now, updated_at=now)
    event = RunEvent(
        task_id=task.id,
        sequence=1,
        event_type=EventType.TASK_CREATED,
        actor="system",
        summary="Research task created",
        created_at=now,
    )
    return {
        "task": task.model_dump(mode="json"),
        "plan": None,
        "evidence": (),
        "claims": (),
        "claim_evidence": (),
        "report": None,
        "quality": None,
        "events": (event.model_dump(mode="json"),),
        "research_round": 0,
        "search_queries_used": 0,
        "report_revisions": 0,
        "limitations": (),
    }


class ResearchWorkflow:
    def __init__(
        self,
        *,
        llm: LLMProvider,
        search: SearchProvider,
        clock: Clock = _utc_now,
        max_concurrent_searches: int = 4,
    ) -> None:
        self.llm = llm
        self.search = search
        self.clock = clock
        self.max_concurrent_searches = max_concurrent_searches

    def _task(
        self,
        state: ResearchState,
        *,
        status: TaskStatus,
        progress: float,
        completed: bool = False,
    ) -> dict[str, Any]:
        now = self.clock()
        task = ResearchTask.model_validate(state["task"])
        updated = task.model_copy(
            update={
                "status": status,
                "progress": progress,
                "updated_at": now,
                "completed_at": now if completed else None,
            }
        )
        return updated.model_dump(mode="json")

    def _event(
        self,
        state: ResearchState,
        event_type: EventType,
        *,
        actor: str,
        summary: str,
        payload: Mapping[str, Any] | None = None,
        offset: int = 0,
    ) -> dict[str, Any]:
        task = ResearchTask.model_validate(state["task"])
        event = RunEvent(
            task_id=task.id,
            sequence=len(state["events"]) + 1 + offset,
            event_type=event_type,
            actor=actor,
            summary=summary,
            payload=dict(payload or {}),
            created_at=self.clock(),
        )
        return event.model_dump(mode="json")

    async def intake(self, state: ResearchState) -> dict[str, Any]:
        return {"task": self._task(state, status=TaskStatus.RUNNING, progress=0.05)}

    async def planner(self, state: ResearchState) -> dict[str, Any]:
        task = ResearchTask.model_validate(state["task"])
        plan = await self.llm.generate_structured(
            LLMCall(
                operation="create_plan",
                payload={"task_id": str(task.id), **task.request.model_dump(mode="json")},
            ),
            ResearchPlan,
        )
        if plan.task_id != task.id:
            raise ValueError("planner returned a plan for a different task")
        if len(plan.subquestions) > task.request.limits.max_subquestions:
            raise ValueError("planner exceeded the subquestion budget")

        waiting = task.request.mode is ResearchMode.REVIEW_PLAN
        next_status = TaskStatus.WAITING_APPROVAL if waiting else TaskStatus.RUNNING
        event_type = EventType.WAITING_APPROVAL if waiting else EventType.PLAN_CREATED
        event = self._event(
            state,
            event_type,
            actor="planner",
            summary="Research plan is ready for review" if waiting else "Research plan created",
            payload={"plan_version": plan.version, "subquestions": len(plan.subquestions)},
        )
        return {
            "task": self._task(state, status=next_status, progress=0.15),
            "plan": plan.model_dump(mode="json"),
            "events": (*state["events"], event),
        }

    async def approval_gate(self, state: ResearchState) -> dict[str, Any]:
        raw_plan = state["plan"]
        if raw_plan is None:
            raise ValueError("approval gate requires a research plan")
        plan = ResearchPlan.model_validate(raw_plan)
        task = ResearchTask.model_validate(state["task"])

        decision: Mapping[str, Any]
        if task.request.mode is ResearchMode.AUTO:
            decision = {"approved": True}
        else:
            resumed = interrupt(
                {
                    "type": "research_plan_review",
                    "task_id": str(task.id),
                    "plan": plan.model_dump(mode="json"),
                }
            )
            if not isinstance(resumed, Mapping):
                raise ValueError("approval response must be an object")
            decision = cast(Mapping[str, Any], resumed)

        if not bool(decision.get("approved")):
            event = self._event(
                state,
                EventType.TASK_CANCELLED,
                actor="user",
                summary="Research plan rejected",
            )
            return {
                "task": self._task(
                    state,
                    status=TaskStatus.CANCELLED,
                    progress=task.progress,
                    completed=True,
                ),
                "events": (*state["events"], event),
            }

        approved_plan = plan
        edited_plan = decision.get("plan")
        if edited_plan is not None:
            approved_plan = ResearchPlan.model_validate(edited_plan)
            if approved_plan.task_id != task.id:
                raise ValueError("approved plan belongs to a different task")
        approved_plan = approved_plan.model_copy(update={"approved_at": self.clock()})
        event = self._event(
            state,
            EventType.PLAN_APPROVED,
            actor="user" if task.request.mode is ResearchMode.REVIEW_PLAN else "system",
            summary="Research plan approved",
            payload={"plan_version": approved_plan.version},
        )
        return {
            "task": self._task(state, status=TaskStatus.RUNNING, progress=0.2),
            "plan": approved_plan.model_dump(mode="json"),
            "events": (*state["events"], event),
        }

    def route_after_approval(self, state: ResearchState) -> Literal["research", "end"]:
        task = ResearchTask.model_validate(state["task"])
        return "end" if task.status is TaskStatus.CANCELLED else "research"

    async def researcher(self, state: ResearchState) -> dict[str, Any]:
        raw_plan = state["plan"]
        if raw_plan is None:
            raise ValueError("research requires an approved plan")
        plan = ResearchPlan.model_validate(raw_plan)
        task = ResearchTask.model_validate(state["task"])
        existing_evidence = tuple(EvidenceItem.model_validate(item) for item in state["evidence"])

        jobs: list[tuple[str, str]] = []
        for subquestion in plan.subquestions:
            queries = subquestion.suggested_queries or (subquestion.question,)
            jobs.extend((subquestion.id, query) for query in queries)

        remaining = task.request.limits.max_search_queries - state["search_queries_used"]
        selected_jobs = jobs[: max(0, remaining)]
        limitations = list(state["limitations"])
        if len(selected_jobs) < len(jobs):
            limitations.append("search query budget prevented one or more planned searches")

        semaphore = asyncio.Semaphore(self.max_concurrent_searches)

        async def run_search(subquestion_id: str, query: str) -> tuple[SearchResult, ...]:
            async with semaphore:
                return await self.search.search(
                    SearchQuery(
                        task_id=task.id,
                        subquestion_id=subquestion_id,
                        query=query,
                    )
                )

        searches = await asyncio.gather(
            *(run_search(subquestion_id, query) for subquestion_id, query in selected_jobs),
            return_exceptions=True,
        )
        new_evidence = list(existing_evidence)
        failed_searches = 0
        for (subquestion_id, _), results in zip(selected_jobs, searches, strict=True):
            if isinstance(results, BaseException):
                if not isinstance(results, ProviderError):
                    raise results
                failed_searches += 1
                limitations.append(f"search failed for {subquestion_id} ({results.code})")
                continue
            new_evidence.extend(
                normalize_search_results(
                    task_id=task.id,
                    subquestion_id=subquestion_id,
                    results=results,
                    existing=tuple(new_evidence),
                )
            )

        search_event = self._event(
            state,
            EventType.SEARCH_COMPLETED,
            actor="researcher",
            summary=f"Processed {len(selected_jobs)} search queries",
            payload={
                "round": state["research_round"] + 1,
                "failed_queries": failed_searches,
            },
        )
        evidence_event = self._event(
            state,
            EventType.EVIDENCE_ADDED,
            actor="evidence_engine",
            summary=f"Evidence store contains {len(new_evidence)} unique items",
            payload={"new_items": len(new_evidence) - len(state["evidence"])},
            offset=1,
        )
        return {
            "task": self._task(state, status=TaskStatus.RUNNING, progress=0.45),
            "evidence": tuple(item.model_dump(mode="json") for item in new_evidence),
            "events": (*state["events"], search_event, evidence_event),
            "research_round": state["research_round"] + 1,
            "search_queries_used": state["search_queries_used"] + len(selected_jobs),
            "limitations": tuple(dict.fromkeys(limitations)),
        }

    async def verifier(self, state: ResearchState) -> dict[str, Any]:
        task = ResearchTask.model_validate(state["task"])
        evidence = tuple(EvidenceItem.model_validate(item) for item in state["evidence"])
        draft = await self.llm.generate_structured(
            LLMCall(
                operation="verify_claims",
                payload={
                    "question": task.request.question,
                    "evidence": [item.model_dump(mode="json") for item in evidence],
                },
            ),
            VerificationDraft,
        )
        evidence_ids = {item.id for item in evidence}
        claim_by_text: dict[str, Claim] = {}
        for claim_draft in draft.claims:
            claim = Claim(
                id=uuid5(task.id, claim_draft.text),
                task_id=task.id,
                text=claim_draft.text,
                importance=claim_draft.importance,
                verdict=claim_draft.verdict,
                confidence=claim_draft.confidence,
            )
            claim_by_text[claim_draft.text] = claim

        links: list[ClaimEvidence] = []
        for link_draft in draft.links:
            linked_claim = claim_by_text.get(link_draft.claim_text)
            if linked_claim is None:
                raise ValueError("verification link references an unknown claim")
            if link_draft.evidence_id not in evidence_ids:
                raise ValueError("verification link references unknown evidence")
            links.append(
                ClaimEvidence(
                    claim_id=linked_claim.id,
                    evidence_id=link_draft.evidence_id,
                    relation=link_draft.relation,
                    rationale=link_draft.rationale,
                )
            )

        event = self._event(
            state,
            EventType.CLAIMS_VERIFIED,
            actor="verifier",
            summary=f"Verified {len(claim_by_text)} claims",
            payload={
                "insufficient": sum(
                    claim.verdict.value == "INSUFFICIENT" for claim in claim_by_text.values()
                )
            },
        )
        return {
            "task": self._task(state, status=TaskStatus.RUNNING, progress=0.6),
            "claims": tuple(item.model_dump(mode="json") for item in claim_by_text.values()),
            "claim_evidence": tuple(item.model_dump(mode="json") for item in links),
            "events": (*state["events"], event),
        }

    def route_after_verifier(self, state: ResearchState) -> Literal["research", "writer"]:
        claims = tuple(Claim.model_validate(item) for item in state["claims"])
        task = ResearchTask.model_validate(state["task"])
        has_insufficient = any(claim.verdict.value == "INSUFFICIENT" for claim in claims)
        limits = task.request.limits
        has_round_budget = state["research_round"] <= limits.max_research_rounds
        has_search_budget = state["search_queries_used"] < limits.max_search_queries
        if has_insufficient and has_round_budget and has_search_budget:
            return "research"
        return "writer"

    async def writer(self, state: ResearchState) -> dict[str, Any]:
        task = ResearchTask.model_validate(state["task"])
        claims = tuple(Claim.model_validate(item) for item in state["claims"])
        links = tuple(ClaimEvidence.model_validate(item) for item in state["claim_evidence"])
        evidence = tuple(EvidenceItem.model_validate(item) for item in state["evidence"])
        previous_report = Report.model_validate(state["report"]) if state["report"] else None
        previous_quality = (
            QualityReport.model_validate(state["quality"]) if state["quality"] else None
        )
        draft = await self.llm.generate_structured(
            LLMCall(
                operation="write_report",
                payload={
                    "question": task.request.question,
                    "claims": [item.model_dump(mode="json") for item in claims],
                    "links": [item.model_dump(mode="json") for item in links],
                    "evidence": [item.model_dump(mode="json") for item in evidence],
                    "limitations": list(state["limitations"]),
                    "audit_issues": list(previous_quality.issues) if previous_quality else [],
                    "previous_report": (
                        previous_report.model_dump(mode="json") if previous_report else None
                    ),
                },
            ),
            ReportDraft,
        )
        version = previous_report.version + 1 if previous_report else 1
        markdown = append_citation_index(
            draft.markdown,
            cited_evidence_ids=draft.cited_evidence_ids,
            evidence=evidence,
        )
        report = Report(
            task_id=task.id,
            markdown=markdown,
            cited_claim_ids=draft.cited_claim_ids,
            cited_evidence_ids=draft.cited_evidence_ids,
            version=version,
            created_at=self.clock(),
        )
        revision_count = state["report_revisions"] + (1 if previous_report else 0)
        event = self._event(
            state,
            EventType.REPORT_DRAFTED,
            actor="writer",
            summary=f"Report version {version} drafted",
            payload={"version": version},
        )
        return {
            "task": self._task(state, status=TaskStatus.RUNNING, progress=0.8),
            "report": report.model_dump(mode="json"),
            "report_revisions": revision_count,
            "events": (*state["events"], event),
        }

    async def auditor(self, state: ResearchState) -> dict[str, Any]:
        raw_report = state["report"]
        if raw_report is None:
            raise ValueError("auditor requires a report")
        task = ResearchTask.model_validate(state["task"])
        report = Report.model_validate(raw_report)
        claims = tuple(Claim.model_validate(item) for item in state["claims"])
        links = tuple(ClaimEvidence.model_validate(item) for item in state["claim_evidence"])
        evidence = tuple(EvidenceItem.model_validate(item) for item in state["evidence"])
        quality = calculate_quality(
            task_id=task.id,
            claims=claims,
            links=links,
            evidence=evidence,
            report=report,
        )
        event = self._event(
            state,
            EventType.QUALITY_EVALUATED,
            actor="auditor",
            summary=f"Report quality score is {quality.total_score}",
            payload={"score": quality.total_score, "issues": list(quality.issues)},
        )
        return {
            "task": self._task(state, status=TaskStatus.RUNNING, progress=0.9),
            "quality": quality.model_dump(mode="json"),
            "events": (*state["events"], event),
        }

    def route_after_auditor(self, state: ResearchState) -> Literal["writer", "finalize"]:
        raw_quality = state["quality"]
        if raw_quality is None:
            raise ValueError("quality result is missing")
        quality = QualityReport.model_validate(raw_quality)
        task = ResearchTask.model_validate(state["task"])
        if (
            quality.total_score < 80
            and state["report_revisions"] < task.request.limits.max_report_revisions
        ):
            return "writer"
        return "finalize"

    async def finalize(self, state: ResearchState) -> dict[str, Any]:
        raw_quality = state["quality"]
        if raw_quality is None:
            raise ValueError("finalize requires a quality result")
        quality = QualityReport.model_validate(raw_quality)
        complete = quality.total_score >= 80 and quality.task_completeness == 1
        status = TaskStatus.COMPLETED if complete else TaskStatus.PARTIAL
        event_type = EventType.TASK_COMPLETED if complete else EventType.TASK_PARTIAL
        event = self._event(
            state,
            event_type,
            actor="system",
            summary="Research task completed" if complete else "Research task partially completed",
            payload={"quality_score": quality.total_score},
        )
        return {
            "task": self._task(state, status=status, progress=1, completed=True),
            "events": (*state["events"], event),
        }


def build_research_graph(
    *,
    llm: LLMProvider,
    search: SearchProvider,
    checkpointer: Any | None = None,
    clock: Clock = _utc_now,
    max_concurrent_searches: int = 4,
) -> Any:
    workflow = ResearchWorkflow(
        llm=llm,
        search=search,
        clock=clock,
        max_concurrent_searches=max_concurrent_searches,
    )
    builder = StateGraph(ResearchState)
    builder.add_node("intake", workflow.intake)
    builder.add_node("planner", workflow.planner)
    builder.add_node("approval_gate", workflow.approval_gate)
    builder.add_node("research", workflow.researcher)
    builder.add_node("verifier", workflow.verifier)
    builder.add_node("writer", workflow.writer)
    builder.add_node("auditor", workflow.auditor)
    builder.add_node("finalize", workflow.finalize)

    builder.add_edge(START, "intake")
    builder.add_edge("intake", "planner")
    builder.add_edge("planner", "approval_gate")
    builder.add_conditional_edges(
        "approval_gate",
        workflow.route_after_approval,
        {"research": "research", "end": END},
    )
    builder.add_edge("research", "verifier")
    builder.add_conditional_edges(
        "verifier",
        workflow.route_after_verifier,
        {"research": "research", "writer": "writer"},
    )
    builder.add_edge("writer", "auditor")
    builder.add_conditional_edges(
        "auditor",
        workflow.route_after_auditor,
        {"writer": "writer", "finalize": "finalize"},
    )
    builder.add_edge("finalize", END)
    return builder.compile(checkpointer=checkpointer)
