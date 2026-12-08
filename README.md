# DDIA Study

A local, single-user study companion for *Designing Data-Intensive Applications* (Martin Kleppmann):
modules, glossary, search, quizzes, flashcards, exercises and progress tracking. Read the book alongside it.

> Status: complete. All 12 chapters are written, every feature is built, and the final audit is in `docs/build/AUDIT.md`.
> See `docs/build/STATE.md` for build progress.

## Disclaimer

This is an unofficial, non-commercial study companion. It is not affiliated with, sponsored by or endorsed by
Martin Kleppmann or O'Reilly Media. *Designing Data-Intensive Applications* is © Martin Kleppmann, published by
O'Reilly Media; the title is used only to say which book this companion follows.

The repository contains none of the book's text or figures. The explanations, quizzes, flashcards, exercises and
diagrams are written from scratch, and page numbers point you to the book to read. You need your own copy of the book, from
[O'Reilly](https://www.oreilly.com/library/view/designing-data-intensive-applications/9781491903063/) or another
bookseller. The PDF extraction step reads your copy locally, and its output stays in `source/`, which is
never committed.

## License

The application code is under the [MIT license](LICENSE). The study material in `content/` is under
[CC BY-NC-SA 4.0](content/LICENSE.md): free to share and adapt for non-commercial use, with credit, under the same
license. Neither license covers the book itself.

## What it does

The course is a territory you chart: each chapter is a route of sections that ink in as you learn them.

- **Chart** (home): the whole book. Due reviews and concepts that need work come first, then "continue reading".
- **Reader:** each section's explanation, diagrams (enlarge to zoom), trade-offs, real systems, an interview angle and
  check-yourself questions, always with the book pages to read. Term hover cards and private notes sit in the margin.
- **Review:** flashcards from the sections you mark done, scheduled with SM-2. Recall first, then show the answer
  and grade it (Space, then 1–4).
- **Practice:** mixed practice across chapters, a 36-question final exam and an interview drill. Each chapter also
  has its own quiz, opened from the chapter page.
- **Survey:** reviews, weak concepts (a mastery score from quizzes and cards), coverage by part, quiz history, and
  export or import of your data.
- **Glossary and Concepts:** 358 terms, each with where it is taught; the concept map shows how they connect and
  which chapters build on which.
- **Search** (`/`): sections, terms, questions and your notes.

Day and night charts follow your system until you choose one in the header. The app is keyboard-usable and aims
for WCAG 2.2 AA (`docs/ACCESSIBILITY.md`).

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
| `make web` | Run only the frontend dev server |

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

- `CLAUDE.md`: the session protocol the build followed. The full build spec it mentions is kept privately, outside the repo.
- `docs/ARCHITECTURE.md`: how content, app code and learner state fit together, and how to add a chapter.
- `docs/DESIGN.md`: visual design brief. `docs/ACCESSIBILITY.md`: accessibility audit and accepted exceptions.
- `docs/build/`: build ledger, session log and decisions.
