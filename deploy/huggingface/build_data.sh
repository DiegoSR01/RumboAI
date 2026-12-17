#!/usr/bin/env bash
# Crea la base de datos dentro de la imagen e ingiere las zonas indicadas.
# Si Overpass no responde para ninguna zona, carga los datos de demostración
# para que el Space siempre arranque con contenido.
set -uo pipefail

PG_OPTS="-c listen_addresses=127.0.0.1 -c unix_socket_directories=/tmp"

initdb -D "$PGDATA" -U rumbo --auth=trust --encoding=UTF8 --locale=C.UTF-8 >/dev/null
pg_ctl -D "$PGDATA" -o "$PG_OPTS" -w -l /tmp/pg-build.log start
createdb -h 127.0.0.1 -U rumbo rumbo

python -m app.db.migrate
for zone in "$@"; do
  echo "==> Ingestando $zone"
  python -m app.etl ingest --zone "$zone" || echo "!! La zona $zone falló; se continúa con las demás"
done

count=$(psql -h 127.0.0.1 -U rumbo -d rumbo -tAc "SELECT count(*) FROM places")
if [ "${count:-0}" -eq 0 ]; then
  echo "!! Sin datos reales: cargando lugares de demostración"
  python -m app.etl seed-demo
  count=$(psql -h 127.0.0.1 -U rumbo -d rumbo -tAc "SELECT count(*) FROM places")
fi
echo "==> Lugares en la base: $count"

# Descarga el modelo aunque los datos vengan del seed (arranque en frío sin red).
python -c "from app.core.config import get_settings; from app.services.embeddings import get_embedder; get_embedder(get_settings())"

psql -h 127.0.0.1 -U rumbo -d rumbo -c "VACUUM ANALYZE" >/dev/null
pg_ctl -D "$PGDATA" -w stop
