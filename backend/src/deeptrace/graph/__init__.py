"""LangGraph workflow exposed by DeepTrace."""

from typing import TYPE_CHECKING, Any

from deeptrace.graph.contracts import (
    ClaimDraft,
    ClaimEvidenceDraft,
    ReportDraft,
    ResearchState,
    VerificationDraft,
)

if TYPE_CHECKING:
    from deeptrace.graph.workflow import build_research_graph, create_initial_state

__all__ = [
    "ClaimDraft",
    "ClaimEvidenceDraft",
    "ReportDraft",
    "ResearchState",
    "VerificationDraft",
    "build_research_graph",
    "create_initial_state",
]


def __getattr__(name: str) -> Any:
    if name in {"build_research_graph", "create_initial_state"}:
        from deeptrace.graph.workflow import build_research_graph, create_initial_state

        exports = {
            "build_research_graph": build_research_graph,
            "create_initial_state": create_initial_state,
        }
        return exports[name]
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
