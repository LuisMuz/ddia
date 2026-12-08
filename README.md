# DDIA Study

A local, single-user study companion for *Designing Data-Intensive Applications* (Martin Kleppmann):
modules, glossary, search, quizzes, flashcards, exercises and progress tracking. Read the book alongside it.

> Status: the app is complete and Parts I and II (chapters 1–9) are fully written; chapters 10–12 are being added one at a time.
> See `docs/build/STATE.md` for build progress.

## Requirements

- Python 3.12+ and [uv](https://docs.astral.sh/uv/) for the backend (`make setup` runs `uv sync` in `backend/`)
- [Bun](https://bun.sh) for the frontend: `cd frontend && bun install`. Not npm.
- `poppler-utils` (`pdftotext`, `pdfinfo`) for the one-time PDF extraction

## Your copy of the book

Put your PDF at `source/ddia.pdf` (here a link to `source/ddia-new.pdf`, the 1st edition of March 2017). Everything under `source/` is gitignored and never committed.
Run `make extract` once to build `source/toc.json` and the per-chapter extracts.

## Make targets

| Target | Does |
| --- | --- |
| `make setup` | Install backend dependencies into `backend/.venv` (uv) |
| `make validate` | Validate `content/` (strict: definition-of-done warnings fail) |
| `make content-sync` | Validate, migrate `data/ddia.db`, upsert content. Never touches learner data |
| `make migrate` | Apply Alembic migrations |
| `make api` | Run the API at http://127.0.0.1:8000 (interactive docs at `/docs`) |
| `make types` | Regenerate `frontend/src/api/openapi.json` and `schema.d.ts` after API changes |
| `make test` / `make lint` | pytest and Vitest; ruff, mypy, eslint and prettier |
| `make state` | Regenerate `docs/build/STATE.md` from the ledger |
| `make extract` | Phase 0 PDF extraction |
| `make check-tools` | Show Python, uv, bun and pdftotext versions |
| `make dev` | Sync content, then run the API (:8000) and the app at http://localhost:5173 |

## Use it

`make setup`, `cd frontend && bun install`, then `make dev` and open http://localhost:5173. Your progress lives in
`data/ddia.db`; export it from the Survey page to keep a backup.

## Content workflow

1. Edit files under `content/` (schemas: `backend/app/content/schemas.py`).
2. `make validate`. Errors are broken data or references. Warnings are definition-of-done gaps in
   modules marked `complete`. Draft modules only report info (`--verbose`).
3. `make content-sync` loads the content into SQLite.
4. Never renumber an ID. If one must change, add it to `content/id-migrations.json`; sync renames learner rows.

## Docs

- `AGENT_PROMPT.md`: full build spec. `CLAUDE.md`: session protocol.
- `docs/ARCHITECTURE.md`: how content, app code and learner state fit together, and how to add a chapter.
- `docs/DESIGN.md`: visual design brief.
- `docs/build/`: build ledger, session log and decisions.
