# Architecture

DDIA Study is a local, single-user study app for *Designing Data-Intensive Applications* (1st edition, 12
chapters). This document describes the frozen architecture at tag `v0.1-architecture`. After this point, adding a
chapter means adding files under `content/` only. App code changes only in framework units (`F-<name>`) and the
Phase 3 units (X1–X6).

## Three separate things

| | Where | Who writes it | Changes how |
| --- | --- | --- | --- |
| **Content** | `content/` (JSON + Markdown) | authored per chapter | `make content-sync` |
| **App code** | `backend/`, `frontend/` | framework units only | code review + tests |
| **Learner state** | `data/ddia.db`, `learner_*` tables | the app, as you study | API calls, export/import |

Content sync rewrites the `content_*` tables and the search index and **never touches `learner_*` tables**.
Learner rows refer to content by stable string IDs (`ch05.s02`, `ch05.q07`, term slugs). If an ID ever has to
change, add an entry to `content/id-migrations.json`; the next sync renames the learner rows that use it.

```mermaid
flowchart LR
  pdf["source/ddia.pdf (local only)"] --> ex["source/extracted/ (local only)"]
  ex -->|"author in own words"| content["content/"]
  content -->|"make validate"| val{"validator"}
  val -->|"make content-sync"| ctables[("content_* tables + fts_content")]
  ctables --> api["FastAPI /api"]
  ltables[("learner_* tables + fts_notes")] <--> api
  api <--> web["React app"]
```

## Repository layout

```
content/                 course.json, id-migrations.json, glossary/<slug>.json,
                         modules/chNN-<slug>/{module.json, sections/*.md, quiz.json,
                         flashcards.json, exercises.md, resources.json}
backend/app/
  config.py              Settings (env DDIA_CONTENT_DIR, DDIA_DB_PATH), MasteryThresholds, ReviewSettings, PracticeSettings, ContentRules
  content/               schemas (Pydantic), loader, markdown helpers, validator, sync, CLI
  models/                SQLAlchemy: content.py (read-only to the API), learner.py (read-write)
  repositories/          queries, one module per table family
  services/              course, progress, mastery, quiz, practice, review, glossary, concepts, search, notes, dashboard, backup
  api/                   schemas.py (API models, separate from content schemas), routers/, deps.py
backend/alembic/         migrations: 0001 schema, 0002 content_meta + FTS5 tables, 0003 learner_card_reviews
backend/tests/           content validator, sync, API (pytest)
frontend/src/
  api/                   openapi.json + generated schema.d.ts, typed openapi-fetch client, Readable<> aliases
  hooks/                 TanStack Query hooks and query keys
  app/                   routes, shell, not-found/error screen
  components/            Waypoint, RouteGlyph, QueryState, markdown/ (renderer, term links, Mermaid)
  features/              map, reader, module, quiz, glossary, search, survey
  lib/                   formatting helpers, ink-in queue, relative time
scripts/                 extract_pdf.py, build_stubs.py, ledger.py, render_state.py
docs/                    DESIGN.md, ARCHITECTURE.md, build/ (ledger, STATE, SESSION_LOG, DECISIONS)
source/                  the learner's PDF and extracts; gitignored, never committed
```

## Content model

`content/course.json` lists the parts and their modules in order. Each module folder holds:

- **`module.json`**: id, title, book pages, `content_status` (`stub` or `complete`), summary, learning objectives,
  prerequisites, and sections. Each section has its id, file, book pages, estimated minutes, `covers`, `terms` (the
  terms it introduces, in reading order) and `key_takeaways`.
- **`sections/NN-<slug>.md`**: the nine fixed headings, in order: Big idea, Explanation, Diagram, Trade-offs, In
  real systems, Pitfalls and misconceptions, Interview angle, Check yourself, Read in the book. Terms are linked
  inline as `[[slug|text]]`. Diagrams are Mermaid code blocks. Check-yourself answers are `<details>` blocks.
