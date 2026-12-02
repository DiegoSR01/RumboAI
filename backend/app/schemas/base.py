"""Modelo base de los esquemas públicos de la API."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class ApiModel(BaseModel):
    # En el esquema OpenAPI de *respuesta*, los campos con valor por defecto se marcan como
    # requeridos (siempre se serializan). Así los tipos TypeScript generados no son opcionales.
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)
