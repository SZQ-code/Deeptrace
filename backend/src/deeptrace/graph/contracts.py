"""Structured outputs and shared state for the research graph."""

from __future__ import annotations

from typing import Any, TypedDict
from uuid import UUID

from pydantic import Field

from deeptrace.domain.models import ClaimVerdict, EvidenceRelation, StrictModel


class ClaimDraft(StrictModel):
    text: str = Field(min_length=3, max_length=2_000)
    importance: float = Field(default=0.5, ge=0, le=1)
    verdict: ClaimVerdict
    confidence: float = Field(ge=0, le=1)


class ClaimEvidenceDraft(StrictModel):
    claim_text: str = Field(min_length=3, max_length=2_000)
    evidence_id: UUID
    relation: EvidenceRelation
    rationale: str = Field(min_length=3, max_length=2_000)


class VerificationDraft(StrictModel):
    claims: tuple[ClaimDraft, ...] = Field(min_length=1, max_length=50)
    links: tuple[ClaimEvidenceDraft, ...] = Field(default_factory=tuple, max_length=200)


class ReportDraft(StrictModel):
    markdown: str = Field(min_length=20)
    cited_claim_ids: tuple[UUID, ...] = Field(default_factory=tuple)
    cited_evidence_ids: tuple[UUID, ...] = Field(default_factory=tuple)


class ResearchState(TypedDict):
    task: dict[str, Any]
    plan: dict[str, Any] | None
    evidence: tuple[dict[str, Any], ...]
    claims: tuple[dict[str, Any], ...]
    claim_evidence: tuple[dict[str, Any], ...]
    report: dict[str, Any] | None
    quality: dict[str, Any] | None
    events: tuple[dict[str, Any], ...]
    research_round: int
    search_queries_used: int
    report_revisions: int
    limitations: tuple[str, ...]
