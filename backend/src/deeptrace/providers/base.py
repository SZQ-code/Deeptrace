"""Vendor-neutral provider protocols used by the research graph."""

from __future__ import annotations

from typing import Any, Protocol, TypeVar
from uuid import UUID

from pydantic import BaseModel, Field, HttpUrl

from deeptrace.domain.models import StrictModel

StructuredOutput = TypeVar("StructuredOutput", bound=BaseModel)


class ProviderError(RuntimeError):
    """Normalized provider failure with explicit retry semantics."""

    def __init__(
        self,
        message: str,
        *,
        code: str,
        retryable: bool,
        retry_after_seconds: float | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.retryable = retryable
        self.retry_after_seconds = retry_after_seconds


class LLMCall(StrictModel):
    operation: str = Field(pattern=r"^[a-z][a-z0-9_]{1,63}$")
    payload: dict[str, Any]
    max_output_tokens: int = Field(default=4_000, ge=100, le=32_000)


class SearchQuery(StrictModel):
    task_id: UUID
    subquestion_id: str = Field(pattern=r"^sq-[a-zA-Z0-9-]+$")
    query: str = Field(min_length=3, max_length=500)
    max_results: int = Field(default=5, ge=1, le=10)


class SearchResult(StrictModel):
    provider: str = Field(min_length=1, max_length=100)
    query: str = Field(min_length=3, max_length=500)
    url: HttpUrl
    title: str = Field(min_length=1, max_length=500)
    excerpt: str = Field(min_length=1, max_length=8_000)
    rank: int = Field(ge=1)
    metadata: dict[str, Any] = Field(default_factory=dict)


class LLMProvider(Protocol):
    name: str

    async def generate_structured(
        self,
        call: LLMCall,
        response_model: type[StructuredOutput],
    ) -> StructuredOutput: ...


class SearchProvider(Protocol):
    name: str

    async def search(self, query: SearchQuery) -> tuple[SearchResult, ...]: ...
