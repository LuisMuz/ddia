# DDIA Study

A local, single-user study companion for *Designing Data-Intensive Applications* (Martin Kleppmann):
modules, glossary, search, quizzes, flashcards, exercises and progress tracking. Read the book alongside it.

> Status: under construction. See `docs/build/STATE.md` for build progress.

## Requirements

- Python 3.12+ (from P1.1)
- [Bun](https://bun.sh) for the frontend (from P1.3): `bun install`, `bun run dev`. Not npm.
- `poppler-utils` (`pdftotext`, `pdfinfo`) for the one-time PDF extraction

## Your copy of the book

Put your PDF at `source/ddia.pdf` (here a link to `source/ddia-new.pdf`, the 1st edition of March 2017). Everything under `source/` is gitignored and never committed.
Run `make extract` once to build `source/toc.json` and the per-chapter extracts.

## Make targets

| Target | Does |
| --- | --- |
| `make state` | Regenerate `docs/build/STATE.md` from the ledger |
| `make extract` | Phase 0 PDF extraction |
| `make check-tools` | Show Python, bun and pdftotext versions |
| `make dev` / `test` / `validate` / `content-sync` | Added in Phase 1 |

## Docs

- `AGENT_PROMPT.md`: full build spec. `CLAUDE.md`: session protocol.
- `docs/DESIGN.md`: visual design brief.
- `docs/build/`: build ledger, session log and decisions.