- **`quiz.json`**: questions of type `single`, `multi`, `true_false`, `short_answer` and `scenario`. Each has an
  explanation, a `section_ref`, `concepts` (term slugs) and a difficulty of 1–3. Short answers and scenarios
  without options are self-graded against a model answer.
- **`flashcards.json`**: front, back, concepts, section reference.
- **`exercises.md`**: `## Exercise …` headings, each with hints and a folded solution outline.
- **`resources.json`**: `resources` (URL opened and checked, with `verified_on`) and `resources_todo` (no URL until
  someone verifies one).

Glossary terms live in `content/glossary/<slug>.json`: term, aliases, definition (60 words max), optional long
explanation, related slugs (which must exist), and the first section that introduces the term.

### Validation

`make validate` (strict) loads everything through the Pydantic schemas and reports errors, warnings and info.
Structural problems (bad IDs, broken references, an unknown `[[slug]]`, answer indexes out of range) are always
errors. For a `complete` module the validator also checks the definition of done from `ContentRules`:

- at least 3 questions per section, at least 30% scenario questions, and difficulties 1, 2 and 3 all present;
- 2–3 check-yourself items per section;
- 2–4 exercises, each with hints and a solution;
- 3–8 resources;
- definitions within the word limit;
- every introduced term has a flashcard;
- the section headings, and "pp." in Read in the book.

A `stub` module only has to be structurally sound, so the course map can show all 12 chapters from day one.

## Backend

FastAPI app factory `app.main:create_app(settings)`. On startup it runs Alembic migrations, so a new database file
works without a manual step. SQLite runs in WAL mode with foreign keys on.

Layers: router → service → repository → models. Routers only translate HTTP. Services hold the rules (grading,
mastery, conflict checks). Typed errors (subclasses of `DomainError` in `errors.py`, such as `ContentNotFoundError`, `InvalidRequestError` and `ProgressConflictError`)
are mapped to one JSON error shape `{error: {code, message}}`.

| Endpoint | Purpose |
| --- | --- |
| `GET /api/course` | parts → modules → sections with learner status, for the map |
| `GET /api/modules/{id}` | chapter overview, sections, exercises, resources, quiz summary |
| `GET /api/sections/{id}` | section body, terms (reading order), pages, prev/next, learner state |
| `PUT /api/progress/sections/{id}` | set status `not_started` / `reading` / `done` |
| `POST /api/progress/sections/{id}/visit` | record a visit (feeds "continue reading") |
| `GET /api/glossary`, `GET /api/terms/{slug}` | term list (filter by text or module), term detail with backlinks |
| `GET /api/search?q=&type=` | FTS5 over sections, terms, questions and your notes, with highlighted snippets |
| `GET /api/quiz/{module}`, `POST /api/quiz/{module}/attempts`, `GET …/attempts` | quiz, graded attempt, history |
| `GET/PUT /api/notes/{section}` | one note per section, indexed for search |
| `GET /api/practice/{mixed,exam,drill}?modules=&count=&seed=`, `POST …/attempts`, `GET …/attempts` | cross-chapter set (seeded), graded attempt, history |
| `GET /api/concepts` | concept map: chapters with prerequisites, every term in course order with mastery, related-term edges |
| `GET /api/review/due`, `POST /api/review/{card}` | today's review queue (due, then new); record a grade, get the new schedule |
| `GET /api/dashboard` | progress by part, study next, review counts, weak concepts, quiz summary, recent activity |
| `GET /api/export`, `POST /api/import[?force=true]` | learner state as one JSON file (version 2 adds card reviews; version 1 still imports); 409 if older than local changes |

**Mastery** (`services/mastery.py`, thresholds in `MasteryThresholds`): a section is *done* when you mark it. It is
*mastered* when it is done and you score at least 80% on the questions that cover it: those whose `section_ref`
is the section, or that test a term it lists. The latest answer to each question counts. A module is mastered
when all its sections are, and its latest quiz attempt is at least 80%.
Concept scores come from the questions tagged with that concept, and partial self-grades count 0.5. Mastery is
computed on read, never stored, so changing a threshold needs no data migration.

