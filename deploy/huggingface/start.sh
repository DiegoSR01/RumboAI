#!/usr/bin/env bash
# Arranca PostgreSQL, la API (interna, :8000) y el frontend (público, :7860).
# Si cualquiera de los procesos termina, el contenedor termina y el Space se reinicia.
set -euo pipefail

pg_ctl -D "$PGDATA" -o "-c listen_addresses=127.0.0.1 -c unix_socket_directories=/tmp" \
  -w -l /tmp/postgres.log start

cd /app/backend
uvicorn app.main:app --host 127.0.0.1 --port 8000 \
  --proxy-headers --forwarded-allow-ips=127.0.0.1 &

cd /app/web
HOSTNAME=0.0.0.0 PORT="${PORT:-7860}" node server.js &

wait -n
