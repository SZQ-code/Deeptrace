"""FastAPI application factory and runtime lifespan."""

from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager
from typing import Any, Literal

import httpx
from fastapi import APIRouter, FastAPI
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from pydantic import BaseModel, ConfigDict

from deeptrace import __version__
from deeptrace.api.tasks import router as task_router
from deeptrace.core.settings import Settings, get_settings
from deeptrace.graph.workflow import build_research_graph
from deeptrace.providers.factory import build_provider_bundle
from deeptrace.repositories.base import TaskRepository
from deeptrace.repositories.memory import InMemoryTaskRepository
from deeptrace.repositories.postgres import PostgresTaskRepository, create_postgres_pool
from deeptrace.services.task_runner import ResearchTaskRunner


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


def create_app(
    settings: Settings | None = None,
    *,
    task_runner: ResearchTaskRunner | None = None,
) -> FastAPI:
    resolved_settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if task_runner is not None:
            app.state.task_runner = task_runner
            yield
            return
        async with AsyncExitStack() as stack:
            repository: TaskRepository
            checkpointer: Any
            if resolved_settings.database_backend == "postgres":
                pool = create_postgres_pool(resolved_settings.database_url)
                await pool.open(wait=True)
                stack.push_async_callback(pool.close)
                repository = PostgresTaskRepository(pool)
                checkpointer = await stack.enter_async_context(
                    AsyncPostgresSaver.from_conn_string(resolved_settings.database_url)
                )
                await checkpointer.setup()
            else:
                repository = InMemoryTaskRepository()
                checkpointer = InMemorySaver()
            await repository.setup()
            provider_client = await stack.enter_async_context(
                httpx.AsyncClient(
                    timeout=httpx.Timeout(resolved_settings.provider_timeout_seconds),
                    follow_redirects=False,
                )
            )
            providers = build_provider_bundle(resolved_settings, provider_client)
            graph = build_research_graph(
                llm=providers.llm,
                search=providers.search,
                checkpointer=checkpointer,
                max_concurrent_searches=resolved_settings.search_concurrency,
            )
            runner = ResearchTaskRunner(graph=graph, repository=repository)
            app.state.task_runner = runner
            if providers.ready:
                await runner.recover_incomplete()
            try:
                yield
            finally:
                await runner.close()

    app = FastAPI(
        title="DeepTrace API",
        version=__version__,
        description="API for controllable, evidence-grounded deep research agents.",
        lifespan=lifespan,
    )
    errors = resolved_settings.provider_configuration_errors
    app.state.provider_configuration_error = (
        "; ".join(errors) + ". Set the missing environment variable(s) and restart the API."
        if errors
        else None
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
    app.include_router(task_router, prefix="/api/v1")
    return app


app = create_app()
