# DDIA Study — task runner. Targets marked (P1.x) are implemented in that unit.
PY ?= python3
# Frontend package manager is bun (D-008). Make it reachable even if the shell profile has not been reloaded.
export PATH := $(HOME)/.bun/bin:$(HOME)/.local/bin:$(PATH)
BUN ?= bun
# Backend runs in backend/.venv, managed by uv.
UV_RUN := cd backend && uv run

.PHONY: help setup dev test test-backend lint validate content-sync migrate types api state extract check-tools

help:
	@echo "make setup         install backend deps (uv sync)"
	@echo "make dev           run backend + frontend (P1.3)"
	@echo "make test          backend tests (+ frontend from P1.3)"
	@echo "make lint          ruff + mypy for the backend"
	@echo "make validate      validate content/ (strict: warnings fail)"
	@echo "make content-sync  validate, migrate the DB, upsert content (never touches learner data)"
	@echo "make migrate       apply Alembic migrations to data/ddia.db"
	@echo "make api           run the API on http://127.0.0.1:8000 (docs at /docs)"
	@echo "make types         regenerate frontend/src/api/{openapi.json,schema.d.ts} from the API"
	@echo "make state         regenerate docs/build/STATE.md from build-state.json"
	@echo "make extract       re-run Phase 0 PDF extraction into source/ (needs poppler-utils)"
	@echo "make check-tools   show versions of python, uv, bun and pdftotext"

setup:
	cd backend && uv sync

test: test-backend

test-backend:
	$(UV_RUN) pytest

lint:
	$(UV_RUN) ruff check app tests alembic/env.py
	$(UV_RUN) ruff format --check app tests
	$(UV_RUN) mypy

validate:
	$(UV_RUN) python -m app.content.cli validate --strict

content-sync:
	$(UV_RUN) python -m app.content.cli sync

migrate:
	$(UV_RUN) alembic upgrade head

api:
	$(UV_RUN) uvicorn app.main:create_app --factory --reload --host 127.0.0.1 --port 8000

# API contract -> TypeScript. Run after changing app/api/schemas.py or any router; commit both files.
types:
	$(UV_RUN) python -m app.openapi_dump ../frontend/src/api/openapi.json
	cd frontend && bunx openapi-typescript@7 src/api/openapi.json -o src/api/schema.d.ts

state:
	$(PY) scripts/render_state.py

extract:
	$(PY) scripts/extract_pdf.py

check-tools:
	@$(PY) --version
	@uv --version
	@echo "bun $$($(BUN) --version)"
	@pdftotext -v 2>&1 | head -1

dev:
	@echo "'make $@' is not implemented yet (P1.3, see docs/build/STATE.md)"; exit 1
