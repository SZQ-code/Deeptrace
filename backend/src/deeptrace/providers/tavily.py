"""Tavily Search API provider."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, SecretStr, ValidationError

from deeptrace.providers.base import ProviderError, SearchQuery, SearchResult
from deeptrace.providers.http import JsonHttpClient


class _TavilyResult(BaseModel):
    model_config = ConfigDict(extra="ignore")

    title: str = ""
    url: HttpUrl
    content: str = ""
    score: float | None = None
    published_date: str | None = None


class _TavilyResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    results: tuple[_TavilyResult, ...] = Field(default_factory=tuple)
    request_id: str | None = None
    response_time: float | str | None = None


class TavilySearchProvider:
    name = "tavily"

    def __init__(
        self,
        *,
        api_key: SecretStr,
        base_url: str,
        search_depth: str,
        http: JsonHttpClient,
        max_excerpt_chars: int = 6_000,
    ) -> None:
        self._api_key = api_key
        self._endpoint = f"{base_url.rstrip('/')}/search"
        self._search_depth = search_depth
        self._http = http
        self._max_excerpt_chars = max_excerpt_chars

    async def search(self, query: SearchQuery) -> tuple[SearchResult, ...]:
        response = await self._http.post(
            self._endpoint,
            headers={
                "Authorization": f"Bearer {self._api_key.get_secret_value()}",
                "Content-Type": "application/json",
            },
            payload={
                "query": query.query,
                "search_depth": self._search_depth,
                "max_results": query.max_results,
                "include_answer": False,
                "include_raw_content": False,
                "include_images": False,
            },
        )
        try:
            parsed = _TavilyResponse.model_validate(response)
        except ValidationError as error:
            raise ProviderError(
                "tavily returned an invalid search response",
                code="invalid_provider_response",
                retryable=False,
            ) from error

        results: list[SearchResult] = []
        for item in parsed.results[: query.max_results]:
            excerpt = " ".join(item.content.split())[: self._max_excerpt_chars].strip()
            if not excerpt:
                continue
            title = item.title.strip()[:500] or str(item.url)
            metadata: dict[str, Any] = {
                "score": item.score,
                "request_id": parsed.request_id,
                "response_time": parsed.response_time,
            }
            if item.published_date:
                metadata["published_date"] = item.published_date
            results.append(
                SearchResult(
                    provider=self.name,
                    query=query.query,
                    url=item.url,
                    title=title,
                    excerpt=excerpt,
                    rank=len(results) + 1,
                    metadata={key: value for key, value in metadata.items() if value is not None},
                )
            )
        return tuple(results)
