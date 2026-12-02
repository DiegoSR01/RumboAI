# Arquitectura de RumboAI

RumboAI es un recomendador **Geo-RAG**: combina filtros geoespaciales exactos (PostGIS),
similitud semántica (pgvector) y explicaciones generadas por un LLM fundamentadas
estrictamente en los datos recuperados.

## Vista de componentes

```mermaid
flowchart LR
    subgraph Cliente
      FE[Next.js PWA<br/>React-Leaflet + Tailwind]
    end
    subgraph Backend[FastAPI]
      R[Routers /v1] --> S[Services]
      S --> D[Domain<br/>scoring · MMR · learning]
      S --> REPO[Repositories]
      S --> EMB[Embedder]
      S --> LLM[LLM Explainer<br/>Groq · Ollama]
      S --> TEL[Telemetry<br/>Langfuse]
    end
    subgraph Datos
      PG[(PostgreSQL<br/>PostGIS + pgvector)]
    end
    subgraph ETL[Pipeline ETL · GitHub Actions cron]
      OV[Overpass API] --> N[Normalizar + Dedup RN-07]
      WD[Wikidata / Wikipedia] --> N
      N --> E[Embeddings e5-small] --> U[UPSERT idempotente]
    end
    FE -->|JWT Supabase opcional| R
    FE -->|Auth| SB[Supabase Auth]
    REPO --> PG
    U --> PG
```

## Capas del backend (arquitectura limpia)

| Capa | Paquete | Responsabilidad | Depende de |
| --- | --- | --- | --- |
| API | `app/api` | HTTP, validación Pydantic, auth, rate limiting | services, schemas |
| Servicios | `app/services` | Orquestación de casos de uso | domain, repositories, llm |
| Dominio | `app/domain` | Reglas de negocio **puras** (sin IO): RN-01, RN-03, RN-04, RN-07, horarios | nada |
| Repositorios | `app/repositories` | SQL parametrizado (psycopg 3 async) | db |
| Infraestructura | `app/db`, `app/llm`, `app/services/embeddings.py`, `app/observability` | Pool, migraciones, proveedores externos | config |
| ETL | `app/etl` | Ingesta, normalización, enriquecimiento, vectorización | domain, repositories, embeddings |

El ETL vive dentro del paquete backend a propósito: reutiliza **el mismo** embedder,
la misma deduplicación y el mismo repositorio que la API (DRY), evitando que los
vectores de ingesta y los de consulta diverjan.

## Flujo de una recomendación

1. **Entrada** (`POST /v1/recommendations`): ubicación, radio, filtros y consulta libre.
2. **Sanitización** de la consulta (anti prompt-injection, longitud máxima).
3. **Vector de intención**: `normalize(α·emb(query) + (1-α)·perfil)` con α = 0.7.
4. **Generación de candidatos (1 consulta SQL)**:
   - modo radio → `ST_DWithin` (índice GIST) + similitud `<=>` por fila;
   - modo ciudad completa → `ORDER BY embedding <=> q` (índice HNSW).
5. **Scoring canónico** en `domain/scoring.py` (RN-01) con renormalización de pesos
   cuando una señal no existe (p. ej. invitado sin consulta).
6. **Penalización** de lugares descartados recientemente (RF-08).
7. **Diversificación MMR** (RN-03).
8. **Explicaciones** (opcional): LLM con timeout de 3 s → si falla, plantilla basada en
   etiquetas coincidentes (RN-06). Caché por `(hash_perfil, hash_consulta, lugar)`.

## Decisiones clave

Ver [`docs/adr`](adr/) para el razonamiento de cada decisión.

- ADR-001: Monorepo con backend Python y frontend Next.js.
- ADR-002: SQL plano + psycopg 3 en lugar de ORM para el motor híbrido.
- ADR-003: El score final se calcula en Python, no en SQL.
- ADR-004: Embedder intercambiable (sentence-transformers / hashing determinista).
