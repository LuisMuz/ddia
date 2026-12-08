# Final audit (X6)

Run on 2026-12-07 over the whole course: 12 chapters, 58 sections, 358 terms, 289 questions, 528 flashcards,
35 exercises and 90 resources.

## Content by chapter

| Chapter | Sections | Terms | Questions | Scenario share | Cards | Exercises | Resources | Diagrams |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 4 | 35 | 20 | 45% | 46 | 3 | 8 | 4 |
| 2 | 5 | 41 | 25 | 44% | 56 | 3 | 8 | 5 |
| 3 | 4 | 47 | 20 | 45% | 59 | 3 | 8 | 4 |
| 4 | 3 | 23 | 16 | 38% | 30 | 3 | 6 | 3 |
| 5 | 5 | 37 | 23 | 43% | 46 | 3 | 8 | 5 |
| 6 | 5 | 17 | 17 | 41% | 26 | 2 | 4 | 5 |
| 7 | 5 | 29 | 25 | 36% | 42 | 3 | 8 | 5 |
| 8 | 5 | 23 | 23 | 35% | 36 | 3 | 8 | 5 |
| 9 | 7 | 22 | 35 | 31% | 40 | 3 | 8 | 7 |
| 10 | 4 | 30 | 25 | 36% | 50 | 3 | 8 | 4 |
| 11 | 5 | 32 | 29 | 31% | 52 | 3 | 8 | 5 |
| 12 | 6 | 22 | 31 | 32% | 45 | 3 | 8 | 6 |
| **Total** | **58** | **358** | **289** | **37%** | **528** | **35** | **90** | **58** |

Every chapter meets the definition of done (spec §9):

- at least 3 questions per section, with at least 30% scenarios;
- 2–4 exercises;
- 3–8 verified resources;
- at least one diagram per section.

## Links

- All 90 resources (89 distinct URLs) have a title, kind, reason and `verified_on`. Rechecked today: 87 returned
  HTTP 200. The two dev.mysql.com pages refuse scripted clients (403), but they loaded through the fetch tool with the
  expected titles.
- 13 resources wait in `resources_todo`: pages that could not be opened, so no link was invented for them.
- Content Markdown has no relative links. The validator checks every `[[term]]` link and section reference.
- The only two bare URLs in the content are example text (an RDF namespace and Spark's localhost UI), not links.

## Quiz answers against explanations

- **Shape checks:** answer indexes are in range, options are not duplicated, true/false answers are booleans and
  open questions have model answers. No problems.
- **Explanations naming a wrong option:** a word-overlap check flagged 7 single-choice questions where the explanation
  shares more words with a wrong option than with the answer. All 7 were read and are correct; their explanations
  name the wrong options to rule them out.
- **Fixed, true/false bias:** 39 of 46 true/false answers were False, so always guessing False scored 85%. 14 were
  restated as true claims with the same reasoning, giving 21 True and 25 False.
- **Fixed, select-all questions:** in 4 questions (ch08.q05, ch08.q14, ch09.q27, ch12.q23) every option was correct.
  Each now has one plausible wrong option, ruled out in its explanation.
- **Fixed, longest-option tell (2026-12-08):** the correct option was the single longest in 98 of 126 single-choice
  questions (78%), so "pick the longest" beat chance. In 63 questions the wrong options were made as detailed and
  plausible as the answer (and 8 answers were tightened), leaving 35 of 126 (28%), close to the one in four expected
  by chance. Not all 98 were changed, or "never pick the longest" would become the new tell. Checked with
  `audit_quiz.py` from the book-to-course skill.
- **Answer positions:** for four-option single-choice questions the correct answer is spread 27/35/38/26 across
  positions 1–4.
- **Learner data:** answers stored before these edits keep their recorded points.

## Validator and builds

- `validate --strict --verbose`: 0 errors, 0 warnings, 0 info.
- A sync into a fresh database loads all content, and re-syncing renames no learner IDs.
- `make lint` is clean (ruff, mypy, eslint, prettier), and `make test` passes: 129 backend and 49 frontend tests.
- `bun run build` succeeds. The main bundle is 815 kB (242 kB gzipped); Mermaid and its layout engine load only when a
  diagram appears.
- **Clean clone:** following the README (`make setup`, `bun install`, `make content-sync`, `make test`, type-check)
  works from a fresh clone. `source/` and databases are not tracked.
- Accessibility is audited separately in `docs/ACCESSIBILITY.md`.

## Known limits

- The concept map scrolls sideways on phones, inside its own box.
- New-card limits and "today" use UTC day boundaries.
- The Checkpoint A review request is still open. Feedback will be applied when it arrives.
