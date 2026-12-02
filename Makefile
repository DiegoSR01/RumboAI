# Atajos de desarrollo. Requiere: Python 3.11+, Node 20.9+, Docker.
.PHONY: help setup db up down api web seed ingest test test-unit lint format contract check

help:  ## Muestra esta ayuda
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN{FS=":.*?## "}{printf "  \033[36m%-10s\033[0m %s\n", $$1, $$2}'

setup:  ## Instala dependencias de backend y frontend
	cd backend && python -m venv .venv && .venv/bin/pip install -e ".[dev,observability]"
	cd frontend && npm ci

db:  ## Levanta sólo PostgreSQL + PostGIS + pgvector
	docker compose up -d db

up:  ## Levanta todo el stack con Docker (db, api, web)
	docker compose up --build

down:  ## Detiene el stack
	docker compose down

api:  ## API en modo desarrollo (recarga automática)
	cd backend && .venv/bin/uvicorn app.main:app --reload --port 8000

web:  ## Frontend en modo desarrollo
	cd frontend && npm run dev

seed:  ## Datos de demostración (sin red)
	cd backend && .venv/bin/python -m app.etl seed-demo

ingest:  ## Ingesta real desde OSM/Wikidata (ZONE=toluca_centro)
	cd backend && .venv/bin/python -m app.etl ingest --zone $(or $(ZONE),toluca_centro)

test:  ## Todas las pruebas (requiere `make db`)
	cd backend && TEST_DATABASE_URL=postgresql://rumbo:rumbo@localhost:5432/rumbo_test .venv/bin/pytest --cov=app
	cd frontend && npm test

test-unit:  ## Sólo pruebas unitarias (sin base de datos)
	cd backend && .venv/bin/pytest tests/unit
	cd frontend && npm test

lint:  ## Linters y verificación de tipos
	cd backend && .venv/bin/ruff check app tests scripts && .venv/bin/ruff format --check app tests scripts && .venv/bin/mypy app
	cd frontend && npm run lint && npm run typecheck

format:  ## Formatea el código Python
	cd backend && .venv/bin/ruff check --fix app tests scripts && .venv/bin/ruff format app tests scripts

contract:  ## Regenera el contrato OpenAPI y los tipos TypeScript
	cd backend && .venv/bin/python -m app.openapi > ../docs/api/openapi.json
	cd frontend && npm run gen:api

check: lint test  ## Lo mismo que CI
