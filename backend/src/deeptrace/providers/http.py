"""Shared async JSON transport with bounded provider retries."""

from __future__ import annotations

import asyncio
import random
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from typing import Any

import httpx

from deeptrace.providers.base import ProviderError

Sleeper = Callable[[float], Awaitable[None]]
RandomValue = Callable[[], float]


@dataclass(frozen=True, slots=True)
class RetryPolicy:
    max_attempts: int = 3
    base_delay_seconds: float = 0.5
    max_delay_seconds: float = 8.0
    jitter_ratio: float = 0.2


class JsonHttpClient:
    """Post JSON without leaking response bodies or credentials into errors."""

    def __init__(
        self,
        client: httpx.AsyncClient,
        *,
        provider_name: str,
        retry_policy: RetryPolicy | None = None,
        sleeper: Sleeper = asyncio.sleep,
        random_value: RandomValue = random.random,
        max_response_bytes: int = 4_000_000,
    ) -> None:
        self._client = client
        self._provider_name = provider_name
        self._policy = retry_policy or RetryPolicy()
        self._sleeper = sleeper
        self._random_value = random_value
        self._max_response_bytes = max_response_bytes

    async def post(
        self,
        url: str,
        *,
        headers: Mapping[str, str],
        payload: Mapping[str, Any],
    ) -> dict[str, Any]:
        last_error: ProviderError | None = None
        for attempt in range(1, self._policy.max_attempts + 1):
            try:
                response = await self._client.post(url, headers=headers, json=payload)
            except httpx.RequestError as error:
                last_error = ProviderError(
                    f"{self._provider_name} request timed out or could not connect",
                    code="provider_network_error",
                    retryable=True,
                )
                if attempt >= self._policy.max_attempts:
                    raise last_error from error
                await self._wait(attempt, None)
                continue

            if response.is_success:
                if len(response.content) > self._max_response_bytes:
                    raise ProviderError(
                        f"{self._provider_name} response exceeded the size limit",
                        code="provider_response_too_large",
                        retryable=False,
                    )
                try:
                    value = response.json()
                except ValueError as error:
                    raise ProviderError(
                        f"{self._provider_name} returned invalid JSON",
                        code="invalid_provider_response",
                        retryable=False,
                    ) from error
                if not isinstance(value, dict):
                    raise ProviderError(
                        f"{self._provider_name} returned a non-object JSON response",
                        code="invalid_provider_response",
                        retryable=False,
                    )
                return value

            last_error = self._status_error(response)
            if not last_error.retryable or attempt >= self._policy.max_attempts:
                raise last_error
            await self._wait(attempt, last_error.retry_after_seconds)

        if last_error is not None:  # pragma: no cover - defensive exhaustiveness
            raise last_error
        raise RuntimeError("provider retry loop ended without a result")  # pragma: no cover

    def _status_error(self, response: httpx.Response) -> ProviderError:
        status = response.status_code
        retry_after = self._retry_after(response.headers.get("retry-after"))
        if status in {401, 403}:
            code, retryable = "provider_authentication_failed", False
        elif status == 402:
            code, retryable = "provider_balance_exhausted", False
        elif status == 429:
            code, retryable = "provider_rate_limited", True
        elif status in {500, 502, 503, 504}:
            code, retryable = "provider_unavailable", True
        elif status in {400, 404, 409, 422}:
            code, retryable = "provider_invalid_request", False
        else:
            code, retryable = "provider_http_error", False
        return ProviderError(
            f"{self._provider_name} request failed with HTTP {status}",
            code=code,
            retryable=retryable,
            retry_after_seconds=retry_after,
        )

    async def _wait(self, attempt: int, retry_after: float | None) -> None:
        if retry_after is not None:
            delay = min(retry_after, self._policy.max_delay_seconds)
        else:
            base = min(
                self._policy.base_delay_seconds * (2 ** (attempt - 1)),
                self._policy.max_delay_seconds,
            )
            jitter = base * self._policy.jitter_ratio * self._random_value()
            delay = min(base + jitter, self._policy.max_delay_seconds)
        await self._sleeper(delay)

    @staticmethod
    def _retry_after(value: str | None) -> float | None:
        if value is None:
            return None
        try:
            parsed = float(value)
        except ValueError:
            return None
        return max(0.0, parsed)
