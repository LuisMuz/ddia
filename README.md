# DDIA Study

A local, single-user study companion for *Designing Data-Intensive Applications* (Martin Kleppmann):
modules, glossary, search, quizzes, flashcards, exercises and progress tracking. Read the book alongside it.

> Status: under construction. See `docs/build/STATE.md` for build progress.

## Requirements

- Python 3.12+, Node 20+ (from P1.1 / P1.3)
- `poppler-utils` (`pdftotext`, `pdfinfo`) for the one-time PDF extraction

## Your copy of the book

Put your PDF at `source/ddia.pdf`. Everything under `source/` is gitignored and never committed.
Run `make extract` once to build `source/toc.json` and the per-chapter extracts.

## Make targets

| Target | Does |
| --- | --- |
| `make state` | Regenerate `docs/build/STATE.md` from the ledger |
| `make extract` | Phase 0 PDF extraction |
| `make dev` / `test` / `validate` / `content-sync` | Added in Phase 1 |

## Docs

- `AGENT_PROMPT.md`: full build spec. `CLAUDE.md`: session protocol.
- `docs/DESIGN.md`: visual design brief.
- `docs/build/`: build ledger, session log and decisions.
