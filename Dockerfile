FROM python:3.12.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_SYSTEM_PYTHON=1

WORKDIR /app

# Install uv
RUN pip install --no-cache-dir uv==0.5.11

# Copy dependency manifests first for layer caching
COPY pyproject.toml uv.lock ./

# Install pinned runtime dependencies
RUN uv sync --frozen --no-dev

# Copy application source, migrations, and sample data
COPY src/ ./src/
COPY migrations/ ./migrations/
COPY alembic.ini ./
COPY sample_data/ ./sample_data/

ENV PYTHONPATH=/app/src

EXPOSE 8000

CMD ["uv", "run", "--no-dev", "uvicorn", "watchtower.main:app", "--host", "0.0.0.0", "--port", "8000"]
