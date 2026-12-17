# Despliegue en capas gratuitas (RNF-02)

## Opción rápida · Demo en un solo Space (sin cuentas externas)

[`deploy/huggingface/`](../deploy/huggingface) empaqueta PostgreSQL + PostGIS + pgvector, la
API y el frontend en un único contenedor para Hugging Face Spaces (CPU basic, gratis):

1. Crea un Space **Docker → Blank** y sube sólo `deploy/huggingface/Dockerfile` y
   `deploy/huggingface/README.md` (este último contiene la cabecera YAML del Space).
2. El build clona este repositorio, ingiere OSM + Wikidata de las zonas de `zones.yaml`
   (o datos de demostración si Overpass no responde) y precarga `multilingual-e5-small`.
3. Opcional: secreto `RUMBO_GROQ_API_KEY` para explicaciones con LLM.

El navegador llama a `/api/*` en el mismo origen y Next.js lo reenvía a la API interna
(`API_PROXY_TARGET`). Los datos de usuarios son efímeros (se pierden al reiniciar el Space)
y no hay login: es una demo. Para producción usa la arquitectura de abajo.

## Opción gratuita sin tarjeta · Neon + Render + Vercel

1. **Neon** → proyecto nuevo (PostgreSQL 16). Copia la cadena de conexión.
2. **Render** → New → Blueprint → este repo ([`render.yaml`](../render.yaml)); pega la cadena
   en `RUMBO_DATABASE_URL`. El plan gratuito (512 MB) usa el embedder determinista
   (`hashing`) y la API se duerme tras 15 min sin tráfico (~1 min en despertar).
3. **GitHub** → Settings → Secrets and variables → Actions:
   secreto `RUMBO_DATABASE_URL` y variable `RUMBO_EMBEDDING_PROVIDER=hashing`
   (los lugares deben vectorizarse con el mismo embedder que usa la API).
   Ejecuta el workflow **ETL semanal** a mano para cargar los datos.
4. **Vercel** → importa el repo con *Root Directory* `frontend` y
   `NEXT_PUBLIC_API_URL=https://rumboai-api.onrender.com`.

Para volver al modelo `multilingual-e5-small` basta con un host con ≥ 1 GB de RAM,
`WITH_ML=true`, quitar la variable del repo y re-vectorizar (`python -m app.etl reembed`
tras marcar `needs_reembed`).

## Arquitectura de producción

| Componente | Servicio | Notas |
| --- | --- | --- |
| Base de datos | **Neon** o **Supabase** | PostgreSQL con `postgis` y `vector` |
| API | **Hugging Face Spaces** (Docker, 2 vCPU / 16 GB) o **Render** | Imagen `backend/Dockerfile` |
| Frontend | **Vercel** | Proyecto con raíz `frontend/` |
| Auth | **Supabase Auth** | Correo + OAuth GitHub/Google |
| LLM | **Groq** (free tier) | `llama-3.1-8b-instant` |
| Observabilidad | **Langfuse Cloud** (free tier) | Opcional |
| ETL | **GitHub Actions** | Cron semanal (`.github/workflows/etl.yml`) |

## 1. Base de datos

**Supabase:** Database → Extensions → habilita `postgis` y `vector`.
**Neon:** `CREATE EXTENSION postgis; CREATE EXTENSION vector;` en el SQL editor.

Las migraciones se aplican solas al arrancar la API (o con `python -m app.db.migrate <URL>`).
Usa la cadena con *pooling* (`?sslmode=require`).

## 2. Autenticación (Supabase)

1. Authentication → Providers: habilita Email, GitHub y Google.
2. URL Configuration → Site URL = dominio de Vercel; Redirect URLs = `https://<app>/`, `https://<app>/onboarding`.
3. Project Settings → API:
   - `anon key` y `URL` → variables del frontend.
   - *JWT Secret* (proyectos HS256) → `RUMBO_JWT_SECRET`, **o** JWKS
     `https://<ref>.supabase.co/auth/v1/.well-known/jwks.json` → `RUMBO_JWT_JWKS_URL`.

## 3. API en Hugging Face Spaces

1. Crea un Space tipo **Docker** (CPU basic).
2. Sube el contenido de `backend/` y añade al `README.md` del Space:
   ```yaml
   ---
   title: RumboAI API
   sdk: docker
   app_port: 7860
   ---
   ```
3. Settings → Variables and secrets:

| Variable | Valor |
| --- | --- |
| `RUMBO_ENVIRONMENT` | `production` |
| `RUMBO_DATABASE_URL` | cadena de Neon/Supabase |
| `RUMBO_JWT_SECRET` o `RUMBO_JWT_JWKS_URL` | ver paso 2 |
| `RUMBO_CORS_ORIGINS` | `["https://<tu-app>.vercel.app"]` |
| `RUMBO_GROQ_API_KEY` | clave de console.groq.com |
| `RUMBO_LANGFUSE_PUBLIC_KEY` / `RUMBO_LANGFUSE_SECRET_KEY` | opcional |

**Render** (alternativa): Web Service → Docker → raíz `backend/`, mismas variables y `PORT=10000`.
Con 512 MB de RAM usa `WITH_ML=false` + `RUMBO_EMBEDDING_PROVIDER=hashing` o un plan mayor.

## 4. Frontend en Vercel

Importa el repo, *Root Directory* = `frontend`, y define:

```
NEXT_PUBLIC_API_URL=https://<usuario>-rumboai-api.hf.space
NEXT_PUBLIC_SUPABASE_URL=https://<ref>.supabase.co
NEXT_PUBLIC_SUPABASE_ANON_KEY=<anon key>
```

## 5. ETL programado

Repositorio → Settings → Secrets → Actions → `RUMBO_DATABASE_URL`.
El workflow corre cada lunes; también se puede lanzar a mano con una zona concreta.
Para añadir ciudades edita [`backend/app/etl/zones.yaml`](../backend/app/etl/zones.yaml).

## Checklist post-despliegue

- [ ] `GET /health/ready` devuelve `places > 0` y el modelo esperado.
- [ ] Búsqueda como invitado desde el frontend.
- [ ] Login con GitHub → onboarding → recomendaciones marcadas como "personalizado".
- [ ] Explicaciones con etiqueta "IA" (o "Resumen" si Groq no está configurado).
- [ ] Trazas visibles en Langfuse (si se configuró).
