from hashlib import sha256
from uuid import uuid4

import pytest
from pydantic import ValidationError

from deeptrace.domain import (
    BudgetLimits,
    EvidenceItem,
    ResearchPlan,
    ResearchRequest,
    ResearchTask,
    SourceType,
    SubQuestion,
    TaskStatus,
)


def test_default_request_has_bounded_budget() -> None:
    request = ResearchRequest(question="比较 LangGraph 与 CrewAI 的可靠性设计")

    assert request.limits == BudgetLimits()
    assert request.limits.max_search_queries == 18
    assert request.limits.max_research_rounds == 2


def test_budget_rejects_unbounded_search_count() -> None:
    with pytest.raises(ValidationError):
        BudgetLimits(max_search_queries=101)


def test_plan_requires_unique_subquestion_ids() -> None:
    task_id = uuid4()
    item = SubQuestion(
        id="sq-reliability",
        question="框架如何保存和恢复运行状态？",
        completion_criteria=("找到官方持久化说明",),
    )

    with pytest.raises(ValidationError, match="subquestion ids must be unique"):
        ResearchPlan(
            task_id=task_id,
            summary="比较两个框架的可靠性和恢复机制。",
            subquestions=(item, item),
            completion_criteria=("覆盖两个框架",),
        )


def test_evidence_requires_http_url_and_sha256_hash() -> None:
    task_id = uuid4()
    content = "LangGraph persists graph state as checkpoints."
    evidence = EvidenceItem(
        task_id=task_id,
        subquestion_id="sq-persistence",
        url="https://example.com/docs/persistence",
        canonical_url="https://example.com/docs/persistence",
        title="Persistence",
        source_type=SourceType.OFFICIAL,
        excerpt=content,
        content_hash=sha256(content.encode()).hexdigest(),
    )

    assert evidence.url.scheme == "https"
    assert evidence.content_hash == sha256(content.encode()).hexdigest()

    with pytest.raises(ValidationError):
        EvidenceItem(
            task_id=task_id,
            subquestion_id="sq-persistence",
            url="not-a-url",
            canonical_url="https://example.com",
            title="Invalid",
            excerpt="invalid evidence",
            content_hash="short",
        )


def test_failed_task_requires_diagnostic_fields() -> None:
    request = ResearchRequest(question="研究深度研究 Agent 的失败恢复机制")

    with pytest.raises(ValidationError, match="failed tasks require"):
        ResearchTask(request=request, status=TaskStatus.FAILED)

    task = ResearchTask(
        request=request,
        status=TaskStatus.FAILED,
        failure_code="provider_timeout",
        failure_message="DeepSeek timed out after retries",
    )
    assert task.failure_code == "provider_timeout"
