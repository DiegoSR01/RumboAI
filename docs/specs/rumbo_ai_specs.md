# Documento de Análisis, Levantamiento de Información y Especificación de Requisitos (SRS)
## Proyecto: Sistema Híbrido de Recomendación Geoespacial y Semántica de Lugares (Geo-RAG Recommender)

---

## 1. Definición y Alcance del Proyecto

### 1.1 Visión del Producto
Desarrollar una aplicación web progresiva (PWA) capaz de recomendar restaurantes, cafeterías, museos y puntos de interés (POIs) mediante un **motor de ranking híbrido**. A diferencia de los buscadores tradicionales basados únicamente en cercanía o estrellas, este sistema combina **consultas geoespaciales exactas (PostGIS)**, **búsqueda semántica por similitud de intenciones/gustos (pgvector)** y **generación aumentada por recuperación (RAG)** para justificar en lenguaje natural por qué cada lugar recomendado coincide con el perfil y contexto actual del usuario.

### 1.2 Alcance Funcional (MVP + Diferenciadores Técnicos)
* **Dentro del alcance:**
  * Ingesta automatizada y normalización de POIs desde fuentes abiertas (`OpenStreetMap / Overpass API` + enriquecimiento controlado).
  * Gestión de perfil de gustos explícitos (etiquetas, categorías, presupuesto, ambiente) e implícitos (historial de clics, guardados y valoraciones).
  * Búsqueda híbrida: filtro geográfico por radio/isócrona aproximada + búsqueda semántica mediante *embeddings* de reseñas/descripciones.
  * Explicabilidad con IA Generativa: generación de una síntesis personalizada ("Por qué te lo recomendamos") fundamentada estrictamente en los datos recuperados del lugar.
  * Visualización interactiva en mapa y lista ordenada con desglose de puntuación.
* **Fuera del alcance (para evitar costos o complejidad innecesaria en v1):**
  * Navegación GPS paso a paso en tiempo real.
  * Procesamiento de pagos o reservas directas con comercios.
  * Uso de APIs propietarias de pago (Google Places API, Mapbox pago, OpenAI pago).

---

## 2. Levantamiento de Información y Flujo de Datos

### 2.1 Actores del Sistema
1. **Usuario Explorador (Autenticado):** Configura preferencias, consulta recomendaciones contextuales, guarda favoritos y retroalimenta recomendaciones (like/dislike/visitado).
2. **Usuario Invitado (Anónimo):** Puede realizar búsquedas por ubicación y consulta en lenguaje natural sin persistencia histórica.
3. **Pipeline de Ingesta (Worker Automatizado):** Proceso asíncrono programado que extrae, limpia, deduplica, vectoriza y actualiza lugares en la base de datos.

### 2.2 Estrategia de Adquisición de Datos (Costo $0)
Dado que no se cuenta con presupuesto para APIs comerciales de lugares, el levantamiento de datos se resuelve mediante un pipeline ETL propio:
1. **Fuente Primaria Geoespacial:** `Overpass API` (OpenStreetMap) para extraer nodos y polígonos con etiquetas `amenity=restaurant|cafe|bar`, `tourism=museum|gallery|attraction`, coordenadas, horarios (`opening_hours`), accesibilidad, sitio web y tipo de cocina (`cuisine`).
2. **Enriquecimiento Textual:**
   * Extracción de descripciones desde `Wikipedia / Wikidata API` (ideal para museos, monumentos y sitios culturales mediante el tag `wikidata` de OSM).
   * Generación de "perfiles descriptivos sintéticos estructurados" a partir de los metadatos limpios de OSM para garantizar que todo lugar tenga texto denso vectorizable, más reseñas aportadas por los propios usuarios de la plataforma.
3. **Generación de Embeddings:** Modelo local/gratuito `all-MiniLM-L6-v2` (384 dimensiones) o `BAAI/bge-small-en-v1.5` / `intfloat/multilingual-e5-small` (recomendado por soporte en español e inglés) ejecutado en CPU en el backend o durante el ETL en GitHub Actions.

---

## 3. Reglas de Negocio (RN)

* **RN-01 (Fórmula de Scoring Híbrido):** Toda recomendación debe calcular un puntaje final normalizado $S \in [0, 1]$ compuesto por:
  $$S = w_1 \cdot S_{\text{semántica}} + w_2 \cdot S_{\text{proximidad}} + w_3 \cdot S_{\text{afinidad}} + w_4 \cdot S_{\text{calidad}}$$
  Donde por defecto:
  * $w_1 = 0.40$ (similitud coseno entre intención/perfil y el lugar)
  * $w_2 = 0.30$ (decaimiento exponencial según distancia al usuario)
  * $w_3 = 0.20$ (coincidencia de etiquetas explícitas y presupuesto)
  * $w_4 = 0.10$ (valoración interna / completitud de datos)
