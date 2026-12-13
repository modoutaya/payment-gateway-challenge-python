# syntax=docker/dockerfile:1

# Pinned to the patch and the Debian release so that builds are reproducible.
ARG PYTHON_IMAGE=python:3.14.11-slim-trixie

# --- base: shared by every stage ---------------------------------------------
FROM ${PYTHON_IMAGE} AS base
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    VIRTUAL_ENV=/opt/venv \
    PATH="/opt/venv/bin:${PATH}"
WORKDIR /app

# --- poetry: the build tool, in its own venv, never shipped ------------------
FROM base AS poetry
ARG POETRY_VERSION=2.5.3
RUN python -m venv /opt/poetry \
    && /opt/poetry/bin/pip install --no-cache-dir "poetry==${POETRY_VERSION}"
ENV POETRY_NO_INTERACTION=1 \
    POETRY_VIRTUALENVS_CREATE=false

# --- deps: runtime dependencies only, installed into /opt/venv ---------------
FROM poetry AS deps
COPY pyproject.toml poetry.lock ./
RUN python -m venv /opt/venv \
    && /opt/poetry/bin/poetry install --only main --no-root

# --- test: adds the dev group; the source is bind-mounted by docker compose --
FROM deps AS test
RUN /opt/poetry/bin/poetry install --with dev --no-root
COPY . .
CMD ["pytest"]

# --- runtime: the venv and the code, no Poetry, non-root ---------------------
FROM base AS runtime
RUN useradd --system --uid 10001 --no-create-home app
COPY --from=deps /opt/venv /opt/venv
COPY payment_gateway_api ./payment_gateway_api
USER app
EXPOSE 8000
# --no-access-log: the app logs each request itself, as JSON and with its request id.
CMD ["uvicorn", "payment_gateway_api.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
