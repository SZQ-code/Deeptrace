"""Deterministic citation rendering for generated reports."""

from __future__ import annotations

from uuid import UUID

from deeptrace.domain.models import EvidenceItem

CITATION_HEADING = "## 引用来源"


def append_citation_index(
    markdown: str,
    *,
    cited_evidence_ids: tuple[UUID, ...],
    evidence: tuple[EvidenceItem, ...],
) -> str:
    """Replace any model-written source list with links from persisted evidence."""

    body = markdown.split(f"\n{CITATION_HEADING}\n", maxsplit=1)[0].rstrip()
    evidence_by_id = {item.id: item for item in evidence}
    ordered_ids = tuple(dict.fromkeys(cited_evidence_ids))
    citations = [evidence_by_id[item_id] for item_id in ordered_ids if item_id in evidence_by_id]
    if not citations:
        return body
    lines = [body, "", CITATION_HEADING, ""]
    for index, item in enumerate(citations, start=1):
        title = item.title.replace("[", "(").replace("]", ")").replace("\n", " ")
        lines.append(f"- [E{index} · {title}]({item.url}) — `{item.id}`")
    return "\n".join(lines)
