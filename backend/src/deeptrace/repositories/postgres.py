"""PostgreSQL snapshot and append-only event repository."""

from __future__ import annotations

from typing import Any, cast
from uuid import UUID

from psycopg.types.json import Jsonb
from psycopg_pool import AsyncConnectionPool

from deeptrace.graph.contracts import ResearchState


class PostgresTaskRepository:
    def __init__(self, pool: AsyncConnectionPool[Any]) -> None:
        self._pool = pool

    async def setup(self) -> None:
        async with self._pool.connection() as connection:
            cursor = await connection.execute(
                "SELECT to_regclass('public.research_tasks'), to_regclass('public.run_events')"
            )
            row = await cursor.fetchone()
        if row is None or row[0] is None or row[1] is None:
            raise RuntimeError(
                "database schema is not migrated; run `python -m alembic upgrade head`"
            )

    async def save_state(self, state: ResearchState) -> None:
        task = state["task"]
        task_id = UUID(str(task["id"]))
        async with self._pool.connection() as connection, connection.transaction():
            await connection.execute(
                """
                    INSERT INTO research_tasks (
                        id, question, status, state, created_at, updated_at
                    ) VALUES (%s, %s, %s, %s, %s, %s)
                    ON CONFLICT (id) DO UPDATE SET
                        question = EXCLUDED.question,
                        status = EXCLUDED.status,
                        state = EXCLUDED.state,
                        updated_at = EXCLUDED.updated_at
                    """,
                (
                    task_id,
                    str(cast(dict[str, object], task["request"])["question"]),
                    str(task["status"]),
                    Jsonb(state),
                    task["created_at"],
                    task["updated_at"],
                ),
            )
            for event in state["events"]:
                await connection.execute(
                    """
                        INSERT INTO run_events (
                            id, task_id, sequence, event_type, actor, summary, payload, created_at
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (task_id, sequence) DO NOTHING
                        """,
                    (
                        UUID(str(event["id"])),
                        task_id,
                        int(event["sequence"]),
                        str(event["event_type"]),
                        str(event["actor"]),
                        str(event["summary"]),
                        Jsonb(event.get("payload", {})),
                        event["created_at"],
                    ),
                )

    async def get_state(self, task_id: UUID) -> ResearchState | None:
        async with self._pool.connection() as connection:
            cursor = await connection.execute(
                "SELECT state FROM research_tasks WHERE id = %s",
                (task_id,),
            )
            row = await cursor.fetchone()
        if row is None:
            return None
        return cast(ResearchState, row[0])

    async def list_states(self) -> tuple[ResearchState, ...]:
        async with self._pool.connection() as connection:
            cursor = await connection.execute(
                "SELECT state FROM research_tasks ORDER BY created_at DESC"
            )
            rows = await cursor.fetchall()
        return tuple(cast(ResearchState, row[0]) for row in rows)

    async def list_events(
        self,
        task_id: UUID,
        *,
        after_sequence: int = 0,
    ) -> tuple[dict[str, object], ...]:
        async with self._pool.connection() as connection:
            cursor = await connection.execute(
                """
                SELECT id, task_id, sequence, event_type, actor, summary, payload, created_at
                FROM run_events
                WHERE task_id = %s AND sequence > %s
                ORDER BY sequence
                """,
                (task_id, after_sequence),
            )
            rows = await cursor.fetchall()
        return tuple(
            {
                "id": str(row[0]),
                "task_id": str(row[1]),
                "sequence": row[2],
                "event_type": row[3],
                "actor": row[4],
                "summary": row[5],
                "payload": row[6],
                "created_at": row[7].isoformat(),
            }
            for row in rows
        )


def create_postgres_pool(database_url: str) -> AsyncConnectionPool[Any]:
    return AsyncConnectionPool(
        conninfo=database_url,
        min_size=1,
        max_size=5,
        open=False,
        kwargs={"autocommit": True},
    )
