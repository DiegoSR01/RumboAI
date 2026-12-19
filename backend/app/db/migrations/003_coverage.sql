-- 003 · Cobertura geográfica bajo demanda.
-- El mundo se divide en celdas de ~3 km (0.03°). Una celda está "cubierta" cuando sus
-- lugares ya se ingirieron desde OpenStreetMap; si no, la primera búsqueda la explora.
CREATE TABLE IF NOT EXISTS covered_tiles (
    tile        VARCHAR(32) PRIMARY KEY,           -- "<fila>:<columna>" de la rejilla
    places      INTEGER     NOT NULL DEFAULT 0,
    fetched_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_covered_tiles_fetched ON covered_tiles (fetched_at);
