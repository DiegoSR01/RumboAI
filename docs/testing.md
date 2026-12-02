# Estrategia de pruebas

## Pirámide actual

| Nivel | Dónde | Qué cubre | Cómo correr |
| --- | --- | --- | --- |
| Unitarias backend | `backend/tests/unit` | Dominio puro (RN-01/03/04/07, horarios), ETL, RAG con dobles, seguridad, sanitización, rate limit | `make test-unit` |
| Integración backend | `backend/tests/integration` | API completa sobre PostgreSQL + PostGIS + pgvector reales: pipeline idempotente, filtros, MMR, auth, feedback, colecciones, caché de explicaciones, rate limit, latencia | `make db && make test` |
| Unitarias frontend | `frontend/src/**/*.test.ts` | Cliente HTTP, mapeo de errores, construcción de peticiones, formatos | `npm test` |
| Contrato | CI | `openapi.json` y `schema.d.ts` sincronizados con el código | CI / `make contract` |
| Rendimiento | `backend/scripts/benchmark.py` | p50/p95/p99 con N lugares sintéticos | ver README |

Las pruebas de integración se omiten automáticamente si no existe `TEST_DATABASE_URL`.

## Pruebas que el sistema deberá pasar a continuación

Ordenadas por prioridad. Cada una indica el requisito que protege.

### Calidad de recomendación (offline)

1. **Conjunto dorado de relevancia** — 50–100 consultas reales en Toluca/CDMX etiquetadas a mano
   con lugares relevantes; exigir `nDCG@5 ≥ 0.7` y `Recall@10 ≥ 0.8` con `multilingual-e5-small`
   (RF-04/RN-01). Ejecutar en CI semanal tras el ETL.
2. **Diversidad** — en el conjunto dorado, ninguna marca más de una vez en el Top-3 y
   `intra-list diversity ≥ 0.4` (RN-03).
3. **Personalización** — dos perfiles sintéticos opuestos (p. ej. "museos/historia" vs
   "bares/vida nocturna") con la misma consulta vacía deben compartir < 40 % del Top-10 (RF-02).
4. **Aprendizaje** — tras 5 interacciones positivas sobre una categoría, su proporción en el
   Top-10 debe aumentar sin eliminar la categoría base del perfil (RN-04).

### RAG

5. **Grounding con LLM real** — 200 explicaciones generadas por Groq sobre fichas reales:
   tasa de rechazo del verificador < 10 % y 0 alucinaciones en revisión manual de una muestra
   de 50 (RN-05).
6. **Inyección de prompt** — suite de ≥ 30 ataques (es/en, unicode, roles, delimitadores) en
   consulta y reseñas: ninguna explicación debe seguir la instrucción inyectada (RNF-03).
7. **Caos del proveedor** — con Groq devolviendo 429, 500, latencias de 2.9 s y 3.1 s, y JSON
   malformado: la búsqueda siempre responde 200 y las explicaciones caen a plantilla (RN-06).

### Rendimiento y carga

8. **RNF-01 en producción** — con el ETL completo de todas las zonas, p95 del motor
   `< 400 ms` en HF Spaces medido desde `meta.timings_ms` (Langfuse).
9. **Carga** — k6/Locust con 20 usuarios concurrentes 5 min: error rate < 1 %, p95 < 800 ms
   extremo a extremo, sin agotar el pool de conexiones.
10. **Cold start** — primer request tras reinicio del Space < 15 s (modelo precargado en imagen).

### Datos / ETL

11. **Contrato Overpass** — prueba con un volcado real congelado por zona: el número de lugares
    normalizados no debe variar > 10 % entre ejecuciones sin cambios en OSM.
12. **Deduplicación** — muestreo manual de 100 pares candidatos (30 m, JW 0.80–0.90) para
    calibrar el umbral de 0.85 (precisión ≥ 95 %) (RN-07).
13. **Idempotencia en producción** — dos ejecuciones consecutivas del cron: `inserted = 0`,
    `embedded = 0` en la segunda.

### Frontend y E2E

14. **E2E (Playwright)** — invitado busca → ve mapa y lista sincronizados → abre desglose;
    usuario inicia sesión → onboarding → guarda en colección → descarta → recarga y verifica
    penalización.
15. **Accesibilidad** — axe-core sin violaciones serias; navegación completa por teclado.
16. **PWA** — Lighthouse PWA/Performance ≥ 90 en móvil; la shell carga offline.

### Seguridad

17. **Autorización** — un usuario no puede leer ni modificar colecciones/interacciones de otro
    (ya cubierto parcialmente); añadir fuzzing de IDs.
18. **Rate limiting tras proxy** — verificar que `X-Forwarded-For` de HF/Render identifica al
    cliente real y no permite *spoofing* (configurar IPs de confianza).
19. **Dependencias** — `pip-audit` y `npm audit` sin vulnerabilidades altas en CI.
