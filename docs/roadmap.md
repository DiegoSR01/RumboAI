# Roadmap, mejoras y escalabilidad

## Mejoras de producto (corto plazo)

- **Precio real.** OSM casi nunca trae precio; hoy la señal de presupuesto queda neutra en la
  mayoría de lugares. Inferir `price_level` desde reseñas de usuarios (votación $/$$/$$$) y
  desde etiquetas de marca conocidas.
- **Isócronas reales.** Sustituir el radio circular por isócronas a pie/auto con OpenRouteService
  (free tier) o Valhalla autoalojado (RF-04 "isócrona aproximada").
- **Re-ranking con cross-encoder.** Aplicar `bge-reranker-v2-m3` sólo al Top-20 para mejorar la
  precisión semántica sin tocar la latencia del filtro.
- **Feedback en el ranking.** Usar la tasa de guardado/visita por lugar como señal de calidad
  colaborativa (con suavizado bayesiano, como el rating).
- **Explicaciones por streaming** (SSE) para mostrar texto a medida que se genera.
- **Horarios completos.** Integrar la librería de referencia de `opening_hours` (festivos, meses).

## Escalar técnicamente

| Cuello de botella | Señal | Acción |
| --- | --- | --- |
| Radios grandes (≥ 25 km) escanean todo el radio | p95 > 300 ms en `candidates` | pgvector ≥ 0.8 con `hnsw.iterative_scan = relaxed_order` + filtro espacial, o particionar `places` por ciudad |
| Rate limit y caché en memoria por réplica | > 1 réplica | Mover `SlidingWindowLimiter` y `TTLCache` a Redis (Upstash free tier) — misma interfaz |
| Embedding de consulta en CPU | p95 `embedding` > 50 ms | Caché LRU de consultas frecuentes; cuantizar el modelo a ONNX/int8 |
| Cuota del LLM | 429 frecuentes | Pre-generar explicaciones de lugares populares en el ETL; fallback a Gemini free tier |
| Volumen de interacciones | tabla > 10 M filas | Particionar `user_interactions` por mes; vista materializada de agregados |
| Nuevas ciudades | más zonas en `zones.yaml` | ETL en matriz por zona en GitHub Actions; columna `city` para filtros/particiones |

**Cambiar de modelo de embeddings** (p. ej. a 768 d): nueva migración con la columna
`vector(768)`, desplegar con `RUMBO_EMBEDDING_DIM=768`, marcar `needs_reembed = TRUE` y
ejecutar `python -m app.etl reembed`. El embedder valida la dimensión al arrancar.

## Evolución de arquitectura

1. **Worker asíncrono** (Arq/Celery + Redis) para re-embeddings inmediatos tras reseñas en lugar
   de esperar al cron.
2. **Feature store ligero**: tabla de señales precalculadas por lugar (popularidad, ratio de
   descartes) que el scoring lee junto con los candidatos.
3. **Experimentación**: pesos por cohorte (A/B) registrados en Langfuse; el API ya acepta pesos
   por petición.
4. **Learning-to-rank**: con suficientes interacciones, entrenar un LightGBM ranker sobre las
   cuatro señales + contexto (hora, día) y usarlo como capa sobre RN-01.
5. **App móvil**: el contrato OpenAPI permite generar clientes (Kotlin/Swift) automáticamente.
