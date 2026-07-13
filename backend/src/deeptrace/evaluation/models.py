"""Strict contracts for the versioned offline evaluation dataset and reports."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import Field, HttpUrl, model_validator

from deeptrace.domain.models import SourceType, StrictModel, TaskStatus


class SourceSnapshot(StrictModel):
    title: str = Field(min_length=3, max_length=300)
    url: HttpUrl
    excerpt: str = Field(min_length=20, max_length=2_000)
    source_type: SourceType


class EvaluationCase(StrictModel):
    id: str = Field(pattern=r"^eval-[0-9]{2}$")
    category: str = Field(min_length=2, max_length=50)
    question: str = Field(min_length=10, max_length=500)
    query: str = Field(min_length=3, max_length=500)
    claim: str = Field(min_length=10, max_length=1_000)
    answer_summary: str = Field(min_length=10, max_length=2_000)
    sources: tuple[SourceSnapshot, ...] = Field(min_length=2, max_length=4)


class EvaluationDataset(StrictModel):
    version: str = Field(pattern=r"^v[0-9]+$")
    snapshot_date: date
    cases: tuple[EvaluationCase, ...] = Field(min_length=10, max_length=10)

    @model_validator(mode="after")
    def unique_case_ids(self) -> EvaluationDataset:
        identifiers = [case.id for case in self.cases]
        if len(identifiers) != len(set(identifiers)):
            raise ValueError("evaluation case ids must be unique")
        return self


class MetricValues(StrictModel):
    citation_coverage: float = Field(ge=0, le=1)
    citation_support: float = Field(ge=0, le=1)
    source_diversity: float = Field(ge=0, le=1)
    task_completeness: float = Field(ge=0, le=1)


class EvaluationTargets(MetricValues):
    citation_coverage: float = 0.90
    citation_support: float = 0.80
    source_diversity: float = 0.70
    task_completeness: float = 0.90


class CaseEvaluationResult(StrictModel):
    case_id: str
    category: str
    task_id: UUID
    status: TaskStatus
    passed: bool
    evidence_count: int = Field(ge=0)
    event_count: int = Field(ge=0)
    quality_score: float = Field(ge=0, le=100)
    metrics: MetricValues
    issues: tuple[str, ...] = ()
    source_urls: tuple[HttpUrl, ...]


class AggregateEvaluation(StrictModel):
    case_count: int = Field(ge=1)
    passed_count: int = Field(ge=0)
    pass_rate: float = Field(ge=0, le=1)
    average_quality_score: float = Field(ge=0, le=100)
    metrics: MetricValues


class EvaluationReport(StrictModel):
    evaluation_mode: Literal["offline_snapshot"] = "offline_snapshot"
    dataset_version: str
    snapshot_date: date
    generated_at: datetime
    targets: EvaluationTargets
    aggregate: AggregateEvaluation
    cases: tuple[CaseEvaluationResult, ...]
