"""Deterministic report quality metrics and citation validation."""

from __future__ import annotations

from urllib.parse import urlsplit
from uuid import UUID

from deeptrace.domain.models import (
    Claim,
    ClaimEvidence,
    EvidenceItem,
    EvidenceRelation,
    QualityReport,
    Report,
)


def _ratio(numerator: int, denominator: int, *, empty: float = 0.0) -> float:
    return numerator / denominator if denominator else empty


def calculate_quality(
    *,
    task_id: UUID,
    claims: tuple[Claim, ...],
    links: tuple[ClaimEvidence, ...],
    evidence: tuple[EvidenceItem, ...],
    report: Report,
) -> QualityReport:
    claim_by_id = {claim.id: claim for claim in claims}
    evidence_by_id = {item.id: item for item in evidence}
    linked_claim_ids = {link.claim_id for link in links if link.evidence_id in evidence_by_id}
    important_claim_ids = {claim.id for claim in claims if claim.importance >= 0.5}
    cited_important = important_claim_ids & set(report.cited_claim_ids) & linked_claim_ids
    citation_coverage = _ratio(len(cited_important), len(important_claim_ids))

    cited_links = [
        link
        for link in links
        if link.claim_id in report.cited_claim_ids
        and link.evidence_id in report.cited_evidence_ids
        and link.claim_id in claim_by_id
        and link.evidence_id in evidence_by_id
    ]
    supporting_links = [link for link in cited_links if link.relation is EvidenceRelation.SUPPORTS]
    citation_support = _ratio(len(supporting_links), len(cited_links))

    cited_sources = {
        urlsplit(str(evidence_by_id[evidence_id].canonical_url)).netloc
        for evidence_id in report.cited_evidence_ids
        if evidence_id in evidence_by_id
    }
    source_diversity = min(1.0, len(cited_sources) / 2)
    resolved_claims = [claim for claim in claims if claim.verdict.value != "INSUFFICIENT"]
    task_completeness = _ratio(len(resolved_claims), len(claims))

    issues: list[str] = []
    invalid_claim_ids = set(report.cited_claim_ids) - set(claim_by_id)
    invalid_evidence_ids = set(report.cited_evidence_ids) - set(evidence_by_id)
    if invalid_claim_ids:
        issues.append("report contains unknown claim ids")
    if invalid_evidence_ids:
        issues.append("report contains unknown evidence ids")
    if citation_coverage < 0.9:
        issues.append("citation coverage is below 90%")
    if citation_support < 0.8:
        issues.append("citation support is below 80%")
    if task_completeness < 1:
        issues.append("one or more claims remain insufficient")

    total_score = 100 * (
        0.35 * citation_coverage
        + 0.30 * citation_support
        + 0.15 * source_diversity
        + 0.20 * task_completeness
    )
    if invalid_claim_ids or invalid_evidence_ids:
        total_score = min(total_score, 50)

    return QualityReport(
        task_id=task_id,
        citation_coverage=round(citation_coverage, 4),
        citation_support=round(citation_support, 4),
        source_diversity=round(source_diversity, 4),
        task_completeness=round(task_completeness, 4),
        total_score=round(total_score, 2),
        issues=tuple(issues),
    )
