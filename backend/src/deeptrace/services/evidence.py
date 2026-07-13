"""Deterministic search-result normalization and evidence deduplication."""

from __future__ import annotations

from hashlib import sha256
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from uuid import UUID, uuid5

from pydantic import HttpUrl, TypeAdapter

from deeptrace.domain.models import EvidenceItem
from deeptrace.providers.base import SearchResult


def canonicalize_url(url: str) -> str:
    parsed = urlsplit(url)
    normalized_query = urlencode(sorted(parse_qsl(parsed.query, keep_blank_values=True)))
    normalized_path = parsed.path or "/"
    return urlunsplit(
        (
            parsed.scheme.lower(),
            parsed.netloc.lower(),
            normalized_path,
            normalized_query,
            "",
        )
    )


def normalize_search_results(
    *,
    task_id: UUID,
    subquestion_id: str,
    results: tuple[SearchResult, ...],
    existing: tuple[EvidenceItem, ...] = (),
) -> tuple[EvidenceItem, ...]:
    known = {(str(item.canonical_url), item.content_hash) for item in existing}
    normalized: list[EvidenceItem] = []

    for result in results:
        canonical_url = canonicalize_url(str(result.url))
        content_hash = sha256(result.excerpt.strip().encode("utf-8")).hexdigest()
        dedupe_key = (canonical_url, content_hash)
        if dedupe_key in known:
            continue
        known.add(dedupe_key)
        evidence_id = uuid5(task_id, f"{canonical_url}|{content_hash}")
        normalized.append(
            EvidenceItem(
                id=evidence_id,
                task_id=task_id,
                subquestion_id=subquestion_id,
                url=result.url,
                canonical_url=TypeAdapter(HttpUrl).validate_python(canonical_url),
                title=result.title,
                excerpt=result.excerpt.strip(),
                content_hash=content_hash,
                provider_metadata={
                    "provider": result.provider,
                    "query": result.query,
                    "rank": result.rank,
                    **result.metadata,
                },
            )
        )

    return tuple(normalized)
