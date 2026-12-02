-- 002 · Perfiles, interacciones, colecciones y caché de explicaciones.

-- user_id = claim `sub` del JWT de Supabase Auth.
CREATE TABLE IF NOT EXISTS user_profiles (
    user_id               UUID PRIMARY KEY,
    preferences_json      JSONB NOT NULL DEFAULT '{}',
    base_embedding        vector(384),  -- gustos explícitos (RF-02)
    implicit_embedding    vector(384),  -- media móvil de interacciones (RN-04)
    preference_embedding  vector(384),  -- vector efectivo = mezcla de ambos
    created_at            TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at            TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

DROP TRIGGER IF EXISTS trg_profiles_updated_at ON user_profiles;
CREATE TRIGGER trg_profiles_updated_at BEFORE UPDATE ON user_profiles
    FOR EACH ROW EXECUTE FUNCTION touch_updated_at();

CREATE TABLE IF NOT EXISTS user_interactions (
    id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id          UUID NOT NULL REFERENCES user_profiles(user_id) ON DELETE CASCADE,
    place_id         UUID NOT NULL REFERENCES places(id) ON DELETE CASCADE,
    interaction_type VARCHAR(30) NOT NULL
        CHECK (interaction_type IN ('view', 'save', 'visit', 'dismiss', 'review')),
    rating           SMALLINT CHECK (rating BETWEEN 1 AND 5),
    review_text      TEXT CHECK (char_length(review_text) <= 1000),
    created_at       TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_interactions_user_type
    ON user_interactions (user_id, interaction_type, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_interactions_place_reviews
    ON user_interactions (place_id, created_at DESC) WHERE interaction_type = 'review';

CREATE TABLE IF NOT EXISTS collections (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id     UUID NOT NULL REFERENCES user_profiles(user_id) ON DELETE CASCADE,
    name        VARCHAR(80) NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (user_id, name)
);

CREATE TABLE IF NOT EXISTS collection_items (
    collection_id UUID NOT NULL REFERENCES collections(id) ON DELETE CASCADE,
    place_id      UUID NOT NULL REFERENCES places(id) ON DELETE CASCADE,
    added_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (collection_id, place_id)
);

-- Caché persistente de explicaciones RAG (Fase 3).
CREATE TABLE IF NOT EXISTS explanation_cache (
    cache_key    CHAR(64) PRIMARY KEY,  -- sha256(perfil | consulta | lugar | versión prompt)
    place_id     UUID NOT NULL REFERENCES places(id) ON DELETE CASCADE,
    explanation  TEXT NOT NULL,
    model        VARCHAR(100) NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_explanation_cache_created ON explanation_cache (created_at);
