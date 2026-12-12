FROM node:24-alpine AS frontend
WORKDIR /app
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM ghcr.io/astral-sh/uv:python3.13-bookworm-slim AS base
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PROJECT_ENVIRONMENT=/opt/venv \
    PATH="/opt/venv/bin:$PATH" PYTHONUNBUFFERED=1
# Schrift für erzeugte Rechnungen
RUN apt-get update && apt-get install -y --no-install-recommends fonts-liberation \
    && rm -rf /var/lib/apt/lists/*
COPY backend/pyproject.toml backend/uv.lock ./

# Werkzeuge für Tests und Prüfungen, nicht Teil des ausgelieferten Images.
FROM base AS dev
RUN uv sync --frozen
COPY backend/ ./

FROM base AS production
RUN uv sync --frozen --no-dev
COPY backend/ ./
COPY --from=frontend /app/dist ./frontend_dist
RUN useradd --system --uid 10001 app && mkdir -p /data/files && chown app /data/files
USER app
EXPOSE 8000
ENTRYPOINT ["./entrypoint.sh"]
CMD ["web"]
