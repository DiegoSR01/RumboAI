# PostgreSQL 16 + PostGIS 3 + pgvector — réplica local de Neon/Supabase.
# La imagen oficial de postgres ya trae configurado el repositorio PGDG.
FROM postgres:16-bookworm

RUN apt-get update \
 && apt-get install -y --no-install-recommends postgresql-16-postgis-3 postgresql-16-pgvector \
 && rm -rf /var/lib/apt/lists/*

COPY init.sql /docker-entrypoint-initdb.d/10-extensions.sql
