"""FastAPI application factory."""

from typing import Literal

from fastapi import APIRouter, FastAPI
from pydantic import BaseModel, ConfigDict

from deeptrace import __version__
from deeptrace.core.settings import Settings, get_settings


class ProviderHealth(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider: str
    status: Literal["ready", "missing_credentials"]


class HealthResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["ok"] = "ok"
    service: str = "deeptrace-api"
    version: str
    environment: str
    llm: ProviderHealth
    search: ProviderHealth


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved_settings = settings or get_settings()
    app = FastAPI(
        title="DeepTrace API",
        version=__version__,
        description="API for controllable, evidence-grounded deep research agents.",
    )
    router = APIRouter(prefix="/api/v1")

    @router.get("/health", response_model=HealthResponse, tags=["system"])
    async def health() -> HealthResponse:
        return HealthResponse(
            version=__version__,
            environment=resolved_settings.environment,
            llm=ProviderHealth(
                provider=resolved_settings.llm_provider,
                status="ready" if resolved_settings.llm_configured else "missing_credentials",
            ),
            search=ProviderHealth(
                provider=resolved_settings.search_provider,
                status="ready" if resolved_settings.search_configured else "missing_credentials",
            ),
        )

    app.include_router(router)
    return app


app = create_app()
