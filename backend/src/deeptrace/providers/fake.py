"""Deterministic providers for graph, API, and CI tests."""

from __future__ import annotations

from collections import defaultdict, deque
from collections.abc import Iterable, Mapping
from typing import Any

from pydantic import BaseModel

from deeptrace.providers.base import (
    LLMCall,
    ProviderError,
    SearchQuery,
    SearchResult,
    StructuredOutput,
)

ScriptedLLMValue = BaseModel | Mapping[str, Any] | Exception
ScriptedSearchValue = Iterable[SearchResult | Mapping[str, Any]] | Exception


class FakeLLMProvider:
    name = "fake-llm"

    def __init__(self, script: Mapping[str, Iterable[ScriptedLLMValue]]) -> None:
        self._script = {operation: deque(values) for operation, values in script.items()}
        self.calls: list[LLMCall] = []

    async def generate_structured(
        self,
        call: LLMCall,
        response_model: type[StructuredOutput],
    ) -> StructuredOutput:
        self.calls.append(call)
        queue = self._script.get(call.operation)
        if not queue:
            raise ProviderError(
                f"no scripted response for operation {call.operation!r}",
                code="fake_script_exhausted",
                retryable=False,
            )
        value = queue.popleft()
        if isinstance(value, Exception):
            raise value
        if isinstance(value, response_model):
            return value
        return response_model.model_validate(value)


class FakeSearchProvider:
    name = "fake-search"

    def __init__(self, script: Mapping[str, Iterable[ScriptedSearchValue]]) -> None:
        self._script = {query: deque(values) for query, values in script.items()}
        self.calls: list[SearchQuery] = []
        self.call_count_by_query: defaultdict[str, int] = defaultdict(int)

    async def search(self, query: SearchQuery) -> tuple[SearchResult, ...]:
        self.calls.append(query)
        self.call_count_by_query[query.query] += 1
        queue = self._script.get(query.query)
        if not queue:
            raise ProviderError(
                f"no scripted response for search query {query.query!r}",
                code="fake_script_exhausted",
                retryable=False,
            )
        value = queue.popleft()
        if isinstance(value, Exception):
            raise value
        results = tuple(
            result if isinstance(result, SearchResult) else SearchResult.model_validate(result)
            for result in value
        )
        return results[: query.max_results]
