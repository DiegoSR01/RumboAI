# syntax=docker/dockerfile:1.7
# API RumboAI. Compatible con Hugging Face Spaces (Docker, puerto 7860) y Render.
#   docker build -t rumbo-api backend
#   docker build --build-arg WITH_ML=false -t rumbo-api:lite backend   # sin torch (embedder hashing)

ARG PYTHON_VERSION=3.12

FROM python:${PYTHON_VERSION}-slim AS builder
ARG WITH_ML=true
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /build
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
COPY pyproject.toml README.md ./
COPY app ./app
# torch CPU desde el índice oficial: ~200 MB en vez de ~2 GB con CUDA.
RUN if [ "$WITH_ML" = "true" ]; then \
      pip install torch --index-url https://download.pytorch.org/whl/cpu && \
      pip install ".[ml,observability]"; \
    else \
      pip install ".[observability]"; \
    fi

FROM python:${PYTHON_VERSION}-slim AS runtime
ARG WITH_ML=true
ARG PRELOAD_MODEL=intfloat/multilingual-e5-small
ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    HF_HOME=/home/app/.cache/huggingface \
    PORT=7860
RUN useradd --create-home --uid 1000 app
COPY --from=builder /opt/venv /opt/venv
WORKDIR /home/app/api
COPY --chown=app:app app ./app
USER app
# Descarga el modelo en build para que el arranque en frío no dependa de la red.
RUN if [ "$WITH_ML" = "true" ]; then \
      python -c "from sentence_transformers import SentenceTransformer as S; S('${PRELOAD_MODEL}')"; \
    fi
EXPOSE 7860
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s \
  CMD python -c "import urllib.request,os; urllib.request.urlopen(f'http://127.0.0.1:{os.environ[\"PORT\"]}/health')"
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --proxy-headers --forwarded-allow-ips='*'"]
