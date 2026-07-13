"""Runtime provider construction from validated settings."""

from __future__ import annotations

from dataclasses import dataclass

import httpx

from deeptrace.core.settings import Settings
from deeptrace.providers.base import LLMProvider, SearchProvider
from deeptrace.providers.deepseek import DeepSeekLLMProvider
from deeptrace.providers.demo import DemoLLMProvider, DemoSearchProvider
from deeptrace.providers.http import JsonHttpClient, RetryPolicy
from deeptrace.providers.tavily import TavilySearchProvider
from deeptrace.providers.unavailable import UnavailableLLMProvider, UnavailableSearchProvider


@dataclass(frozen=True, slots=True)
class ProviderBundle:
    llm: LLMProvider
    search: SearchProvider
    configuration_errors: tuple[str, ...]

    @property
    def ready(self) -> bool:
        return not self.configuration_errors


def build_provider_bundle(settings: Settings, client: httpx.AsyncClient) -> ProviderBundle:
    retry_policy = RetryPolicy(
        max_attempts=settings.provider_max_attempts,
        base_delay_seconds=settings.provider_backoff_base_seconds,
    )
    errors = settings.provider_configuration_errors

    if settings.llm_provider == "fake":
        llm: LLMProvider = DemoLLMProvider()
    elif settings.deepseek_api_key is None:
        llm = UnavailableLLMProvider(errors[0])
    else:
        llm = DeepSeekLLMProvider(
            api_key=settings.deepseek_api_key,
            base_url=str(settings.deepseek_base_url),
            model=settings.deepseek_model,
            http=JsonHttpClient(
                client,
                provider_name="deepseek",
                retry_policy=retry_policy,
            ),
        )

    if settings.search_provider == "fake":
        search: SearchProvider = DemoSearchProvider()
    elif settings.tavily_api_key is None:
        message = next(item for item in errors if item.startswith("Tavily"))
        search = UnavailableSearchProvider(message)
    else:
        search = TavilySearchProvider(
            api_key=settings.tavily_api_key,
            base_url=str(settings.tavily_base_url),
            search_depth=settings.tavily_search_depth,
            http=JsonHttpClient(
                client,
                provider_name="tavily",
                retry_policy=retry_policy,
            ),
        )

    return ProviderBundle(llm=llm, search=search, configuration_errors=errors)
