from hashlib import sha256
from uuid import uuid4

from deeptrace.domain.models import SourceType
from deeptrace.providers import SearchResult
from deeptrace.services.evidence import canonicalize_url, normalize_search_results


def test_canonicalize_url_normalizes_host_query_and_fragment() -> None:
    assert (
        canonicalize_url("HTTPS://Example.COM/docs?b=2&a=1#section")
        == "https://example.com/docs?a=1&b=2"
    )


def test_canonicalize_url_removes_tracking_and_default_port() -> None:
    assert (
        canonicalize_url(
            "https://Example.COM:443/docs?utm_source=newsletter&b=2&fbclid=ignored&a=1"
        )
        == "https://example.com/docs?a=1&b=2"
    )


def test_normalization_is_deterministic_and_deduplicates() -> None:
    task_id = uuid4()
    excerpt = "Checkpointing persists the graph state."
    result = SearchResult(
        provider="fake-search",
        query="persistence",
        url="https://example.com/docs?b=2&a=1#section",
        title="Persistence",
        excerpt=excerpt,
        rank=1,
    )
    first = normalize_search_results(
        task_id=task_id,
        subquestion_id="sq-persistence",
        results=(result,),
    )
    second = normalize_search_results(
        task_id=task_id,
        subquestion_id="sq-persistence",
        results=(result,),
        existing=first,
    )

    assert len(first) == 1
    assert second == ()
    assert first[0].content_hash == sha256(excerpt.encode()).hexdigest()
    assert str(first[0].canonical_url) == "https://example.com/docs?a=1&b=2"


def test_normalization_deduplicates_mirrored_content_and_classifies_sources() -> None:
    task_id = uuid4()
    excerpt = "The agency publishes an official research standard."
    official = SearchResult(
        provider="tavily",
        query="official standard",
        url="https://agency.gov/standard?utm_medium=search",
        title="Official standard",
        excerpt=excerpt,
        rank=1,
        metadata={"published_date": "2026-07-13"},
    )
    mirror = SearchResult(
        provider="tavily",
        query="official standard",
        url="https://mirror.example/standard",
        title="Mirrored standard",
        excerpt=excerpt,
        rank=2,
    )

    normalized = normalize_search_results(
        task_id=task_id,
        subquestion_id="sq-standard",
        results=(official, mirror),
    )

    assert len(normalized) == 1
    assert normalized[0].source_type is SourceType.OFFICIAL
    assert normalized[0].published_at is not None
    assert normalized[0].published_at.isoformat() == "2026-07-13T00:00:00+00:00"
    assert str(normalized[0].canonical_url) == "https://agency.gov/standard"
