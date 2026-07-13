"""Strict domain contracts shared by the graph, API, providers, and tests."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, model_validator


def utc_now() -> datetime:
    return datetime.now(UTC)


class StrictModel(BaseModel):
    """Immutable model that rejects unknown fields at system boundaries."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class ResearchMode(StrEnum):
    AUTO = "AUTO"
    REVIEW_PLAN = "REVIEW_PLAN"


class TaskStatus(StrEnum):
    CREATED = "CREATED"
    RUNNING = "RUNNING"
    WAITING_APPROVAL = "WAITING_APPROVAL"
    RETRYING = "RETRYING"
    PAUSED = "PAUSED"
    COMPLETED = "COMPLETED"
    PARTIAL = "PARTIAL"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class ClaimVerdict(StrEnum):
    SUPPORTED = "SUPPORTED"
    DISPUTED = "DISPUTED"
    INSUFFICIENT = "INSUFFICIENT"


class EvidenceRelation(StrEnum):
    SUPPORTS = "SUPPORTS"
    CONTRADICTS = "CONTRADICTS"
    CONTEXT = "CONTEXT"


class SourceType(StrEnum):
    OFFICIAL = "OFFICIAL"
    ACADEMIC = "ACADEMIC"
    NEWS = "NEWS"
    INDUSTRY = "INDUSTRY"
    COMMUNITY = "COMMUNITY"
    OTHER = "OTHER"


class EventType(StrEnum):
    TASK_CREATED = "TASK_CREATED"
    PLAN_CREATED = "PLAN_CREATED"
    WAITING_APPROVAL = "WAITING_APPROVAL"
    PLAN_APPROVED = "PLAN_APPROVED"
    RESEARCH_STARTED = "RESEARCH_STARTED"
    SEARCH_COMPLETED = "SEARCH_COMPLETED"
    EVIDENCE_ADDED = "EVIDENCE_ADDED"
    CLAIMS_VERIFIED = "CLAIMS_VERIFIED"
    REPORT_DRAFTED = "REPORT_DRAFTED"
    QUALITY_EVALUATED = "QUALITY_EVALUATED"
    TASK_PAUSED = "TASK_PAUSED"
    TASK_RESUMED = "TASK_RESUMED"
    TASK_COMPLETED = "TASK_COMPLETED"
    TASK_PARTIAL = "TASK_PARTIAL"
    TASK_FAILED = "TASK_FAILED"
    TASK_CANCELLED = "TASK_CANCELLED"


class BudgetLimits(StrictModel):
    max_subquestions: int = Field(default=6, ge=1, le=12)
    max_search_queries: int = Field(default=18, ge=1, le=100)
    max_research_rounds: int = Field(default=2, ge=0, le=5)
    max_report_revisions: int = Field(default=1, ge=0, le=3)
    max_runtime_seconds: int = Field(default=600, ge=30, le=3600)
    max_tokens: int = Field(default=120_000, ge=1_000, le=2_000_000)


class ResearchRequest(StrictModel):
    question: str = Field(min_length=10, max_length=2_000)
    language: str = Field(default="zh-CN", min_length=2, max_length=16)
    mode: ResearchMode = ResearchMode.AUTO
    limits: BudgetLimits = Field(default_factory=BudgetLimits)


class SubQuestion(StrictModel):
    id: str = Field(pattern=r"^sq-[a-zA-Z0-9-]+$", min_length=4, max_length=64)
    question: str = Field(min_length=5, max_length=500)
    priority: int = Field(default=3, ge=1, le=5)
    suggested_queries: tuple[str, ...] = Field(default_factory=tuple, max_length=5)
    source_preferences: tuple[SourceType, ...] = Field(default_factory=tuple)
    completion_criteria: tuple[str, ...] = Field(min_length=1, max_length=5)


