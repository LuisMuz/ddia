# DDIA Study

An unofficial study app for *Designing Data-Intensive Applications* (Martin Kleppmann, 1st edition, 2017): all 12
chapters explained in original words, with quizzes, spaced-repetition flashcards, a glossary and progress tracking.

All the content is in this repo, so the app runs without the book. It is meant to be read alongside the book: every
section ends with the pages to read.

## Quick start

Needs Python 3.12+ with [uv](https://docs.astral.sh/uv/), and [Bun](https://bun.sh).

```bash
git clone https://github.com/LuisMuz/ddia.git
cd ddia
make setup   # install backend (uv) and frontend (bun) dependencies
make dev     # open http://localhost:5173
```

Your progress is saved in `data/ddia.db`. Back it up from **Survey → Export**.

## What's inside

- **Chart:** the course map. Due reviews and weak concepts come first, then "continue reading".
- **Reader:** explanation, diagrams, trade-offs, real systems, interview angle and check-yourself questions per
  section, with the book pages to read. Term cards and private notes in the margin.
- **Review:** flashcards scheduled with SM-2. Space shows the answer, 1–4 grades it.
- **Practice:** a quiz per chapter, mixed practice, a final exam and an interview drill.
- **Survey:** mastery, weak concepts, quiz history, export and import.
- **Glossary and Concepts:** 358 terms, and a map of how they connect.
- **Search:** press `/`.

Day and night themes, keyboard-friendly, aiming for WCAG 2.2 AA.

## Make targets

| Target | Does |
| --- | --- |
| `make setup` | Install dependencies |
| `make dev` | Load content, run the API (:8000) and the app (:5173) |
| `make api` / `make web` | Run only the API (docs at `/docs`) or only the app |
| `make test` / `make lint` | pytest and Vitest; ruff, mypy, eslint and prettier |
| `make validate` | Check `content/` (strict) |
| `make content-sync` | Load `content/` into the database; never touches your progress |
| `make migrate` | Apply database migrations |
| `make types` | Regenerate the frontend API types after API changes |
| `make state` | Regenerate `docs/build/STATE.md` from the build ledger |
| `make extract` | Extract your PDF for content work (see below) |
| `make check-tools` | Show tool versions |

## Editing content

1. Edit files in `content/` (schemas in `backend/app/content/schemas.py`).
2. `make validate`, then `make content-sync`.
3. Never renumber an ID. If one must change, record it in `content/id-migrations.json`.

**Working from the book (optional).** Only needed to write or update content. Put your PDF at `source/ddia.pdf`,
install `poppler-utils`, and run `make extract` for per-chapter text with page markers. `source/` is gitignored.

## Docs

- `docs/ARCHITECTURE.md`: how content, code and learner data fit together, and how to add a chapter.
- `docs/DESIGN.md` and `docs/ACCESSIBILITY.md`: design brief and accessibility audit.
- `docs/build/`: build ledger, session log, decisions and the final audit. `CLAUDE.md`: the build's session protocol.

## Disclaimer

A free, non-commercial study companion. It is not sold, has no ads, and is not affiliated with or endorsed by
Martin Kleppmann or O'Reilly Media. The repo
contains none of the book's text or figures. Get the book from
[O'Reilly](https://www.oreilly.com/library/view/designing-data-intensive-applications/9781491903063/) or any
bookseller.

## License

Code: [MIT](LICENSE). Study material in `content/`: [CC BY-NC-SA 4.0](content/LICENSE.md). Neither covers the book.
