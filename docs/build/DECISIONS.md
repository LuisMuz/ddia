# Decisions

Short records, newest first. Format: date, decision, why, alternatives.

## D-006 · 2026-12-06 · Checkpoints are also units in the ledger
- **Decision:** Units A, B, C and D sit in `units` in build order, mirroring the `checkpoints` object, so
  `next_unit` reaches them naturally. A stops for user review; B, C and D cross-link terms within a part and add a tag.
- **Why:** If checkpoints exist only in a side object, nothing ever schedules them.
- **Alternatives:** Leave checkpoints outside `units` and rely on the agent to remember them (fragile).

## D-005 · 2026-12-06 · Phase 2 unit splits (~30 book pages per unit)
- **Decision:** 20 content units plus C12, built from the stub sections:
  C02a (s01–s03) / C02b (s04–s05), C03a (s01–s02) / C03b (s03–s04), C04, C05a (s01–s03) / C05b (s04–s05), C06,
  C07a (s01–s03) / C07b (s04–s05), C08a (s01–s03) / C08b (s04–s05), C09a (s01–s03) / C09b (s04–s05) /
  C09c (s06–s07), C10a (s01–s03) / C10b (s04), C11a (s01–s02) / C11b (s03–s04). Ch 1 is P1.4.
  In a split chapter, each unit appends its own quiz questions, flashcards, at least one exercise and its resources
  to the module files. The unit flagged `finalizes_module` writes the module summary, objectives and prerequisites,
  and sets `content_status: complete`.
- **Why:** Spec §8 budget: about 30 pages of extract per session. Units split at section boundaries.
- **Alternatives:** One unit per chapter (Ch 9 is 55 pages; too big for one session).

## D-004 · 2026-12-06 · Chapter 12 is missing: unit C12 is blocked
- **Decision:** The supplied PDF is the 1st edition's *Sixth Early Release* (2016-07-11). Its TOC lists 11 chapters,
  the file stops partway through Ch 11's reference list, and there is no glossary or index. The course has
  11 modules. C12 ("The Future of Data Systems") is in the ledger as `blocked`, and Checkpoint D does not depend on it.
- **Why:** Spec §2: the PDF's TOC is the only source of truth; we do not write Ch 12 from memory.
- **Alternatives:** Write Ch 12 from memory (violates the accuracy rules). Unblock if the user provides a copy containing it.

## D-003 · 2026-12-06 · Module sections = TOC level-1 headings, long ones split
- **Decision:** One section per TOC level-1 heading inside a chapter. "Summary" is not a section; it feeds the
  module summary and key takeaways. Level-1 headings over ~13 pages are split at level-2 boundaries
  (table `SPLITS` in `scripts/build_stubs.py`). Each section lists the TOC headings it `covers`. The result is
  51 sections of 3–14 pages. Section ranges share their boundary page, because headings start mid-page
  (spec §4 example does the same).
- **Why:** Level-2 headings would give ~150 sections of 1–2 pages, too thin for the full section template and
  3 quiz questions each. Unsplit level-1 headings reach 22 pages, too long for one reading. IDs are permanent,
  so splits had to be fixed now, before content exists.
- **Alternatives:** Splitting later (would renumber section IDs, which the ID contract forbids).

## D-002 · 2026-12-06 · Page numbers follow the learner's copy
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
