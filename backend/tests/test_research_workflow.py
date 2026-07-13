from hashlib import sha256
from uuid import UUID, uuid4, uuid5

import pytest
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from deeptrace.domain import (
    BudgetLimits,
    ClaimVerdict,
    EvidenceRelation,
    QualityReport,
    Report,
    ResearchMode,
    ResearchPlan,
    ResearchRequest,
    ResearchTask,
    SubQuestion,
    TaskStatus,
)
from deeptrace.graph import build_research_graph, create_initial_state
from deeptrace.providers import FakeLLMProvider, FakeSearchProvider, ProviderError
from deeptrace.services.evidence import canonicalize_url

QUESTION = "比较 LangGraph 与 CrewAI 的持久化和故障恢复设计"
QUERY = "LangGraph persistence official docs"
CLAIM_TEXT = "LangGraph uses checkpoints to persist graph state."
EXCERPT = "LangGraph persists graph state as checkpoints for durable execution."
URL = "https://example.com/langgraph/persistence"


def evidence_id_for(task_id: UUID) -> UUID:
    content_hash = sha256(EXCERPT.encode()).hexdigest()
    return uuid5(task_id, f"{canonicalize_url(URL)}|{content_hash}")


def claim_id_for(task_id: UUID) -> UUID:
    return uuid5(task_id, CLAIM_TEXT)


def make_plan(task_id: UUID) -> ResearchPlan:
    return ResearchPlan(
        task_id=task_id,
        summary="比较 Agent 框架的持久化和故障恢复能力。",
        subquestions=(
            SubQuestion(
                id="sq-persistence",
                question="LangGraph 如何持久化运行状态？",
                suggested_queries=(QUERY,),
                completion_criteria=("找到官方持久化说明",),
            ),
        ),
        completion_criteria=("关键主张具备证据",),
    )


def make_providers(task_id: UUID) -> tuple[FakeLLMProvider, FakeSearchProvider]:
    evidence_id = evidence_id_for(task_id)
    claim_id = claim_id_for(task_id)
    llm = FakeLLMProvider(
        {
            "create_plan": [make_plan(task_id)],
            "verify_claims": [
                {
                    "claims": [
                        {
                            "text": CLAIM_TEXT,
                            "importance": 1,
                            "verdict": ClaimVerdict.SUPPORTED,
                            "confidence": 0.95,
                        }
                    ],
                    "links": [
                        {
                            "claim_text": CLAIM_TEXT,
                            "evidence_id": evidence_id,
                            "relation": EvidenceRelation.SUPPORTS,
                            "rationale": "The source explicitly describes checkpoint persistence.",
                        }
                    ],
                }
            ],
            "write_report": [
                {
                    "markdown": "# Result\n\nLangGraph persists state using checkpoints [E1].",
                    "cited_claim_ids": [claim_id],
                    "cited_evidence_ids": [evidence_id],
                }
            ],
        }
    )
    search = FakeSearchProvider(
        {
            QUERY: [
                [
                    {
                        "provider": "fake-search",
                        "query": QUERY,
                        "url": URL,
                        "title": "LangGraph Persistence",
                        "excerpt": EXCERPT,
                        "rank": 1,
                    },
                    {
                        "provider": "fake-search",
                        "query": QUERY,
                        "url": "https://second.example.com/langgraph",
                        "title": "Independent LangGraph Guide",
                        "excerpt": "An independent source confirms checkpoint recovery.",
                        "rank": 2,
                    },
                ]
            ]
        }
    )
    return llm, search


@pytest.mark.asyncio
async def test_auto_mode_completes_with_evidence_and_quality_score() -> None:
    task_id = uuid4()
    llm, search = make_providers(task_id)
    graph = build_research_graph(llm=llm, search=search)
    initial = create_initial_state(ResearchRequest(question=QUESTION), task_id=task_id)

    result = await graph.ainvoke(initial)

    task = ResearchTask.model_validate(result["task"])
    quality = QualityReport.model_validate(result["quality"])
    report = Report.model_validate(result["report"])
    assert task.status is TaskStatus.COMPLETED
    assert task.progress == 1
    assert len(result["evidence"]) == 2
    assert quality.citation_coverage == 1
    assert quality.citation_support == 1
    assert quality.total_score == 92.5
    assert report.cited_evidence_ids == (evidence_id_for(task_id),)
    assert [call.operation for call in llm.calls] == [
        "create_plan",
        "verify_claims",
        "write_report",
    ]


