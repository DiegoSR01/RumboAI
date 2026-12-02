"""Pool de conexiones async (psycopg 3) con filas como dict y soporte del tipo ``vector``."""

from __future__ import annotations

from typing import TypeAlias

from pgvector.psycopg import register_vector_async
from psycopg import AsyncConnection
from psycopg.rows import DictRow, dict_row
from psycopg_pool import AsyncConnectionPool

DbConnection: TypeAlias = AsyncConnection[DictRow]
DbPool: TypeAlias = AsyncConnectionPool[DbConnection]


async def _configure(conn: DbConnection) -> None:
    await register_vector_async(conn)


def create_pool(database_url: str, *, min_size: int = 1, max_size: int = 10) -> DbPool:
    """Crea el pool sin abrirlo (se abre en el *lifespan* de la app o en el ETL)."""
    return AsyncConnectionPool(
        conninfo=database_url,
        connection_class=DbConnection,
        min_size=min_size,
        max_size=max_size,
        configure=_configure,
        open=False,
        kwargs={"autocommit": True, "row_factory": dict_row},
    )
