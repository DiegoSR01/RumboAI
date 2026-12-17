---
title: RumboAI
emoji: 🧭
colorFrom: red
colorTo: green
sdk: docker
app_port: 7860
pinned: false
license: mit
short_description: Recomendador Geo-RAG de lugares con PostGIS y pgvector
---

# RumboAI · Geo-RAG Recommender

Demo de [github.com/DiegoSR01/RumboAI](https://github.com/DiegoSR01/RumboAI): recomendaciones
de restaurantes, cafeterías y museos en Toluca y CDMX que combinan cercanía (PostGIS),
intención semántica (pgvector + multilingual-e5-small) y explicaciones generadas con IA.

Datos © colaboradores de OpenStreetMap (ODbL) y Wikipedia (CC BY-SA).

Variables opcionales del Space (Settings → Variables and secrets):
`RUMBO_GROQ_API_KEY` para explicaciones con LLM (sin ella se usan explicaciones por plantilla).
