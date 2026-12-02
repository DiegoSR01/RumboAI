# Motor de scoring híbrido

Implementación: [`backend/app/domain/scoring.py`](../backend/app/domain/scoring.py) y
[`mmr.py`](../backend/app/domain/mmr.py). Todos los parámetros viven en
[`core/config.py`](../backend/app/core/config.py) y se pueden ajustar por variable de entorno.

## RN-01 · Fórmula

```
S = (w₁·S_sem + w₂·S_prox + w₃·S_afin + w₄·S_cal) / Σ wᵢ(disponibles) × penalización
```

| Señal | Cálculo | Rango | Ausente cuando |
| --- | --- | --- | --- |
| `S_sem` | coseno(vector de intención, embedding del lugar), normalizado min-max dentro del pool de candidatos | [0,1] | no hay consulta ni perfil |
| `S_prox` | `exp(−ln2 · d / 1500 m)` (vale 0.5 a 1.5 km) | (0,1] | nunca |
| `S_afin` | `0.7 · etiquetas + 0.3 · presupuesto` | [0,1] | no hay etiquetas ni presupuesto |
| `S_cal` | `0.6 · rating bayesiano/5 + 0.4 · completitud de ficha` | [0,1] | nunca |

**Renormalización de pesos.** Si una señal no existe, su peso se reparte entre las demás.
Un invitado sin consulta obtiene `S = (0.3·prox + 0.1·cal)/0.4`, no un 40 % artificialmente
perdido que distorsionaría la comparación con usuarios personalizados.

**Vector de intención.** `normalize(0.7·emb(consulta) + 0.3·perfil)`; si falta uno se usa el otro.

**Afinidad por grupos.** Las etiquetas viven en namespaces con semánticas distintas:

- `category`, `cuisine`, `interest` → *ANY_OF*: basta una coincidencia ("café o museo").
- `diet`, `amenity` → *ALL_OF*: fracción cubierta ("vegano **y** wifi").

**Calidad bayesiana.** `(5·3.5 + n·media)/(5 + n)` evita que un lugar con una sola reseña de 5★
supere a otro con 50 reseñas de 4.6★.

**Penalización por descarte (RF-08).** "No me interesa" multiplica `S` por 0.3 durante 30 días.

## RN-02 · Filtro duro

`ST_DWithin` con índice GIST antes de cualquier cálculo; radio por defecto 5 km (o el del
perfil), máximo 25 km. Modo "ciudad completa" → sin filtro y `ORDER BY embedding <=> q` (HNSW).

## RN-03 · Diversificación MMR

```
MMR(p) = 0.8 · S(p) − 0.2 · max_{s ∈ Top-3} redundancia(p, s)
```

| Relación con un resultado del Top-3 | Redundancia |
| --- | --- |
| Misma marca / cadena | 1.0 |
| A menos de 100 m | 0.5 |
| Misma subcategoría | 0.1 |

La penalización por subcategoría es deliberadamente leve: si alguien busca "cafetería",
recibir cafeterías es lo correcto; sólo desempata a favor de la variedad. La marca sí es
redundancia fuerte (evita "5 sucursales de la misma cadena").

## RN-04 · Aprendizaje implícito

- `base` = embedding de los gustos explícitos (no lo modifican las interacciones).
- `implícito ← normalize((1−η)·implícito + η·lugar)` con η = 0.15 guardar, 0.25 visitado,
  0.30 calificación ≥ 4 (se toma la mayor si coinciden).
- `perfil = normalize(0.6·base + 0.4·implícito)`.

La actualización se hace con `SELECT … FOR UPDATE` para que dos interacciones simultáneas no
se pisen.

## Ajuste de pesos

`POST /v1/recommendations` acepta `weights` para experimentar sin redeploy
(se valida que sumen 1). Para cambiar los valores por defecto:

```bash
RUMBO_WEIGHTS__SEMANTIC=0.5 RUMBO_WEIGHTS__PROXIMITY=0.2 RUMBO_WEIGHTS__AFFINITY=0.2 RUMBO_WEIGHTS__QUALITY=0.1
```