@pytest.mark.asyncio
async def test_review_mode_interrupts_and_resumes_with_same_thread() -> None:
    task_id = uuid4()
    llm, search = make_providers(task_id)
    graph = build_research_graph(llm=llm, search=search, checkpointer=InMemorySaver())
    initial = create_initial_state(
        ResearchRequest(question=QUESTION, mode=ResearchMode.REVIEW_PLAN),
        task_id=task_id,
    )
    config = {"configurable": {"thread_id": str(task_id)}}

    interrupted = await graph.ainvoke(initial, config=config)

    interrupted_task = ResearchTask.model_validate(interrupted["task"])
    assert interrupted_task.status is TaskStatus.WAITING_APPROVAL
    assert interrupted["__interrupt__"][0].value["type"] == "research_plan_review"

    completed = await graph.ainvoke(Command(resume={"approved": True}), config=config)

    completed_task = ResearchTask.model_validate(completed["task"])
    completed_plan = ResearchPlan.model_validate(completed["plan"])
    assert completed_task.status is TaskStatus.COMPLETED
    assert completed_plan.approved_at is not None
    assert len(search.calls) == 1


@pytest.mark.asyncio
async def test_rejected_plan_cancels_without_searching() -> None:
    task_id = uuid4()
    llm, search = make_providers(task_id)
    graph = build_research_graph(llm=llm, search=search, checkpointer=InMemorySaver())
    initial = create_initial_state(
        ResearchRequest(question=QUESTION, mode=ResearchMode.REVIEW_PLAN),
        task_id=task_id,
    )
    config = {"configurable": {"thread_id": str(task_id)}}

    await graph.ainvoke(initial, config=config)
    cancelled = await graph.ainvoke(Command(resume={"approved": False}), config=config)

    cancelled_task = ResearchTask.model_validate(cancelled["task"])
    assert cancelled_task.status is TaskStatus.CANCELLED
    assert search.calls == []


@pytest.mark.asyncio
async def test_budget_exhaustion_produces_partial_report() -> None:
    task_id = uuid4()
    plan = make_plan(task_id)
    claim_id = claim_id_for(task_id)
    llm = FakeLLMProvider(
        {
            "create_plan": [plan],
            "verify_claims": [
                {
                    "claims": [
                        {
                            "text": CLAIM_TEXT,
                            "importance": 1,
                            "verdict": ClaimVerdict.INSUFFICIENT,
                            "confidence": 0.2,
                        }
                    ],
                    "links": [],
                }
            ],
            "write_report": [
                {
                    "markdown": "# Partial result\n\nNo reliable evidence was found.",
                    "cited_claim_ids": [claim_id],
                    "cited_evidence_ids": [],
                }
            ],
        }
    )
    search = FakeSearchProvider({QUERY: [[]]})
    limits = BudgetLimits(
        max_search_queries=1,
        max_research_rounds=0,
        max_report_revisions=0,
    )
    graph = build_research_graph(llm=llm, search=search)
    initial = create_initial_state(
        ResearchRequest(question=QUESTION, limits=limits),
        task_id=task_id,
    )

    result = await graph.ainvoke(initial)

    task = ResearchTask.model_validate(result["task"])
    quality = QualityReport.model_validate(result["quality"])
    assert task.status is TaskStatus.PARTIAL
    assert quality.task_completeness == 0
    assert result["search_queries_used"] == 1
    assert len(search.calls) == 1


@pytest.mark.asyncio
async def test_insufficient_claim_triggers_one_supplemental_research_round() -> None:
    task_id = uuid4()
    evidence_id = evidence_id_for(task_id)
    claim_id = claim_id_for(task_id)
    llm = FakeLLMProvider(
        {
            "create_plan": [make_plan(task_id)],
            "verify_claims": [
                {
                    "claims": [
                        {
                            "text": CLAIM_TEXT,
                            "importance": 1,
                            "verdict": ClaimVerdict.INSUFFICIENT,
                            "confidence": 0.2,
                        }
                    ],
                    "links": [],
                },
                {
                    "claims": [
                        {
                            "text": CLAIM_TEXT,
                            "importance": 1,
                            "verdict": ClaimVerdict.SUPPORTED,
                            "confidence": 0.95,
                        }
                    ],
                    "links": [
                        {
                            "claim_text": CLAIM_TEXT,
                            "evidence_id": evidence_id,
                            "relation": EvidenceRelation.SUPPORTS,
                            "rationale": "Supplemental search found direct support.",
                        }
                    ],
                },
            ],
            "write_report": [
                {
                    "markdown": "# Result\n\nSupplemental research found checkpoint evidence.",
                    "cited_claim_ids": [claim_id],
                    "cited_evidence_ids": [evidence_id],
                }
            ],
        }
    )
    search = FakeSearchProvider(
        {
            QUERY: [
                [],
                [
                    {
                        "provider": "fake-search",
                        "query": QUERY,
                        "url": URL,
                        "title": "LangGraph Persistence",
                        "excerpt": EXCERPT,
                        "rank": 1,
                    },
                    {
                        "provider": "fake-search",
                        "query": QUERY,
                        "url": "https://second.example.com/langgraph",
                        "title": "Independent confirmation",
                        "excerpt": "Independent confirmation of checkpoint recovery.",
                        "rank": 2,
                    },
                ],
            ]
        }
    )
    limits = BudgetLimits(
        max_search_queries=2,
        max_research_rounds=1,
        max_report_revisions=0,
    )
    graph = build_research_graph(llm=llm, search=search)
    initial = create_initial_state(
        ResearchRequest(question=QUESTION, limits=limits),
        task_id=task_id,
    )

    result = await graph.ainvoke(initial)

    task = ResearchTask.model_validate(result["task"])
    assert task.status is TaskStatus.COMPLETED
    assert result["research_round"] == 2
    assert result["search_queries_used"] == 2
    assert len(search.calls) == 2