class ResearchPlan(StrictModel):
    task_id: UUID
    summary: str = Field(min_length=10, max_length=2_000)
    subquestions: tuple[SubQuestion, ...] = Field(min_length=1, max_length=12)
    completion_criteria: tuple[str, ...] = Field(min_length=1, max_length=12)
    version: int = Field(default=1, ge=1)
    approved_at: datetime | None = None

    @model_validator(mode="after")
    def unique_subquestion_ids(self) -> ResearchPlan:
        identifiers = [item.id for item in self.subquestions]
        if len(identifiers) != len(set(identifiers)):
            raise ValueError("subquestion ids must be unique")
        return self


class EvidenceItem(StrictModel):
    id: UUID = Field(default_factory=uuid4)
    task_id: UUID
    subquestion_id: str = Field(pattern=r"^sq-[a-zA-Z0-9-]+$")
    url: HttpUrl
    canonical_url: HttpUrl
    title: str = Field(min_length=1, max_length=500)
    author: str | None = Field(default=None, max_length=200)
    published_at: datetime | None = None
    source_type: SourceType = SourceType.OTHER
    excerpt: str = Field(min_length=1, max_length=8_000)
    content_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    retrieved_at: datetime = Field(default_factory=utc_now)
    provider_metadata: dict[str, Any] = Field(default_factory=dict)


class Claim(StrictModel):
    id: UUID = Field(default_factory=uuid4)
    task_id: UUID
    text: str = Field(min_length=3, max_length=2_000)
    importance: float = Field(default=0.5, ge=0, le=1)
    verdict: ClaimVerdict = ClaimVerdict.INSUFFICIENT
    confidence: float = Field(default=0, ge=0, le=1)


class ClaimEvidence(StrictModel):
    claim_id: UUID
    evidence_id: UUID
    relation: EvidenceRelation
    rationale: str = Field(min_length=3, max_length=2_000)


class RunEvent(StrictModel):
    id: UUID = Field(default_factory=uuid4)
    task_id: UUID
    sequence: int = Field(ge=1)
    event_type: EventType
    actor: str = Field(min_length=1, max_length=100)
    summary: str = Field(min_length=1, max_length=500)
    payload: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=utc_now)


class Report(StrictModel):
    id: UUID = Field(default_factory=uuid4)
    task_id: UUID
    markdown: str = Field(min_length=20)
    cited_claim_ids: tuple[UUID, ...] = Field(default_factory=tuple)
    cited_evidence_ids: tuple[UUID, ...] = Field(default_factory=tuple)
    version: int = Field(default=1, ge=1)
    created_at: datetime = Field(default_factory=utc_now)


class QualityReport(StrictModel):
    id: UUID = Field(default_factory=uuid4)
    task_id: UUID
    citation_coverage: float = Field(ge=0, le=1)
    citation_support: float = Field(ge=0, le=1)
    source_diversity: float = Field(ge=0, le=1)
    task_completeness: float = Field(ge=0, le=1)
    total_score: float = Field(ge=0, le=100)
    issues: tuple[str, ...] = Field(default_factory=tuple)
    created_at: datetime = Field(default_factory=utc_now)


class ResearchTask(StrictModel):
    id: UUID = Field(default_factory=uuid4)
    request: ResearchRequest
    status: TaskStatus = TaskStatus.CREATED
    progress: float = Field(default=0, ge=0, le=1)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)
    completed_at: datetime | None = None
    failure_code: str | None = Field(default=None, max_length=100)
    failure_message: str | None = Field(default=None, max_length=2_000)

    @model_validator(mode="after")
    def failure_fields_match_status(self) -> ResearchTask:
        has_failure = bool(self.failure_code or self.failure_message)
        if self.status is TaskStatus.FAILED and not (self.failure_code and self.failure_message):
            raise ValueError("failed tasks require failure_code and failure_message")
        if self.status is not TaskStatus.FAILED and has_failure:
            raise ValueError("failure fields are only valid for failed tasks")
        return self
