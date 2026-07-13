from uuid import UUID, uuid4

from deeptrace.domain.models import (
    Claim,
    ClaimEvidence,
    ClaimVerdict,
    EvidenceItem,
    EvidenceRelation,
    Report,
)
from deeptrace.services.citations import append_citation_index
from deeptrace.services.quality import calculate_quality


def make_evidence(task_id: UUID) -> EvidenceItem:
    return EvidenceItem(
        task_id=task_id,
        subquestion_id="sq-audit",
        url="https://example.com/audit",
        canonical_url="https://example.com/audit",
        title="Audit source",
        excerpt="A source used to verify deterministic citation checks.",
        content_hash="a" * 64,
    )


def test_citation_index_replaces_model_sources_with_persisted_links() -> None:
    task_id = uuid4()
    evidence = make_evidence(task_id)
    markdown = "# Report\n\nGrounded conclusion.\n\n## 引用来源\n\n- invented source"

    rendered = append_citation_index(
        markdown,
        cited_evidence_ids=(evidence.id,),
        evidence=(evidence,),
    )

    assert "invented source" not in rendered
    assert rendered.count("## 引用来源") == 1
    assert f"[E1 · Audit source]({evidence.url})" in rendered
    assert str(evidence.id) in rendered


def test_quality_audit_flags_undisclosed_disputed_claim() -> None:
    task_id = uuid4()
    evidence = make_evidence(task_id)
    claim = Claim(
        task_id=task_id,
        text="The available sources disagree about the implementation.",
        importance=1,
        verdict=ClaimVerdict.DISPUTED,
        confidence=0.7,
    )
    link = ClaimEvidence(
        claim_id=claim.id,
        evidence_id=evidence.id,
        relation=EvidenceRelation.SUPPORTS,
        rationale="One source supports one side of the claim.",
    )
    markdown = append_citation_index(
        "# Report\n\nThe implementation is described as settled.",
        cited_evidence_ids=(evidence.id,),
        evidence=(evidence,),
    )
    report = Report(
        task_id=task_id,
        markdown=markdown,
        cited_claim_ids=(claim.id,),
        cited_evidence_ids=(evidence.id,),
    )

    quality = calculate_quality(
        task_id=task_id,
        claims=(claim,),
        links=(link,),
        evidence=(evidence,),
        report=report,
    )

    assert "one or more disputed claims lack cited contradictory evidence" in quality.issues
    assert "report does not explicitly disclose known evidence conflicts" in quality.issues
    assert quality.total_score <= 70
