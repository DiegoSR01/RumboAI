"""Pool de conexiones async (psycopg 3) con filas como dict y soporte del tipo ``vector``."""

from __future__ import annotations

from typing import Any, TypeAlias

import numpy as np
from pgvector.psycopg import register_vector_async
from pgvector.psycopg.vector import VectorBinaryLoader, VectorLoader
from psycopg import AsyncConnection
from psycopg.rows import DictRow, dict_row
from psycopg.types import TypeInfo
from psycopg_pool import AsyncConnectionPool

DbConnection: TypeAlias = AsyncConnection[DictRow]
DbPool: TypeAlias = AsyncConnectionPool[DbConnection]


class _NumpyTextLoader(VectorLoader):
    def load(self, data: Any) -> Any:
        return np.asarray(super().load(data).to_numpy(), dtype=np.float32)  # type: ignore[union-attr]


class _NumpyBinaryLoader(VectorBinaryLoader):
    def load(self, data: Any) -> Any:
        return np.asarray(super().load(data).to_numpy(), dtype=np.float32)  # type: ignore[union-attr]


async def _configure(conn: DbConnection) -> None:
    """Registra ``vector``: se escriben ndarrays y se leen como ``np.ndarray[float32]``."""
    await register_vector_async(conn)
    info = await TypeInfo.fetch(conn, "vector")
    assert info is not None
    conn.adapters.register_loader(info.oid, _NumpyTextLoader)
    conn.adapters.register_loader(info.oid, _NumpyBinaryLoader)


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
