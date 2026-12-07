# Decisions

Short records, newest first. Format: date, decision, why, alternatives.

## D-014 · 2026-12-07 · Framework unit for clipped diagram labels
- **Decision:** add unit `F-diagram-labels` after C02b and make C03a depend on it.
- **Why:** C02b's render check found Mermaid labels that wrap to an extra line and get clipped (ch01.s04, ch02.s05).
  After Checkpoint A, content units must not change app code, and rewording labels chapter by chapter would hide a
  bug that every later diagram can hit.
- **Alternatives:** shorten labels in content only (fragile; the bug returns with every new diagram), or fix it inside
  C02b (breaks the rule that content units do not touch app code).

## D-013 · 2026-12-07 · Frontend structure and design choices (P1.3)
- **Decision:**
  - Stack as spec'd, with TypeScript pinned to ~6.0: typescript-eslint does not support TS 6.1+ yet.
  - API types come only from `src/api/schema.d.ts` (generated). Aliases in `src/api/types.ts` wrap them in
    openapi-fetch's `Readable<>`, which is what responses actually have (tuples become arrays).
    Components read and write only through hooks in `src/hooks/api.ts`; ESLint forbids `fetch` elsewhere.
  - Routes: `/` chart, `/survey`, `/modules/:id`, `/read/:sectionId`, `/quiz/:moduleId`, `/glossary`,
    `/glossary/:slug`, `/search?q=&type=`. Routes are a plain array so tests mount them in a memory router.
  - Course map: HTML text with per-chapter SVG route strips. Strips alternate direction down a region, so the
    road between chapters runs in the side gutter and never crosses text. Waypoints are real links with full
    aria labels; status is shape, never colour alone.
  - The single motion (ink-in) is queued per surface (`lib/inkIn.ts`): the rail plays it when the section is
    marked done, and the chart plays it the next time it draws that waypoint.
  - Done green changed from `#6F9A6B` to `#4E8A5E`. The dataviz validator failed the old pair on the
    normal-vision floor (ΔE 13.3 against ochre). The new pair gives ΔE 11.5 (protan) and 18.4 (normal).
  - Visual review cut two accessories: topographic contour rings behind regions (they collided with chapter
    labels and competed with the route) and an offset shadow on term cards.
- **Why:** These keep the one bold element legible at every width, keep API shapes from drifting, and make
  every screen testable without a server.
- **Alternatives:** One full-chart SVG with text inside it (no text wrapping, poor at narrow widths). Measuring
  every road from the DOM (fragile). A chart library for coverage (a miniature of the chart says more, in the
  same visual language).

## D-012 · 2026-12-07 · Commit message convention
- **Decision:** Every commit is `<type>(<unit>): <imperative summary>`, in the style of Conventional Commits.
  The unit ID is the scope; leave it out for work outside a unit. Types:
  - feat, fix, refactor, perf, test, docs, style
  - infra: tooling, dependencies, Makefile, build config
  - db: schema and migrations
  - content: files under `content/`
  - chore: ledger and state bookkeeping

  The full rule is in `CLAUDE.md`. It replaces spec §10's "messages prefixed by the unit ID" and the earlier
  `"<unit>: <sub-step>"` form. Older commits keep their old messages; history is not rewritten.
- **Why:** User request, 2026-12-07. Typed messages make history scannable and tool-friendly, and the scope
  still links each commit to the ledger.
- **Alternatives:** Unit-only prefixes (the old form); a type with no unit scope (loses the ledger link).

## D-011 · 2026-12-06 · API design choices (P1.2)
- **Decision:**
  - **Quiz:** `GET /api/quiz/{module}` returns answers and explanations. Hiding them until the learner
    commits is a UI rule (retrieval before reveal); the server still grades every submitted attempt. Self-graded
    questions need `self_grade`, worth 1, `partial_credit` (0.5) or 0. Multi-select scores only when the set is
    exact. A missing response scores 0. An attempt may cover a subset of questions.
  - **Visits:** `POST /api/progress/sections/{id}/visit` records a visit for "continue where you left off".
    A first visit moves `not_started` to `reading`, and a visit never changes `done`.
  - **Mastery** (`services/mastery.py`): the latest answer per question counts. A section's covering questions
    are those with its `section_ref`, plus those whose concepts include a term the section lists.
  - **Search:** FTS5 tables `fts_content` (rebuilt by content sync) and `fts_notes` (maintained by the notes
    service and import), using the porter + unicode61 tokenizer. User input is reduced to quoted words with a
    prefix match on the last word, so FTS operators never reach SQLite. Snippets are HTML-escaped, with `<mark>`
    added after escaping.
  - **Import** replaces all learner state in one transaction. It refuses with 409 `progress_conflict` if the
    database has changes newer than the export's `exported_at`, unless `?force=true`. Export datetimes must be
    timezone-aware.
  - **Course metadata** lives in a `content_meta` table, written by sync.
  - **App and types:** start the app with `uvicorn app.main:create_app --factory`, which migrates at startup.
    Every route has an explicit camelCase `operationId`. TypeScript types come from `openapi-typescript@7`
    via `bunx` (`make types`), and a test fails if the committed `openapi.json` drifts from the API.
