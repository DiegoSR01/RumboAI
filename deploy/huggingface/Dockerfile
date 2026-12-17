# syntax=docker/dockerfile:1.7
# RumboAI en un solo contenedor para Hugging Face Spaces (Docker, CPU basic, puerto 7860):
#   PostgreSQL 16 + PostGIS + pgvector  ·  API FastAPI (multilingual-e5-small)  ·  Next.js
#
# El Space sólo necesita ESTE archivo y su README: el código se clona desde GitHub.
# Los datos (OSM + Wikidata) se ingieren durante el build y quedan dentro de la imagen;
# cada rebuild del Space refresca los lugares. Las interacciones de usuarios son efímeras.
#
# Build local:  docker build -t rumbo-space deploy/huggingface && docker run -p 7860:7860 rumbo-space

ARG REPO_URL=https://github.com/DiegoSR01/RumboAI.git
ARG REPO_REF=master

# --------------------------------------------------------------------------- código
FROM alpine/git:latest AS source
ARG REPO_URL
ARG REPO_REF
# El último commit de la rama invalida la caché: cada rebuild del Space clona código fresco.
ADD https://api.github.com/repos/DiegoSR01/RumboAI/git/refs/heads/${REPO_REF} /tmp/ref.json
RUN git clone --depth 1 --branch "${REPO_REF}" "${REPO_URL}" /src

# --------------------------------------------------------------------------- frontend
FROM node:22-bookworm-slim AS web
WORKDIR /web
COPY --from=source /src/frontend/package.json /src/frontend/package-lock.json ./
RUN npm ci
COPY --from=source /src/frontend ./
ENV NEXT_TELEMETRY_DISABLED=1 \
    NEXT_PUBLIC_API_URL=/api \
    API_PROXY_TARGET=http://127.0.0.1:8000
RUN npm run build

# --------------------------------------------------------------------------- runtime
FROM python:3.12-slim-bookworm

# PostgreSQL 16 + PostGIS + pgvector desde el repositorio oficial PGDG.
RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates gnupg \
 && install -d /usr/share/postgresql-common/pgdg \
 && curl -fsSL -o /usr/share/postgresql-common/pgdg/apt.postgresql.org.asc https://www.postgresql.org/media/keys/ACCC4CF8.asc \
 && echo "deb [signed-by=/usr/share/postgresql-common/pgdg/apt.postgresql.org.asc] https://apt.postgresql.org/pub/repos/apt bookworm-pgdg main" > /etc/apt/sources.list.d/pgdg.list \
 && apt-get update && apt-get install -y --no-install-recommends \
      postgresql-16 postgresql-16-postgis-3 postgresql-16-pgvector \
 && rm -rf /var/lib/apt/lists/*

# Node (sólo el binario) para servir el build standalone de Next.js.
COPY --from=web /usr/local/bin/node /usr/local/bin/node

# Hugging Face ejecuta los Spaces con el usuario 1000.
RUN useradd --create-home --uid 1000 user
ENV HOME=/home/user \
    PATH=/opt/venv/bin:/usr/lib/postgresql/16/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    HF_HOME=/home/user/.cache/huggingface \
    PGDATA=/home/user/pgdata \
    RUMBO_ENVIRONMENT=production \
    RUMBO_DATABASE_URL=postgresql://rumbo@127.0.0.1:5432/rumbo \
    RUMBO_EMBEDDING_PROVIDER=sentence-transformers \
    RUMBO_LLM_PROVIDER=groq \
    RUMBO_LOG_LEVEL=INFO

COPY --from=source --chown=user:user /src/backend /app/backend
COPY --from=source --chown=user:user /src/deploy/huggingface/*.sh /app/
RUN python -m venv /opt/venv \
 && pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu \
 && pip install --no-cache-dir "/app/backend[ml,observability]" \
 && chown -R user:user /opt/venv

COPY --from=web --chown=user:user /web/.next/standalone /app/web
COPY --from=web --chown=user:user /web/.next/static /app/web/.next/static
COPY --from=web --chown=user:user /web/public /app/web/public

USER user
WORKDIR /app/backend
# Inicializa la base e ingiere lugares reales (descarga también el modelo de embeddings).
ARG ZONES="toluca_centro metepec cdmx_centro cdmx_roma_condesa cdmx_coyoacan"
RUN bash /app/build_data.sh ${ZONES}

EXPOSE 7860
CMD ["bash", "/app/start.sh"]
