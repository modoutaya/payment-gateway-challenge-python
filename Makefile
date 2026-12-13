COMPOSE := docker compose
POETRY_IMAGE := payment-gateway-poetry

.PHONY: build
build:
	$(COMPOSE) build api test

.PHONY: up
up:
	$(COMPOSE) up -d --build api bank_simulator

.PHONY: down
down:
	$(COMPOSE) down

.PHONY: logs
logs:
	$(COMPOSE) logs -f api

.PHONY: test
test:
	$(COMPOSE) run --rm --build test

# Runs the tests marked `integration` against the real bank simulator.
.PHONY: test-integration
test-integration:
	$(COMPOSE) up -d bank_simulator
	$(COMPOSE) run --rm --build -e BANK_BASE_URL=http://bank_simulator:8080 test pytest -m integration

# Checks only, changes nothing: lint, formatting, types.
.PHONY: lint
lint:
	$(COMPOSE) run --rm --build test sh -c "ruff check . && ruff format --check . && mypy"

# Fixes what ruff can fix, then reformats.
.PHONY: format
format:
	$(COMPOSE) run --rm --build test sh -c "ruff check --fix . && ruff format ."

# Regenerates poetry.lock inside a container, after editing pyproject.toml.
.PHONY: lock
lock:
	docker build --target poetry -t $(POETRY_IMAGE) .
	docker run --rm -v "$(CURDIR)":/app -w /app $(POETRY_IMAGE) /opt/poetry/bin/poetry lock
