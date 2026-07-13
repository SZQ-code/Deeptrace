"""Environment-backed application settings."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, HttpUrl, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=("../.env", ".env"),
        env_prefix="DEEPTRACE_",
        extra="ignore",
    )

    environment: Literal["development", "test", "production"] = "development"
    llm_provider: Literal["fake", "deepseek"] = "fake"
    search_provider: Literal["fake", "tavily"] = "fake"
    database_backend: Literal["memory", "postgres"] = "memory"
    database_url: str = "postgresql://deeptrace:deeptrace@127.0.0.1:5432/deeptrace"
    deepseek_api_key: SecretStr | None = None
    deepseek_base_url: HttpUrl = HttpUrl("https://api.deepseek.com")
    deepseek_model: str = Field(default="deepseek-v4-flash", min_length=3, max_length=100)
    tavily_api_key: SecretStr | None = None
    tavily_base_url: HttpUrl = HttpUrl("https://api.tavily.com")
    tavily_search_depth: Literal["basic", "advanced", "fast", "ultra-fast"] = "basic"
    provider_timeout_seconds: float = Field(default=60, ge=1, le=600)
    provider_max_attempts: int = Field(default=3, ge=1, le=5)
    provider_backoff_base_seconds: float = Field(default=0.5, ge=0, le=30)
    search_concurrency: int = Field(default=4, ge=1, le=10)

    @property
    def llm_configured(self) -> bool:
        return self.llm_provider == "fake" or self.deepseek_api_key is not None

    @property
    def search_configured(self) -> bool:
        return self.search_provider == "fake" or self.tavily_api_key is not None

    @property
    def provider_configuration_errors(self) -> tuple[str, ...]:
        errors: list[str] = []
        if not self.llm_configured:
            errors.append("DeepSeek is selected but DEEPTRACE_DEEPSEEK_API_KEY is not configured")
        if not self.search_configured:
            errors.append("Tavily is selected but DEEPTRACE_TAVILY_API_KEY is not configured")
        return tuple(errors)


@lru_cache
def get_settings() -> Settings:
    return Settings()
