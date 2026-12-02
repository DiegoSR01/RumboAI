-- Las migraciones de la API crean el esquema; aquí sólo habilitamos extensiones
-- y la base de pruebas usada por CI / `make test`.
CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS vector;
CREATE DATABASE rumbo_test;
\c rumbo_test
CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS vector;
