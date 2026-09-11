# FinRadar — everything runs inside Docker. Do not run pip/npm on the host.
COMPOSE ?= docker compose

.PHONY: up down restart build logs ps sh fe migrate makemigrations seed import-corpus test test-core test-be test-fe lint fmt shell psql clean

up:            ## Build (if needed) and start the whole dev stack
	$(COMPOSE) up -d --build

down:          ## Stop the stack (keeps volumes)
	$(COMPOSE) down

restart:
	$(COMPOSE) restart backend worker worker-ingest beat frontend

build:
	$(COMPOSE) build

logs:          ## Follow logs of all services (make logs S=backend for one)
	$(COMPOSE) logs -f $(S)

ps:
	$(COMPOSE) ps

sh:            ## Shell inside the backend container
	$(COMPOSE) exec backend bash

fe:            ## Shell inside the frontend container
	$(COMPOSE) exec frontend sh

migrate:
	$(COMPOSE) exec backend python manage.py migrate

makemigrations:
	$(COMPOSE) exec backend python manage.py makemigrations $(APP)

seed:          ## Seed the default universe and register the beat schedule
	$(COMPOSE) exec backend python manage.py seed_universe
	$(COMPOSE) exec backend python manage.py setup_periodic_tasks

import-corpus: ## Hybrid mode: import the research corpus (set RESEARCH_DATA_DIR in .env)
	$(COMPOSE) exec backend python manage.py import_research_corpus $(ARGS)

shell:         ## Django shell
	$(COMPOSE) exec backend python manage.py shell

psql:
	$(COMPOSE) exec db psql -U finradar -d finradar

test: test-core test-be test-fe

test-core:     ## Unit tests of the pure-Python analytics package
	$(COMPOSE) exec backend pytest /app/packages/finradar_core -q

test-be:       ## Django tests
	$(COMPOSE) exec backend pytest -q

test-fe:       ## Frontend type-check + unit tests
	$(COMPOSE) exec frontend npm run test

lint:          ## ruff (backend + core) and eslint (frontend)
	$(COMPOSE) exec backend ruff check /app/backend /app/packages
	$(COMPOSE) exec backend ruff format --check /app/backend /app/packages
	$(COMPOSE) exec frontend npm run lint

fmt:           ## Auto-format everything
	$(COMPOSE) exec backend ruff check --fix /app/backend /app/packages
	$(COMPOSE) exec backend ruff format /app/backend /app/packages
	$(COMPOSE) exec frontend npm run format

clean:         ## Stop and remove volumes (DESTROYS local DB and MinIO data)
	$(COMPOSE) down -v
