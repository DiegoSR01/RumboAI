"""Configuración centralizada (12-factor).

Todos los parámetros ajustables del sistema viven aquí — pesos de scoring, radios,
límites de IA — para que ningún módulo tenga "números mágicos" duplicados.
Se leen de variables de entorno (prefijo ``RUMBO_``) o de un archivo ``.env``.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import BaseModel, Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class ScoringWeights(BaseModel):
    """Pesos de RN-01. Deben sumar 1 para que S ∈ [0, 1]."""

    semantic: float = Field(0.40, ge=0, le=1)
    proximity: float = Field(0.30, ge=0, le=1)
    affinity: float = Field(0.20, ge=0, le=1)
    quality: float = Field(0.10, ge=0, le=1)

    @model_validator(mode="after")
    def _sum_to_one(self) -> ScoringWeights:
        total = self.semantic + self.proximity + self.affinity + self.quality
        if abs(total - 1.0) > 1e-6:
            raise ValueError(f"Los pesos de scoring deben sumar 1.0 (suman {total:.4f})")
        return self


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="RUMBO_",
        env_file=".env",
        env_nested_delimiter="__",
        extra="ignore",
    )

    # --- Aplicación -------------------------------------------------------
    app_name: str = "RumboAI"
    environment: Literal["local", "test", "staging", "production"] = "local"
    log_level: str = "INFO"
    cors_origins: list[str] = ["http://localhost:3000"]
    # Orígenes dinámicos (p. ej. previews de Vercel): r"https://rumbo-ai.*\.vercel\.app"
    cors_origin_regex: str | None = None
    default_timezone: str = "America/Mexico_City"

    # --- Base de datos ----------------------------------------------------
    database_url: str = "postgresql://rumbo:rumbo@localhost:5432/rumbo"
    db_pool_min: int = 1
    db_pool_max: int = 10

    # --- Autenticación (Supabase Auth emite JWT HS256/RS256) ---------------
    jwt_secret: str | None = None
    jwt_jwks_url: str | None = None
    jwt_audience: str = "authenticated"
    jwt_algorithms: list[str] = ["HS256", "RS256", "ES256"]

    # --- Embeddings -------------------------------------------------------
    embedding_provider: Literal["sentence-transformers", "hashing"] = "sentence-transformers"
    embedding_model: str = "intfloat/multilingual-e5-small"
    embedding_dim: int = 384

    # --- Motor híbrido (RN-01, RN-02, RN-03) -------------------------------
    weights: ScoringWeights = ScoringWeights()
    default_radius_m: int = 5_000
    max_radius_m: int = 25_000
    proximity_half_life_m: float = 1_500.0
    candidate_pool_size: int = 200
    mmr_lambda: float = 0.8
    mmr_window: int = 3
    mmr_near_distance_m: float = 100.0
    query_profile_blend: float = 0.7  # peso de la intención frente al perfil
    dismiss_penalty: float = 0.3  # multiplicador aplicado a lugares descartados
    dismiss_ttl_days: int = 30

    # --- Aprendizaje implícito (RN-04) -------------------------------------
    base_profile_weight: float = 0.6
    interaction_weights: dict[str, float] = {"save": 0.15, "visit": 0.25, "high_rating": 0.30}

    # --- LLM / RAG (RF-06, RN-05, RN-06) -----------------------------------
    llm_provider: Literal["groq", "ollama", "none"] = "groq"
    groq_api_key: str | None = None
    groq_model: str = "llama-3.1-8b-instant"
    groq_base_url: str = "https://api.groq.com/openai/v1"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.1:8b"
    llm_timeout_s: float = 3.0
    explain_top_k: int = 5
    explanation_cache_ttl_s: int = 7 * 24 * 3600

    # --- Cobertura mundial bajo demanda ------------------------------------
    explore_radius_m: int = 2_500
    coverage_max_age_days: int = 45

    # --- Seguridad --------------------------------------------------------
    ai_rate_limit_per_minute: int = 20
    geo_rate_limit_per_minute: int = 90
    explore_rate_limit_per_minute: int = 10
    max_query_chars: int = 300

    # --- Observabilidad ---------------------------------------------------
    langfuse_public_key: str | None = None
    langfuse_secret_key: str | None = None
    langfuse_host: str = "https://cloud.langfuse.com"

    @property
    def auth_enabled(self) -> bool:
        return bool(self.jwt_secret or self.jwt_jwks_url)


@lru_cache
def get_settings() -> Settings:
    return Settings()
