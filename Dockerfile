# Stage 1 — build SPA
FROM node:22-bookworm-slim AS web-build
WORKDIR /web
COPY web/package.json web/package-lock.json* ./
RUN npm ci || npm install
COPY web/ ./
RUN npm run build

# Stage 2 — slim Python API/worker
FROM python:3.12-slim-bookworm AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOOKLINE_ENV=production \
    HOST=0.0.0.0 \
    PORT=8000 \
    STORAGE_DIR=/app/data

RUN useradd --create-home --uid 10001 hookline \
    && mkdir -p /app/data /app/web/dist \
    && chown -R hookline:hookline /app

WORKDIR /app

COPY pyproject.toml README.md alembic.ini ./
COPY src ./src
COPY alembic ./alembic
COPY fixtures ./fixtures
COPY skills ./skills
COPY --from=web-build /web/dist ./web/dist

RUN pip install --no-cache-dir -U pip \
    && pip install --no-cache-dir . \
    && chown -R hookline:hookline /app

USER hookline
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz')"

CMD ["hookline", "serve", "--host", "0.0.0.0", "--port", "8000"]
