"""Environment-backed application settings."""

from functools import lru_cache
from typing import Literal

from pydantic import HttpUrl, SecretStr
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
    tavily_api_key: SecretStr | None = None

    @property
    def llm_configured(self) -> bool:
        return self.llm_provider == "fake" or self.deepseek_api_key is not None

    @property
    def search_configured(self) -> bool:
        return self.search_provider == "fake" or self.tavily_api_key is not None


@lru_cache
def get_settings() -> Settings:
    return Settings()
