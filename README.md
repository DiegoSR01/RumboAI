# RumboAI · Geo-RAG Recommender

> Recomendador híbrido de restaurantes, cafeterías, museos y puntos de interés que combina
> **consultas geoespaciales exactas (PostGIS)**, **búsqueda semántica (pgvector)** y
> **generación aumentada por recuperación (RAG)** para explicar, sin inventar datos,
> por qué cada lugar encaja con tu perfil y tu contexto.

[![CI](https://github.com/DiegoSR01/RumboAI/actions/workflows/ci.yml/badge.svg)](https://github.com/DiegoSR01/RumboAI/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11%2B-blue)
![Next.js](https://img.shields.io/badge/Next.js-16-black)
![Infra](https://img.shields.io/badge/infra-100%25%20free--tier-success)

### 🌐 Demo en vivo: **[rumbo-ai-three.vercel.app](https://rumbo-ai-three.vercel.app)**

Funciona en **cualquier ciudad del mundo**: eliges un destino (o tu ubicación), y si es la primera
vez que alguien busca ahí, la API lee los lugares de OpenStreetMap al momento, los normaliza,
los vectoriza y los deja listos para las siguientes búsquedas. Entiende intenciones como
“tacos baratos abiertos ahora” o “museo para ir con niños”, y explica por qué cada lugar encaja.
Guardados y gustos funcionan sin cuenta (en el navegador). Frontend en Vercel, API en Render
([`/docs`](https://rumboai-api.onrender.com/docs)) y PostgreSQL + PostGIS + pgvector en Neon.

> La API usa el plan gratuito de Render: tras 15 min sin tráfico se duerme y la primera
> búsqueda puede tardar ~50 s. En la demo se usa el embedder ligero (el modelo e5 requiere
> más de 512 MB de RAM); ver [despliegue](docs/deployment.md).

## ¿Qué lo hace distinto?

| Buscador tradicional | RumboAI |
| --- | --- |
| Ordena por cercanía o estrellas | Puntaje híbrido **S = 0.4·intención + 0.3·cercanía + 0.2·afinidad + 0.1·calidad** con desglose visible |
| Coincidencia por palabras | Embeddings multilingües (`multilingual-e5-small`) + perfil de gustos que aprende de tus interacciones |
| Top-5 = 5 sucursales de la misma cadena | Diversificación **MMR** por marca, cercanía y subcategoría |
| Descripciones genéricas o inventadas | Explicaciones IA **verificadas contra la ficha**: si el modelo menciona un precio u horario que no existe, se descarta |
| Si la IA falla, la página falla | Degradación elegante: timeout de 3 s → explicación por plantilla, sin bloquear resultados |

## Arquitectura

```mermaid
flowchart LR
  FE[Next.js PWA<br/>Leaflet · Tailwind] -->|REST + JWT Supabase| API[FastAPI]
  API --> D[Dominio puro<br/>scoring · MMR · aprendizaje]
  API --> PG[(PostgreSQL<br/>PostGIS + pgvector)]
  API --> LLM[Groq / Ollama]
  API -.-> LF[Langfuse]
  ETL[ETL semanal<br/>GitHub Actions] --> OSM[Overpass / OSM]
  ETL --> WD[Wikidata / Wikipedia]
  ETL --> PG
```

Detalle de capas, flujo de una petición y decisiones (ADRs) en
[`docs/architecture.md`](docs/architecture.md).

## Estructura

```
backend/            FastAPI + ETL (Python 3.11+)
  app/domain/       Reglas de negocio puras: RN-01 scoring, RN-03 MMR, RN-04 aprendizaje, RN-07 dedup
  app/repositories/ SQL parametrizado (psycopg 3 async)
  app/services/     Casos de uso: recomendación, perfil, feedback, colecciones, explicaciones
  app/llm/          Cliente OpenAI-compatible, prompts versionados, verificador de grounding
  app/etl/          Overpass, Wikidata, normalización, pipeline y CLI
  app/api/          Routers, dependencias y composition root
  tests/            Unitarias + integración sobre PostGIS/pgvector reales
frontend/           Next.js 16 (App Router, TS estricto, Tailwind 4, React-Leaflet)
db/                 Imagen PostgreSQL 16 + PostGIS 3.4 + pgvector
docs/               Arquitectura, ADRs, scoring, despliegue, pruebas, roadmap y contrato OpenAPI
```

## Inicio rápido

### Opción A · Docker (todo el stack)

```bash
docker compose up --build                          # db + api + web
docker compose exec api python -m app.etl seed-demo  # datos de demostración
# Web: http://localhost:3000 · API: http://localhost:8000/docs
```

### Opción B · Desarrollo local

```bash
make setup         # venv + npm ci
make db            # PostgreSQL con PostGIS + pgvector en Docker
cp backend/.env.example backend/.env
make seed          # o: make ingest ZONE=toluca_centro (datos reales de OSM)
make api           # http://localhost:8000/docs
make web           # http://localhost:3000
```

> Sin GPU ni descargas: exporta `RUMBO_EMBEDDING_PROVIDER=hashing` para usar el embedder
> determinista y `RUMBO_LLM_PROVIDER=none` para explicaciones por plantilla.
> Para el modelo real: `pip install -e "backend[ml]"`.

## API

| Método | Ruta | Descripción |
| --- | --- | --- |
| `POST` | `/v1/recommendations` | Búsqueda híbrida (invitado o autenticado). Filtros: radio, ciudad completa, categorías, etiquetas, abierto ahora, presupuesto, pesos |
| `POST` | `/v1/recommendations/explanations` | Explicaciones RAG bajo demanda (rate limit por IP) |
| `GET` | `/v1/places/{id}` | Ficha con reseñas y estado "abierto ahora" |
| `GET` | `/v1/catalog` | Opciones para gustos y filtros |
| `GET` | `/v1/geo/search`, `/v1/geo/reverse` | Destinos de todo el mundo (Photon/OSM) |
| `POST` | `/v1/areas/ensure` | Explora bajo demanda una zona aún no cubierta (Overpass → ETL) |
| `GET/PUT` | `/v1/me/profile` | Gustos explícitos (RF-02) |
| `POST/GET` | `/v1/me/interactions` | view · save · visit · dismiss · review (RF-08) |
| `CRUD` | `/v1/me/collections[/{id}/places]` | Colecciones de guardados |
| `GET` | `/health`, `/health/ready` | Liveness / readiness |

Contrato completo: [`docs/api/openapi.json`](docs/api/openapi.json) (los tipos TypeScript del
frontend se generan desde aquí con `make contract`).

## Calidad

- **207 pruebas backend** (unitarias + integración sobre PostGIS/pgvector reales), ~95 % de cobertura;
  **14 pruebas frontend** (Vitest).
- `ruff` + `mypy` estricto en backend; `eslint` + `tsc --strict` en frontend.
- Benchmark RNF-01 con 50 000 lugares sintéticos (`backend/scripts/benchmark.py`):

  | modo | p50 | p95 |
  | --- | --- | --- |
  | radio 5 km | 36 ms | 52 ms |
  | radio 25 km | 178 ms | 205 ms |
  | ciudad completa (HNSW) | 7 ms | 10 ms |

## Documentación

- [Arquitectura y ADRs](docs/architecture.md) · [ADRs](docs/adr/README.md)
- [Motor de scoring](docs/scoring.md)
- [Despliegue free-tier](docs/deployment.md)
- [Estrategia y plan de pruebas](docs/testing.md)
- [Roadmap y escalabilidad](docs/roadmap.md)
- [Especificación original (SRS)](docs/specs/rumbo_ai_specs.md)

## Licencia y datos

Código bajo licencia MIT. Datos de lugares © colaboradores de
[OpenStreetMap](https://www.openstreetmap.org/copyright) (ODbL) y Wikipedia (CC BY-SA).
El comando `seed-demo` usa lugares **ficticios** generados para demostración.
