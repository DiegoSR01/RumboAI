-- 001 · Catálogo de lugares (POIs) con geometría y embedding.
CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pgcrypto; -- gen_random_uuid() en PG < 13

CREATE TABLE IF NOT EXISTS places (
    id             UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    osm_id         BIGINT UNIQUE,                 -- id OSM con signo: nodo > 0, way < 0 (ver etl.normalize)
    source         VARCHAR(30)  NOT NULL DEFAULT 'osm',
    name           VARCHAR(255) NOT NULL,
    category       VARCHAR(50)  NOT NULL,         -- restaurant | cafe | bar | museum | gallery | attraction | park
    subcategory    VARCHAR(100),
    brand          VARCHAR(255),                  -- cadena (MMR, RN-03)
    description    TEXT,
    address        TEXT,
    location       GEOGRAPHY(Point, 4326) NOT NULL,
    tags           TEXT[]       NOT NULL DEFAULT '{}', -- etiquetas normalizadas para afinidad (RN-01 · S_afinidad)
    metadata       JSONB        NOT NULL DEFAULT '{}', -- horarios, cocina, wifi, accesibilidad, precio, contacto
    embedding      vector(384),
    content_hash   CHAR(64),                      -- sha256 del texto vectorizado: re-embedding sólo si cambia
    needs_reembed  BOOLEAN      NOT NULL DEFAULT TRUE,
    avg_rating     NUMERIC(3,2) NOT NULL DEFAULT 0.0,
    rating_count   INTEGER      NOT NULL DEFAULT 0,
    created_at     TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at     TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

-- RNF-01: índices críticos
CREATE INDEX IF NOT EXISTS idx_places_location  ON places USING GIST (location);
CREATE INDEX IF NOT EXISTS idx_places_embedding ON places USING hnsw (embedding vector_cosine_ops);
CREATE INDEX IF NOT EXISTS idx_places_category  ON places (category);
CREATE INDEX IF NOT EXISTS idx_places_tags      ON places USING GIN (tags);
CREATE INDEX IF NOT EXISTS idx_places_reembed   ON places (needs_reembed) WHERE needs_reembed;

CREATE OR REPLACE FUNCTION touch_updated_at() RETURNS trigger AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_places_updated_at ON places;
CREATE TRIGGER trg_places_updated_at BEFORE UPDATE ON places
    FOR EACH ROW EXECUTE FUNCTION touch_updated_at();
