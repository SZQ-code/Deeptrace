"""Explicit provider sentinels for a selected provider with missing credentials."""

from __future__ import annotations

from deeptrace.providers.base import (
    LLMCall,
    ProviderError,
    SearchQuery,
    SearchResult,
    StructuredOutput,
)


class UnavailableLLMProvider:
    name = "unavailable-llm"

    def __init__(self, message: str) -> None:
        self._message = message

    async def generate_structured(
        self,
        call: LLMCall,
        response_model: type[StructuredOutput],
    ) -> StructuredOutput:
        del call, response_model
        raise ProviderError(
            self._message,
            code="provider_not_configured",
            retryable=False,
        )


class UnavailableSearchProvider:
    name = "unavailable-search"

    def __init__(self, message: str) -> None:
        self._message = message

    async def search(self, query: SearchQuery) -> tuple[SearchResult, ...]:
        del query
        raise ProviderError(
            self._message,
            code="provider_not_configured",
            retryable=False,
        )