- **Why:** The simplest design that meets spec §3 and §5. The safety-critical paths (import, search input)
  fail loudly instead of losing data or erroring.
- **Alternatives:**
  - A per-question "check" endpoint that hides answers (more round trips, no real security gain for a
    single-user local app).
  - LIKE-based search (no ranking, no snippets).

## D-010 · 2026-12-06 · Validator severities and section template format
- **Decision:** Validation issues have three levels:
  - error: schema problems, broken references, template headings missing or out of order. Always fails, and sync refuses to run.
  - warning: spec §9 definition-of-done gaps on `complete` modules. Fails `make validate`, which is strict.
  - info: the same checks on `draft` modules.

  Section files are checked for exactly the nine `##` headings of spec §4, in order. "Check yourself" items and
  exercise solutions are folded `<details><summary>…</summary>…</details>` blocks. Terms are linked as `[[slug]]` or
  `[[slug|text]]`. Exercises are `## Exercise …` headings in `exercises.md`.
- **Why:** Split chapters (a/b units) stay `draft` between sessions without failing CI. A unit is done only when
  its module validates clean in strict mode.
- **Alternatives:** One severity (blocks partial work); no structure checks (template drift).

## D-009 · 2026-12-06 · Backend tooling and data layout
- **Decision:**
  - uv manages `backend/.venv`; `requires-python >= 3.12`, developed on 3.14.
  - Plain SQLAlchemy 2 typed ORM, not SQLModel.
  - Content tables are prefixed `content_`, learner tables `learner_`. Learner tables have no foreign keys into
    content tables; they use stable ID strings.
  - Content sync upserts each table and deletes stale content rows in one transaction, and the database is
    migrated to head first.
  - The migration ID is `0001`; app types are rendered as plain `sa.*` types, so migrations never import app code.
  - `httpx2` is used for TestClient (Starlette deprecated `httpx`).
  - The DB lives at `data/ddia.db` (gitignored); override with `DDIA_DB_PATH` and `DDIA_CONTENT_DIR`.
- **Why:** Content rows can then be replaced freely without touching learner data, which proves the
  "re-sync keeps progress" guarantee (`tests/test_sync.py`). SQLModel adds little over SQLAlchemy 2's `Mapped[]` typing.
- **Alternatives:** Foreign keys from learner to content (cascades would delete progress); delete-all-and-reinsert
  sync (works, but hides the upsert counts).

## D-008 · 2026-12-06 · Frontend package manager: bun
- **Decision:** Use bun for the frontend (`bun install`, `bun run`, `bunx`), not npm. The stack is otherwise as in
  spec §3. Bun is installed at `~/.bun/bin/bun`. The Makefile adds that directory to PATH, so make targets work
  before the shell profile is reloaded.
- **Why:** User request after reviewing P0.2.
- **Alternatives:** npm (spec default).

## D-007 · 2026-12-06 · Switch to the final 1st edition (12 chapters)
- **Decision:** The user supplied `source/ddia-new.pdf`, the 1st edition First Release (O'Reilly, March 2017,
  613 PDF pages, 12 chapters, with a Glossary on p.553 and an Index on p.559), and asked to drop the early release.
  `source/ddia.pdf` now links to it, and the old PDF was deleted. Page numbers are this edition's printed pages
  (PDF page = printed page + 22). Extraction, stubs and units were all regenerated.
- **Effects:**
  - D-002's page numbers and D-004 (C12 blocked) no longer apply.
  - The D-003 rule is kept: split level-1 headings of 14 or more pages. This gives 58 sections in 12 modules.
  - The D-005 unit splits were recomputed: C02a/b, C03a/b, C04, C05a/b, C06, C07a/b, C08a/b, C09a/b/c,
    C10a/b, C11a (s01–s03) / C11b (s04–s05), and C12a (s01–s03) / C12b (s04–s06).
  - Checkpoint D covers C10a–C12b.
  - Section IDs were renumbered once. This was safe: no learner data or content existed yet, and the stubs were
    regenerated from scratch. From here on, IDs are frozen.
