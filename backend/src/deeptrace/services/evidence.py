"""Deterministic search-result normalization and evidence deduplication."""

from __future__ import annotations

from datetime import UTC, datetime
from hashlib import sha256
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from uuid import UUID, uuid5

from pydantic import HttpUrl, TypeAdapter

from deeptrace.domain.models import EvidenceItem, SourceType
from deeptrace.providers.base import SearchResult

TRACKING_QUERY_KEYS = {
    "fbclid",
    "gclid",
    "mc_cid",
    "mc_eid",
    "ref",
    "referrer",
}


def canonicalize_url(url: str) -> str:
    parsed = urlsplit(url)
    filtered_query = [
        (key, value)
        for key, value in parse_qsl(parsed.query, keep_blank_values=True)
        if not key.lower().startswith("utm_") and key.lower() not in TRACKING_QUERY_KEYS
    ]
    normalized_query = urlencode(sorted(filtered_query))
    normalized_path = parsed.path or "/"
    host = (parsed.hostname or "").lower()
    port = parsed.port
    normalized_netloc = host
    if port is not None and not (
        (parsed.scheme.lower() == "http" and port == 80)
        or (parsed.scheme.lower() == "https" and port == 443)
    ):
        normalized_netloc = f"{host}:{port}"
    return urlunsplit(
        (
            parsed.scheme.lower(),
            normalized_netloc,
            normalized_path,
            normalized_query,
            "",
        )
    )


def classify_source_type(url: str, metadata: dict[str, object]) -> SourceType:
    explicit = metadata.get("source_type")
    if isinstance(explicit, str):
        try:
            return SourceType(explicit.upper())
        except ValueError:
            pass
    host = (urlsplit(url).hostname or "").lower()
    segments = set(host.split("."))
    if "gov" in segments or host.endswith(".gov"):
        return SourceType.OFFICIAL
    if {"edu", "ac"} & segments or host in {"arxiv.org", "doi.org", "pubmed.ncbi.nlm.nih.gov"}:
        return SourceType.ACADEMIC
    if metadata.get("topic") == "news":
        return SourceType.NEWS
    return SourceType.OTHER


def parse_published_at(metadata: dict[str, object]) -> datetime | None:
    value = metadata.get("published_date")
    if not isinstance(value, str) or not value.strip():
        return None
    normalized = value.strip().replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed


def normalize_search_results(
    *,
    task_id: UUID,
    subquestion_id: str,
    results: tuple[SearchResult, ...],
    existing: tuple[EvidenceItem, ...] = (),
) -> tuple[EvidenceItem, ...]:
    known_urls = {str(item.canonical_url) for item in existing}
    known_hashes = {item.content_hash for item in existing}
    normalized: list[EvidenceItem] = []

    for result in results:
        canonical_url = canonicalize_url(str(result.url))
        content_hash = sha256(result.excerpt.strip().encode("utf-8")).hexdigest()
        if canonical_url in known_urls or content_hash in known_hashes:
            continue
        known_urls.add(canonical_url)
        known_hashes.add(content_hash)
        evidence_id = uuid5(task_id, f"{canonical_url}|{content_hash}")
        normalized.append(
            EvidenceItem(
                id=evidence_id,
                task_id=task_id,
                subquestion_id=subquestion_id,
                url=result.url,
                canonical_url=TypeAdapter(HttpUrl).validate_python(canonical_url),
                title=result.title,
                published_at=parse_published_at(result.metadata),
                source_type=classify_source_type(canonical_url, result.metadata),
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