@pytest.mark.asyncio
async def test_invalid_citation_triggers_single_report_revision() -> None:
    task_id = uuid4()
    evidence_id = evidence_id_for(task_id)
    claim_id = claim_id_for(task_id)
    llm, search = make_providers(task_id)
    llm = FakeLLMProvider(
        {
            "create_plan": [make_plan(task_id)],
            "verify_claims": [
                {
                    "claims": [
                        {
                            "text": CLAIM_TEXT,
                            "importance": 1,
                            "verdict": ClaimVerdict.SUPPORTED,
                            "confidence": 0.95,
                        }
                    ],
                    "links": [
                        {
                            "claim_text": CLAIM_TEXT,
                            "evidence_id": evidence_id,
                            "relation": EvidenceRelation.SUPPORTS,
                            "rationale": "The source directly supports the claim.",
                        }
                    ],
                }
            ],
            "write_report": [
                {
                    "markdown": "# Draft\n\nThis draft contains a broken citation.",
                    "cited_claim_ids": [claim_id],
                    "cited_evidence_ids": [uuid4()],
                },
                {
                    "markdown": "# Revised\n\nThis report cites the persisted evidence.",
                    "cited_claim_ids": [claim_id],
                    "cited_evidence_ids": [evidence_id],
                },
            ],
        }
    )
    graph = build_research_graph(llm=llm, search=search)
    initial = create_initial_state(ResearchRequest(question=QUESTION), task_id=task_id)

    result = await graph.ainvoke(initial)

    task = ResearchTask.model_validate(result["task"])
    report = Report.model_validate(result["report"])
    quality = QualityReport.model_validate(result["quality"])
    assert task.status is TaskStatus.COMPLETED
    assert report.version == 2
    assert result["report_revisions"] == 1
    assert quality.issues == ()
    assert [call.operation for call in llm.calls].count("write_report") == 2


@pytest.mark.asyncio
async def test_one_search_failure_does_not_cancel_successful_parallel_searches() -> None:
    task_id = uuid4()
    evidence_id = evidence_id_for(task_id)
    claim_id = claim_id_for(task_id)
    plan = make_plan(task_id).model_copy(
        update={
            "subquestions": (
                make_plan(task_id)
                .subquestions[0]
                .model_copy(update={"suggested_queries": ("temporary failure", QUERY)}),
            )
        }
    )
    llm = FakeLLMProvider(
        {
            "create_plan": [plan],
            "verify_claims": [
                {
                    "claims": [
                        {
                            "text": CLAIM_TEXT,
                            "importance": 1,
                            "verdict": ClaimVerdict.SUPPORTED,
                            "confidence": 0.9,
                        }
                    ],
                    "links": [
                        {
                            "claim_text": CLAIM_TEXT,
                            "evidence_id": evidence_id,
                            "relation": EvidenceRelation.SUPPORTS,
                            "rationale": "The successful query returned direct evidence.",
                        }
                    ],
                }
            ],
            "write_report": [
                {
                    "markdown": "# Result\n\nThe successful search still grounded the report.",
                    "cited_claim_ids": [claim_id],
                    "cited_evidence_ids": [evidence_id],
                }
            ],
        }
    )
    search = FakeSearchProvider(
        {
            "temporary failure": [
                ProviderError(
                    "temporary search outage",
                    code="provider_unavailable",
                    retryable=True,
                )
            ],
            QUERY: [
                [
                    {
                        "provider": "fake-search",
                        "query": QUERY,
                        "url": URL,
                        "title": "LangGraph Persistence",
                        "excerpt": EXCERPT,
                        "rank": 1,
                    }
                ]
            ],
        }
    )
    graph = build_research_graph(llm=llm, search=search, max_concurrent_searches=2)
    initial = create_initial_state(ResearchRequest(question=QUESTION), task_id=task_id)

    result = await graph.ainvoke(initial)

    task = ResearchTask.model_validate(result["task"])
    search_event = next(
        event for event in result["events"] if event["event_type"] == "SEARCH_COMPLETED"
    )
    assert task.status is TaskStatus.COMPLETED
    assert len(result["evidence"]) == 1
    assert result["search_queries_used"] == 2
    assert "search failed for sq-persistence (provider_unavailable)" in result["limitations"]
    assert search_event["payload"]["failed_queries"] == 1