- **Why:** The final text is what the learner reads, and it includes Ch 12.
- **Alternatives:** Keep the early release (missing Ch 12; different pagination from the print book).

## D-006 · 2026-12-06 · Checkpoints are also units in the ledger
- **Decision:** Units A, B, C and D sit in `units` in build order, mirroring the `checkpoints` object, so
  `next_unit` reaches them naturally. A stops for user review; B, C and D cross-link terms within a part and add a tag.
- **Why:** If checkpoints exist only in a side object, nothing ever schedules them.
- **Alternatives:** Leave checkpoints outside `units` and rely on the agent to remember them (fragile).

## D-005 · 2026-12-06 · Phase 2 unit splits (~30 book pages per unit) — superseded by D-007
- **Decision:** 20 content units plus C12, built from the stub sections:
  C02a (s01–s03) / C02b (s04–s05), C03a (s01–s02) / C03b (s03–s04), C04, C05a (s01–s03) / C05b (s04–s05), C06,
  C07a (s01–s03) / C07b (s04–s05), C08a (s01–s03) / C08b (s04–s05), C09a (s01–s03) / C09b (s04–s05) /
  C09c (s06–s07), C10a (s01–s03) / C10b (s04), C11a (s01–s02) / C11b (s03–s04). Ch 1 is P1.4.
  In a split chapter, each unit appends its own quiz questions, flashcards, at least one exercise and its resources
  to the module files. The unit flagged `finalizes_module` writes the module summary, objectives and prerequisites,
  and sets `content_status: complete`.
- **Why:** Spec §8 budget: about 30 pages of extract per session. Units split at section boundaries.
- **Alternatives:** One unit per chapter (Ch 9 is 55 pages; too big for one session).

## D-004 · 2026-12-06 · Chapter 12 is missing: unit C12 is blocked — superseded by D-007
- **Decision:** The supplied PDF is the 1st edition's *Sixth Early Release* (2016-07-11). Its TOC lists 11 chapters,
  the file stops partway through Ch 11's reference list, and there is no glossary or index. The course has
  11 modules. C12 ("The Future of Data Systems") is in the ledger as `blocked`, and Checkpoint D does not depend on it.
- **Why:** Spec §2: the PDF's TOC is the only source of truth; we do not write Ch 12 from memory.
- **Alternatives:** Write Ch 12 from memory (violates the accuracy rules). Unblock if the user provides a copy containing it.

## D-003 · 2026-12-06 · Module sections = TOC level-1 headings, long ones split (rule kept; numbers updated in D-007)
- **Decision:** One section per TOC level-1 heading inside a chapter. "Summary" is not a section; it feeds the
  module summary and key takeaways. Level-1 headings over ~13 pages are split at level-2 boundaries
  (table `SPLITS` in `scripts/build_stubs.py`). Each section lists the TOC headings it `covers`. The result is
  51 sections of 3–14 pages. Section ranges share their boundary page, because headings start mid-page
  (spec §4 example does the same).
- **Why:** Level-2 headings would give ~150 sections of 1–2 pages, too thin for the full section template and
  3 quiz questions each. Unsplit level-1 headings reach 22 pages, too long for one reading. IDs are permanent,
  so splits had to be fixed now, before content exists.
- **Alternatives:** Splitting later (would renumber section IDs, which the ID contract forbids).

## D-002 · 2026-12-06 · Page numbers follow the learner's copy — page numbers superseded by D-007
- **Decision:** All `book_pages` are this PDF's printed page numbers (PDF page = printed page + 22).
  This early release paginates differently from the final 2017 print (e.g. Ch 5 starts at p.145 here, p.151 in print).
  The PDF is `source/ddial.pdf`; `source/ddia.pdf` is a symlink to it, so the spec's path works.
- **Why:** "Read: pp. X–Y" must match the book the learner actually has open.
- **Alternatives:** Final-print page numbers (we cannot verify them from this source).

## D-001 · 2026-12-06 · Visual design direction recorded up front
- **Decision:** The user asked for a unique, learning-driven design with no generic AI look, using the
  frontend-design and claude-in-chrome skills. The direction ("survey chart") is in `docs/DESIGN.md`, with a
  summary in `CLAUDE.md`.
- **Why:** Frontend sessions start without memory, so the direction has to be written down before P1.3.
- **Alternatives:** Deciding the look inside P1.3 (risks drifting to template defaults).
