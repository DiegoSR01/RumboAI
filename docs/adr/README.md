# Architecture Decision Records

## ADR-001 · Monorepo `backend/` + `frontend/`
**Contexto:** proyecto con dos runtimes (Python para ML/geo, TypeScript para UI).
**Decisión:** un solo repositorio con carpetas independientes, cada una con su
tooling y su job de CI. **Consecuencia:** cambios de contrato API↔UI viajan en un
mismo PR; los despliegues siguen siendo independientes (Vercel / HF Spaces).

## ADR-002 · SQL parametrizado con psycopg 3 (sin ORM)
**Contexto:** el núcleo del sistema es una consulta que mezcla PostGIS y pgvector,
donde el control exacto del plan (índices GIST/HNSW) define si cumplimos RNF-01 (<400 ms).
**Decisión:** repositorios con SQL explícito y parámetros enlazados, pool async.
**Consecuencia:** consultas auditables y optimizables con `EXPLAIN`; a cambio, el
mapeo a modelos se hace a mano (acotado a la capa `repositories`).

## ADR-003 · El score final vive en el dominio Python
**Contexto:** RN-01 combina señales que en parte vienen de SQL (distancia, coseno)
y en parte de lógica de negocio (afinidad de etiquetas, presupuesto, calidad bayesiana).
**Decisión:** SQL sólo filtra (RN-02) y pre-ordena un *pool* de candidatos; la fórmula
canónica está en `app/domain/scoring.py`. **Consecuencia:** una sola implementación de
la fórmula (DRY), 100 % testeable sin base de datos; el costo es transferir ~200 filas.

## ADR-004 · Embedder intercambiable
**Contexto:** `multilingual-e5-small` requiere ~500 MB (torch) y descarga de modelo;
CI y tests no deben depender de red ni GPU.
**Decisión:** protocolo `Embedder` con dos implementaciones: `SentenceTransformerEmbedder`
(producción) y `HashingEmbedder` (n-gramas con hashing, determinista, sin dependencias).
**Consecuencia:** tests reproducibles; cambiar de modelo es una variable de entorno
(si cambia la dimensión, se crea una migración nueva y se re-vectoriza con el ETL).

## ADR-005 · Explicaciones fuera de la ruta crítica
**Contexto:** RNF-01 exige <400 ms para el motor; un LLM tarda 300 ms–3 s.
**Decisión:** `explain=false` por defecto; el frontend pinta resultados y luego pide
`/v1/recommendations/explanations`. Timeout duro de 3 s y plantilla de respaldo (RN-06).
**Consecuencia:** la UI nunca se bloquea por la IA; la IA es una mejora progresiva.
