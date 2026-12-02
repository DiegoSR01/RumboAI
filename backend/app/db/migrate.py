"""Runner de migraciones SQL versionadas.

Aplica en orden los archivos ``migrations/NNN_*.sql`` que aún no estén registrados en
``schema_migrations``. Cada archivo corre en su propia transacción y el proceso completo
está protegido con un *advisory lock* para que dos réplicas no migren a la vez.

Uso: ``python -m app.db.migrate [DATABASE_URL]``
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path

import psycopg

from app.core.config import get_settings

log = logging.getLogger(__name__)

MIGRATIONS_DIR = Path(__file__).parent / "migrations"
_LOCK_ID = 7_201_955  # arbitrario pero estable


def pending_files(applied: set[str]) -> list[Path]:
    return [p for p in sorted(MIGRATIONS_DIR.glob("*.sql")) if p.stem not in applied]


def migrate(database_url: str) -> list[str]:
    """Aplica migraciones pendientes y devuelve los nombres aplicados."""
    applied_now: list[str] = []
    with psycopg.connect(database_url, autocommit=True) as conn:
        conn.execute("SELECT pg_advisory_lock(%s)", (_LOCK_ID,))
        try:
            conn.execute(
                """CREATE TABLE IF NOT EXISTS schema_migrations (
                       version TEXT PRIMARY KEY,
                       applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW())"""
            )
            rows = conn.execute("SELECT version FROM schema_migrations").fetchall()
            for path in pending_files({r[0] for r in rows}):
                with conn.transaction():
                    conn.execute(path.read_text(encoding="utf-8"))  # type: ignore[call-overload]
                    conn.execute(
                        "INSERT INTO schema_migrations (version) VALUES (%s)", (path.stem,)
                    )
                log.info("migration applied", extra={"version": path.stem})
                applied_now.append(path.stem)
        finally:
            conn.execute("SELECT pg_advisory_unlock(%s)", (_LOCK_ID,))
    return applied_now


if __name__ == "__main__":
    logging.basicConfig(level="INFO")
    url = sys.argv[1] if len(sys.argv) > 1 else get_settings().database_url
    done = migrate(url)
    print(f"Migraciones aplicadas: {done or 'ninguna (al día)'}")
