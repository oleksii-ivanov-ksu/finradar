FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    UV_SYSTEM_PYTHON=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential libpq-dev curl gettext \
    && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:0.4.20 /uv /usr/local/bin/uv

WORKDIR /app

# Install the analytics package (editable) and backend dependencies.
COPY packages/finradar_core/pyproject.toml /app/packages/finradar_core/pyproject.toml
COPY packages/finradar_core/finradar_core/__init__.py /app/packages/finradar_core/finradar_core/__init__.py
COPY backend/pyproject.toml /app/backend/pyproject.toml
RUN uv pip install --system -e /app/packages/finradar_core \
    && uv pip install --system -r /app/backend/pyproject.toml

COPY packages /app/packages
COPY backend /app/backend

WORKDIR /app/backend
EXPOSE 8000
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]
