# syntax=docker/dockerfile:1.7
FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

ARG MODEL=sentence-transformers/all-MiniLM-L6-v2

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
        ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*

COPY mcp_server/pyproject.toml mcp_server/README.md /app/mcp_server/
RUN pip install --upgrade pip build && \
    pip install $(python -c "import tomllib,sys; d=tomllib.load(open('/app/mcp_server/pyproject.toml','rb'))['project']['dependencies']; print(' '.join(d))")

COPY templates/ /app/templates/
COPY schemas/  /app/schemas/
COPY tools/ /app/tools/
COPY mcp_server/ /app/mcp_server/

RUN python tools/sync_package_data.py && \
    pip install ./mcp_server --no-deps

# Pre-warm the embedder (one-time download into the image).
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('${MODEL}')"

EXPOSE 8765
USER 65532:65532
ENTRYPOINT ["ai-architect", "serve"]