* **RN-02 (Filtro Duro de Radio Geográfico):** Ningún lugar fuera del radio máximo configurado por el usuario (por defecto 5 km, máximo 25 km) será evaluado en el ranking, salvo que el usuario active explícitamente el modo "Explorar ciudad completa".
* **RN-03 (Diversificación de Resultados - MMR):** Para evitar que los primeros 5 resultados sean idénticos (ej. 5 cafeterías de la misma cadena), se aplicará *Maximal Marginal Relevance (MMR)* penalizando lugares de la misma subcategoría o ubicados a menos de 100 metros de un resultado ya seleccionado en el Top 3.
* **RN-04 (Aprendizaje Implícito de Preferencias):** Cada interacción positiva del usuario (guardar lugar = +0.15, marcar como visitado = +0.25, calificación $\ge 4$ = +0.30) actualizará incrementalmente el vector de perfil del usuario mediante media móvil ponderada, sin borrar sus preferencias base.
* **RN-05 (Grounding Estricto en Explicaciones GenAI):** El modelo de lenguaje encargado de redactar el motivo de recomendación tiene prohibido inventar platillos, precios o horarios que no existan en el contexto recuperado (*context window*). Si un dato no existe en la ficha, debe omitirse.
* **RN-06 (Degradación Elegante / Fallback):** Si la cuota gratuita de la API del LLM se agota o tarda más de 3 segundos, el sistema debe entregar inmediatamente los resultados ordenados por el motor híbrido mostrando las etiquetas coincidentes en lugar de fallar.
* **RN-07 (Frescura y Deduplicación de Datos):** Dos registros se consideran el mismo lugar si comparten `osm_id` o si tienen una similitud de nombre $> 85\%$ (Levenshtein/Jaro-Winkler) a menos de 30 metros de distancia.

---

## 4. Requerimientos Funcionales (RF)

| ID | Módulo | Descripción del Requerimiento | Prioridad |
| :--- | :--- | :--- | :--- |
| **RF-01** | Autenticación | Permitir registro e inicio de sesión mediante correo/contraseña y OAuth (GitHub/Google) usando Supabase Auth o Auth.js. | Alta |
| **RF-02** | Perfilado | Permitir al usuario definir gustos iniciales (tipos de comida, museos, ambiente tranquilo/social, rango de precio, restricciones dietéticas) y transformarlos en un vector de preferencias. | Alta |
| **RF-03** | Geolocalización | Obtener coordenadas vía API del navegador (`navigator.geolocation`) o permitir seleccionar un punto manual/pin en el mapa. | Alta |
| **RF-04** | Búsqueda Contextual | Soportar búsqueda combinada: filtros estructurados (categoría, radio, abierto ahora) + consulta libre en lenguaje natural (ej. *"cafetería tranquila para trabajar con buen espresso"*). | Alta |
| **RF-05** | Motor Híbrido | Ejecutar consultas espaciales con PostGIS (`ST_DWithin`, `ST_Distance`) cruzadas con similitud vectorial (`pgvector` `<=>`) en una sola consulta optimizada. | Alta |
| **RF-06** | Explicabilidad RAG | Generar una explicación personalizada (máx. 2-3 líneas) para el Top 5 de lugares usando un LLM gratuito (Groq / Gemini Free Tier) inyectando perfil del usuario + metadatos del lugar. | Media |
| **RF-07** | Visualización | Mostrar resultados sincronizados entre un listado de tarjetas (con score de afinidad, distancia y tags) y un mapa interactivo (`Leaflet` + `OpenStreetMap tiles`). | Alta |
| **RF-08** | Feedback Loop | Permitir guardar en colecciones, marcar como "No me interesa" (penalización temporal) y dejar reseñas cortas que alimenten futuros embeddings. | Media |
| **RF-09** | Pipeline ETL | Ejecutar un script automatizado semanalmente mediante GitHub Actions para actualizar POIs de zonas configuradas y recalcular embeddings nuevos. | Media |

---

## 5. Requerimientos No Funcionales (RNF)

* **RNF-01 (Rendimiento y Latencia):** La consulta del motor híbrido (sin bloqueos por LLM) debe responder en **$< 400\text{ ms}$** utilizando índices `GIST` (para geometrías PostGIS) e índices `HNSW` (para vectores en `pgvector`).
* **RNF-02 (Arquitectura Cloud Free-Tier):** El 100% de la infraestructura debe operar dentro de capas gratuitas permanentes sin tarjeta de crédito obligatoria o con límites estrictos:
  * **Base de Datos:** `Neon` o `Supabase` (PostgreSQL con extensiones `postgis` y `vector` habilitadas).
  * **Backend API:** `FastAPI` (Python) contenedorizado con `Docker`, desplegado en `Render` o `Hugging Face Spaces` (2 vCPU / 16 GB RAM gratis en Docker Space, ideal para correr modelos ligeros de embeddings sin quedarse sin memoria).
  * **Frontend:** `Next.js` (App Router + TypeScript + Tailwind CSS) desplegado en `Vercel`.
  * **LLM & Observabilidad:** `Groq API` (Llama 3 / Mixtral free tier de ultra baja latencia) + `Langfuse` (cloud free tier) para trazar latencia, tokens y calidad de respuestas RAG.
  * **Automatización ETL:** `GitHub Actions` (cron jobs).
