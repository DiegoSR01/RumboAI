# RumboAI · Backend

API FastAPI + pipeline ETL. Ver el [README principal](../README.md) y
[`docs/architecture.md`](../docs/architecture.md).

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev,observability]"      # + ".[ml]" para multilingual-e5-small
python -m app.db.migrate                    # aplica migraciones
python -m app.etl seed-demo                 # datos ficticios (sin red)
python -m app.etl ingest --zone toluca_centro
uvicorn app.main:app --reload               # http://localhost:8000/docs
pytest                                      # TEST_DATABASE_URL para integración
```

Configuración: variables `RUMBO_*` (ver `.env.example` y `app/core/config.py`).