**Spaced repetition** (`services/review.py`, numbers in `ReviewSettings`): `learner_card_reviews` is an append-only
log of grades (again, hard, good, easy). Each card's SM-2 schedule is derived by replaying its reviews, so nothing
else is stored and export/import carries only the log. A card joins the queue when its section is marked done, at
most 20 new cards a day; due cards come first, most overdue first.

**Practice** (`services/practice.py`, sizes in `PracticeSettings`): sets are drawn with a seeded RNG across chapters,
one chapter at a time, weak and unpractised concepts first. Mixed practice defaults to chapters with a section done;
the exam takes three auto-graded questions per chapter across difficulty levels and reveals answers only at the end;
the drill serves open (self-graded) questions with the section's "Interview angle". Attempts go in
`learner_quiz_attempts` with `module_id` set to the mode, so they count towards section and concept mastery.

**Concept mastery** (`concept_mastery` in `services/mastery.py`): an exponential moving average (alpha 0.3) per
concept over quiz answers (points 0-1) and card reviews (again 0, hard 0.5, good 0.8, easy 1), oldest first, so
recent evidence counts most. Concepts under 60% are the weak list. The dashboard's `study_next` orders due reviews,
then the weakest concept, then new cards, then the next section to read.

**Search**: `fts_content` is rebuilt from content on every sync. `fts_notes` is kept in step by the notes service
and by import. User input is always quoted token by token, so FTS operators in a query are never interpreted.

## Frontend

Vite + React 19 + TypeScript (strict), React Router, TanStack Query, Tailwind CSS v4 with the tokens from
`docs/DESIGN.md`. The API contract is code-generated: `make types` dumps `openapi.json` and regenerates
`schema.d.ts`. Components use the aliases in `api/types.ts`, never hand-written response shapes.

| Route | Screen |
| --- | --- |
| `/` | course map: parts as regions, chapters as territories, sections as waypoints on one road |
| `/read/:sectionId` | reader: route rail, reading column, margin with your note and term sidenotes |
| `/modules/:moduleId` | chapter overview |
| `/quiz/:moduleId` | quiz player: commit before reveal, self-grade open answers, results by section and concept |
| `/practice`, `/practice/:mode?seed=` | practice hub; mixed practice, final exam or interview drill run |
| `/concepts` | concept map: a route per chapter, a stop per term, related-term curves, prerequisite arcs; `?term=` selects |
| `/review` | flashcard review: one card, answer folded until shown, self-grade with interval hints |
| `/survey` | progress report: reviews, needs work, continue reading, coverage, quiz history, export/import |
| `/glossary`, `/glossary/:slug` | glossary and term pages |
| `/search` | search results with kind filters |

The Markdown pipeline is react-markdown, then remark-gfm, then rehype-raw, then rehype-sanitize (an allow-list with `mark`
and the `term:` link protocol). `[[slug|text]]` becomes a term link with a definition card. Mermaid loads lazily,
themed from the tokens.

## How to add a chapter (Phase 2)

1. Read the chapter extract range in `source/extracted/`. Never load the whole PDF.
2. Write the section files, glossary terms, quiz, flashcards, exercises and resources (verify every URL in the
   session; otherwise use `resources_todo`), then fill `module.json` and set `content_status: complete`.
3. `make validate` must report 0 errors and 0 warnings; `make content-sync`; `make test`.
4. Re-read the extract for gaps, open the chapter in the app, and record the unit in the ledger.

If a chapter needs something the app cannot do, finish the chapter without it and add a pending `F-<name>` unit.

## Testing and tooling

- `make test`: pytest (content validator, sync, every endpoint) and Vitest + Testing Library (reader, quiz player,
  map, shell, import conflict, term links, grading).
- `make lint`: ruff, ruff format, mypy (strict), eslint, prettier.
- `make dev`: content-sync, then the API on :8000 and Vite on :5173 (proxied `/api`).
- `make state`: renders `docs/build/STATE.md` from the ledger.

Decisions behind these choices are in `docs/build/DECISIONS.md` (D-001 to D-013).
