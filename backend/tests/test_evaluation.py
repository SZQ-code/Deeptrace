from pathlib import Path

import pytest

from deeptrace.evaluation.models import EvaluationTargets
from deeptrace.evaluation.runner import evaluate_dataset, load_dataset, write_reports


def test_fixed_dataset_has_ten_unique_cases_and_independent_sources() -> None:
    dataset = load_dataset()

    assert len(dataset.cases) == 10
    assert len({case.id for case in dataset.cases}) == 10
    assert all(len({source.url.host for source in case.sources}) >= 2 for case in dataset.cases)


@pytest.mark.asyncio
async def test_offline_evaluation_executes_full_graph_and_meets_targets(tmp_path: Path) -> None:
    report = await evaluate_dataset()
    targets = EvaluationTargets()

    assert report.evaluation_mode == "offline_snapshot"
    assert report.aggregate.case_count == 10
    assert report.aggregate.passed_count == 10
    assert report.aggregate.pass_rate == 1
    assert report.aggregate.metrics.citation_coverage >= targets.citation_coverage
    assert report.aggregate.metrics.citation_support >= targets.citation_support
    assert report.aggregate.metrics.source_diversity >= targets.source_diversity
    assert report.aggregate.metrics.task_completeness >= targets.task_completeness
    assert all(case.evidence_count == 2 for case in report.cases)
    assert all(case.event_count == 9 for case in report.cases)

    json_path, markdown_path = write_reports(report, tmp_path)
    assert json_path.exists()
    assert markdown_path.exists()
    assert '"evaluation_mode": "offline_snapshot"' in json_path.read_text(encoding="utf-8")
    assert "不代表 DeepSeek/Tavily 的实时质量" in markdown_path.read_text(encoding="utf-8")
