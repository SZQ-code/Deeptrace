"""Execute the fixed snapshot dataset through the complete research graph."""

from __future__ import annotations

import argparse
import asyncio
import json
from datetime import UTC, datetime
from hashlib import sha256
from importlib.resources import files
from pathlib import Path
from typing import Any
from uuid import NAMESPACE_URL, UUID, uuid5

from deeptrace.domain.models import (
    BudgetLimits,
    ClaimVerdict,
    EvidenceRelation,
    QualityReport,
    ResearchPlan,
    ResearchRequest,
    ResearchTask,
    SourceType,
    SubQuestion,
    TaskStatus,
)
from deeptrace.evaluation.models import (
    AggregateEvaluation,
    CaseEvaluationResult,
    EvaluationCase,
    EvaluationDataset,
    EvaluationReport,
    EvaluationTargets,
    MetricValues,
)
from deeptrace.graph.workflow import build_research_graph, create_initial_state
from deeptrace.providers.fake import FakeLLMProvider, FakeSearchProvider
from deeptrace.services.evidence import canonicalize_url

EVALUATION_CLOCK = datetime(2026, 7, 13, 0, 0, tzinfo=UTC)


def load_dataset() -> EvaluationDataset:
    payload = (
        files("deeptrace.evaluation")
        .joinpath("data/research_cases.json")
        .read_text(encoding="utf-8")
    )
    return EvaluationDataset.model_validate_json(payload)


def _task_id(case: EvaluationCase) -> UUID:
    return uuid5(NAMESPACE_URL, f"deeptrace-evaluation:{case.id}")


def _evidence_id(task_id: UUID, *, url: str, excerpt: str) -> UUID:
    digest = sha256(excerpt.strip().encode("utf-8")).hexdigest()
    return uuid5(task_id, f"{canonicalize_url(url)}|{digest}")


def _providers_for(case: EvaluationCase) -> tuple[FakeLLMProvider, FakeSearchProvider]:
    task_id = _task_id(case)
    claim_id = uuid5(task_id, case.claim)
    evidence_ids = tuple(
        _evidence_id(task_id, url=str(source.url), excerpt=source.excerpt)
        for source in case.sources
    )
    plan = ResearchPlan(
        task_id=task_id,
        summary=f"使用固定来源快照验证：{case.question}",
        subquestions=(
            SubQuestion(
                id=f"sq-{case.id}",
                question=case.question,
                priority=5,
                suggested_queries=(case.query,),
                source_preferences=(SourceType.OFFICIAL, SourceType.INDUSTRY),
                completion_criteria=("至少两条独立来源支持关键主张",),
            ),
        ),
        completion_criteria=("关键主张具备可追踪引用", "报告包含局限性说明"),
    )
    llm = FakeLLMProvider(
        {
            "create_plan": [plan],
            "verify_claims": [
                {
                    "claims": [
                        {
                            "text": case.claim,
                            "importance": 1,
                            "verdict": ClaimVerdict.SUPPORTED,
                            "confidence": 0.95,
                        }
                    ],
                    "links": [
                        {
                            "claim_text": case.claim,
                            "evidence_id": evidence_id,
                            "relation": EvidenceRelation.SUPPORTS,
                            "rationale": "固定快照中的陈述直接支持该主张。",
                        }
                        for evidence_id in evidence_ids
                    ],
                }
            ],
            "write_report": [
                {
                    "markdown": (
                        f"# {case.question}\n\n"
                        f"## 结论\n\n{case.answer_summary}\n\n"
                        "## 评测边界\n\n"
                        "本报告使用仓库内固定来源快照验证证据处理流程，不代表实时信息或模型能力。"
                    ),
                    "cited_claim_ids": [claim_id],
                    "cited_evidence_ids": list(evidence_ids),
                }
            ],
        }
    )
    search = FakeSearchProvider(
        {
            case.query: [
                [
                    {
                        "provider": "offline-snapshot",
                        "query": case.query,
                        "url": source.url,
                        "title": source.title,
                        "excerpt": source.excerpt,
                        "rank": index,
                        "metadata": {
                            "snapshot": True,
                            "source_type": source.source_type.value,
                        },
                    }
                    for index, source in enumerate(case.sources, start=1)
                ]
            ]
        }
    )
    return llm, search


def _meets_targets(metrics: MetricValues, targets: EvaluationTargets) -> bool:
    return (
        metrics.citation_coverage >= targets.citation_coverage
        and metrics.citation_support >= targets.citation_support
        and metrics.source_diversity >= targets.source_diversity
        and metrics.task_completeness >= targets.task_completeness
    )


async def _evaluate_case(
    case: EvaluationCase,
    targets: EvaluationTargets,
) -> CaseEvaluationResult:
    task_id = _task_id(case)
    llm, search = _providers_for(case)
    graph = build_research_graph(llm=llm, search=search, clock=lambda: EVALUATION_CLOCK)
    request = ResearchRequest(
        question=case.question,
        limits=BudgetLimits(
            max_search_queries=1,
            max_research_rounds=0,
            max_report_revisions=0,
        ),
    )
    result: dict[str, Any] = await graph.ainvoke(
        create_initial_state(request, task_id=task_id, clock=lambda: EVALUATION_CLOCK)
    )
    task = ResearchTask.model_validate(result["task"])
    quality = QualityReport.model_validate(result["quality"])
    metrics = MetricValues(
        citation_coverage=quality.citation_coverage,
        citation_support=quality.citation_support,
        source_diversity=quality.source_diversity,
        task_completeness=quality.task_completeness,
    )
    passed = (
        task.status is TaskStatus.COMPLETED
        and not quality.issues
        and _meets_targets(metrics, targets)
    )
    return CaseEvaluationResult(
        case_id=case.id,
        category=case.category,
        task_id=task.id,
        status=task.status,
        passed=passed,
        evidence_count=len(result["evidence"]),
        event_count=len(result["events"]),
        quality_score=quality.total_score,
        metrics=metrics,
        issues=quality.issues,
        source_urls=tuple(source.url for source in case.sources),
    )


