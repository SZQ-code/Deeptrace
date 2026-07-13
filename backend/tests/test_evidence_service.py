from hashlib import sha256
from uuid import uuid4

from deeptrace.providers import SearchResult
from deeptrace.services.evidence import canonicalize_url, normalize_search_results


def test_canonicalize_url_normalizes_host_query_and_fragment() -> None:
    assert (
        canonicalize_url("HTTPS://Example.COM/docs?b=2&a=1#section")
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