* **RNF-03 (Seguridad):** Validación estricta de esquemas con `Pydantic`, rate limiting por IP en endpoints de IA para evitar abuso de cuota gratuita, y sanitización de entradas para prevenir inyección de prompts (*prompt injection*).
* **RNF-04 (Calidad de Código y CI/CD):** Cobertura mínima de pruebas unitarias e integración con `pytest` para la lógica de scoring y pipeline de datos, ejecutadas automáticamente en cada Pull Request mediante GitHub Actions.

---

## 6. Modelo de Datos Inicial (PostgreSQL + PostGIS + pgvector)

```sql
CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS vector;

-- Tabla principal de lugares
CREATE TABLE places (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    osm_id BIGINT UNIQUE,
    name VARCHAR(255) NOT NULL,
    category VARCHAR(50) NOT NULL, -- 'restaurant', 'cafe', 'museum', 'park'
    subcategory VARCHAR(100),
    description TEXT,
    address TEXT,
    location GEOGRAPHY(Point, 4326) NOT NULL,
    metadata JSONB DEFAULT '{}', -- horarios, cuisine, wifi, accesibilidad, precio
    embedding vector(384), -- generado con multilingual-e5-small o all-MiniLM-L6-v2
    avg_rating NUMERIC(3,2) DEFAULT 0.0,
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Índices críticos para alto rendimiento
CREATE INDEX idx_places_location ON places USING GIST (location);
CREATE INDEX idx_places_embedding ON places USING hnsw (embedding vector_cosine_ops);
CREATE INDEX idx_places_category ON places (category);

-- Perfil de usuario y vector de gustos
CREATE TABLE user_profiles (
    user_id UUID PRIMARY KEY,
    preferences_json JSONB DEFAULT '{}', -- { "budget": "low", "tags": ["espresso", "history", "quiet"] }
    preference_embedding vector(384),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Interacciones para retroalimentación y re-ranking
CREATE TABLE user_interactions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES user_profiles(user_id) ON DELETE CASCADE,
    place_id UUID REFERENCES places(id) ON DELETE CASCADE,
    interaction_type VARCHAR(30) NOT NULL, -- 'view', 'save', 'visit', 'dismiss', 'review'
    rating SMALLINT CHECK (rating BETWEEN 1 AND 5),
    review_text TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
```

---

## 7. Plan de Ejecución por Fases (Roadmap Técnico)

1. **Fase 1: Infraestructura de Datos y Pipeline ETL (Semana 1)**
   * Configurar PostgreSQL en Neon/Supabase con `postgis` y `vector`.
   * Construir el script en Python que consulta `Overpass API` + `Wikidata` para una ciudad inicial (ej. Toluca / CDMX), limpia metadatos, genera embeddings con `sentence-transformers` y realiza `UPSERT` idempotente.
2. **Fase 2: Core Backend & Motor Híbrido (Semana 2)**
   * Implementar `FastAPI` con arquitectura limpia (`routers`, `services`, `repositories`).
   * Desarrollar la consulta SQL híbrida (filtro `ST_DWithin` + cálculo de similitud coseno + fórmula ponderada de `RN-01` + diversificación MMR de `RN-03`).
   * Escribir pruebas unitarias con `pytest` validando el ordenamiento ante distintos pesos y distancias.
3. **Fase 3: Capa GenAI / RAG y Observabilidad (Semana 3)**
   * Integrar `Groq API` (con fallback a `Ollama` en desarrollo local) usando salidas estructuradas (`Pydantic`) para generar explicaciones fundamentadas.
   * Añadir caché en memoria/DB por combinación `(user_preference_hash, place_id)` para no gastar llamadas repetidas al LLM.
   * Conectar telemetría básica (latencia de búsqueda vectorial vs. latencia de generación).
4. **Fase 4: Frontend Geoespacial y Despliegue Cloud (Semana 4)**
   * Desarrollar la interfaz en `Next.js` con mapa interactivo (`React-Leaflet`), panel de filtros, barra de búsqueda semántica y tarjetas con explicación de afinidad.
   * Dockerizar el backend, configurar el workflow de `GitHub Actions` (CI + Cron ETL semanal) y desplegar en Vercel + Hugging Face Spaces/Render.