def _average(values: list[float]) -> float:
    return round(sum(values) / len(values), 4)


async def evaluate_dataset(dataset: EvaluationDataset | None = None) -> EvaluationReport:
    resolved = dataset or load_dataset()
    targets = EvaluationTargets()
    cases = tuple(await asyncio.gather(*(_evaluate_case(case, targets) for case in resolved.cases)))
    aggregate_metrics = MetricValues(
        citation_coverage=_average([case.metrics.citation_coverage for case in cases]),
        citation_support=_average([case.metrics.citation_support for case in cases]),
        source_diversity=_average([case.metrics.source_diversity for case in cases]),
        task_completeness=_average([case.metrics.task_completeness for case in cases]),
    )
    passed_count = sum(case.passed for case in cases)
    aggregate = AggregateEvaluation(
        case_count=len(cases),
        passed_count=passed_count,
        pass_rate=round(passed_count / len(cases), 4),
        average_quality_score=round(sum(case.quality_score for case in cases) / len(cases), 2),
        metrics=aggregate_metrics,
    )
    return EvaluationReport(
        dataset_version=resolved.version,
        snapshot_date=resolved.snapshot_date,
        generated_at=EVALUATION_CLOCK,
        targets=targets,
        aggregate=aggregate,
        cases=cases,
    )


def render_markdown(report: EvaluationReport) -> str:
    aggregate = report.aggregate
    metrics = aggregate.metrics
    targets = report.targets
    lines = [
        "# DeepTrace V1 离线快照评测报告",
        "",
        "> 评测模式：`offline_snapshot`。本报告验证完整 Agent 状态图、证据链和引用审计，",
        "> 不代表 DeepSeek/Tavily 的实时质量或模型准确率。",
        "",
        f"- 数据集：`{report.dataset_version}` (快照日期：{report.snapshot_date.isoformat()})",
        f"- 通过：{aggregate.passed_count}/{aggregate.case_count} ({aggregate.pass_rate:.0%})",
        f"- 平均质量分：{aggregate.average_quality_score:.2f}/100",
        "",
        "## 汇总指标",
        "",
        "| 指标 | 结果 | 门槛 | 状态 |",
        "| --- | ---: | ---: | :---: |",
    ]
    for label, value, target in (
        ("引用覆盖率", metrics.citation_coverage, targets.citation_coverage),
        ("引用支持率", metrics.citation_support, targets.citation_support),
        ("来源多样性", metrics.source_diversity, targets.source_diversity),
        ("任务完整度", metrics.task_completeness, targets.task_completeness),
    ):
        status = "通过" if value >= target else "未通过"
        lines.append(f"| {label} | {value:.0%} | ≥ {target:.0%} | {status} |")
    lines.extend(
        [
            "",
            "## 用例结果",
            "",
            "| 用例 | 类型 | 状态 | 证据 | 事件 | 质量分 |",
            "| --- | --- | --- | ---: | ---: | ---: |",
        ]
    )
    for case in report.cases:
        lines.append(
            f"| {case.case_id} | {case.category} | {'通过' if case.passed else '未通过'} "
            f"| {case.evidence_count} | {case.event_count} | {case.quality_score:.2f} |"
        )
    lines.extend(
        [
            "",
            "## 可解释边界",
            "",
            "- 每个用例执行同一套 Planner、Researcher、Verifier、Writer、Auditor 节点。",
            "- 来源正文是仓库内的短快照，运行时不访问公网，也不消耗 Provider Key。",
            "- 指标证明引用和证据管线的确定性行为；真实研究质量需另行执行 "
            "DeepSeek/Tavily smoke test。",
            "",
        ]
    )
    return "\n".join(lines)


def write_reports(report: EvaluationReport, output_dir: Path) -> tuple[Path, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "deeptrace-v1-offline.json"
    markdown_path = output_dir / "deeptrace-v1-offline.md"
    json_path.write_text(
        json.dumps(report.model_dump(mode="json"), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    markdown_path.write_text(render_markdown(report), encoding="utf-8")
    return json_path, markdown_path


def _default_output_dir() -> Path:
    cwd = Path.cwd()
    root = cwd.parent if cwd.name == "backend" else cwd
    return root / "reports" / "evaluation"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=_default_output_dir())
    args = parser.parse_args()
    report = asyncio.run(evaluate_dataset())
    json_path, markdown_path = write_reports(report, args.output_dir)
    print(
        "offline evaluation: "
        f"{report.aggregate.passed_count}/{report.aggregate.case_count} passed; "
        f"JSON={json_path}; Markdown={markdown_path}"
    )
    if report.aggregate.passed_count != report.aggregate.case_count:
        raise SystemExit(1)
