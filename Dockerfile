# ── Stage 1: Build React frontend ────────────────────────────────
FROM node:20-slim AS frontend-build

WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json* ./
RUN npm ci --ignore-scripts
COPY frontend/ ./
RUN npm run build


# ── Stage 2: Python backend + built frontend ────────────────────
FROM python:3.12-slim

WORKDIR /app

# Install uv for fast dependency resolution
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

# Install Python dependencies
COPY pyproject.toml ./
RUN uv sync --no-dev --no-editable

# Copy application code
COPY data/ data/
COPY services/ services/
COPY agents/ agents/
COPY api/ api/
COPY bots/ bots/
COPY i18n/ i18n/
COPY notifications/ notifications/
COPY main.py .

# Copy built frontend into the location FastAPI expects
COPY --from=frontend-build /app/frontend/dist frontend/dist/

# Railway sets PORT env var; default to 8000
ENV PORT=8000

EXPOSE ${PORT}

# Run with uvicorn
CMD ["sh", "-c", "uv run uvicorn api.main:app --host 0.0.0.0 --port ${PORT}"]
