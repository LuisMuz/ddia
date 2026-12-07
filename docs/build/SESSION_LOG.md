# Session log

Newest first. Each entry: date, unit, what was done, how it was verified, what comes next, open questions.

## 2026-12-06 · P0.2 rework after user review (final edition, bun)
- **User feedback:**
  1. Use the 12-chapter PDF `ddia-new.pdf` and remove the old one.
  2. Update all pages to the new edition.
  3. Recalculate the splits.
  4. Keep the stack, but use bun instead of npm.
- **Done:**
  - Deleted `ddial.pdf`; `ddia.pdf` now links to `ddia-new.pdf`.
  - `extract_pdf.py` handles the final edition: TOC on PDF pp. 9–14, back matter, and `glossary.md` extraction.
  - Re-extracted 12 chapters, 3 part intros and the glossary.
  - Regenerated `course.json` and 12 stub modules (58 sections) from the updated `SPLITS`.
  - Rebuilt the ledger: 37 units, C12a/C12b added, P1.4 now covers pp. 3–22.
  - bun: added to the Makefile PATH, plus a `make check-tools` target; CLAUDE.md and README updated.
  - New decisions D-007 and D-008.
- **Verified:**
  - All 12 extracts have every page marker in range.
  - 181/181 TOC headings are found in the extracts, and no running headers or footers remain.
  - Page offset 22 checked at Ch 1 (p.3), Ch 10 (p.389), the Glossary (p.553) and the Index (p.559).
  - `make check-tools` reports bun 1.4.5. `make state` is clean.
- **Next:** P1.1, the backend core.
- **Open questions:** none.

## 2026-12-06 · P0.1 + P0.2 (first session)
- **Done:**
  - P0.1: scaffold, `.gitignore` (source/ ignored), CLAUDE.md, the design brief `docs/DESIGN.md` (user request:
    a unique, learning-driven design; use the frontend-design and claude-in-chrome skills), Makefile (`state`, `extract`),
    ledger and the helpers `scripts/ledger.py` and `scripts/render_state.py`.
  - P0.2:
    - Edition detected: 1st ed., Sixth Early Release, 2016-07-11, 491 PDF pages, 11 chapters, no Ch 12.
    - `scripts/extract_pdf.py` wrote `source/toc.json`, `source/extracted/ch01–ch11.md` and `part1–3.md`, with
      `<!-- p.N -->` markers and `## References` after each chapter body.
    - `scripts/build_stubs.py` wrote `content/course.json` and 11 stub `module.json` files (51 sections).
    - Ledger: 20 content units, C12 blocked, checkpoints A–D as units.
- **Verified:**
  - Every chapter extract has a marker for every page in its range.
  - Every TOC heading (165 entries) is found as a heading in its extract.
  - Running headers and footers are stripped (grep finds none). `make state` is clean.
- **Next:** STOP for user review (spec §11.4). After confirmation: `scripts/ledger.py finish P0.2 "..."`, then P1.1.
- **Open questions for the user:**
  1. Is the detected edition, with 11 chapters, OK? Do you have a copy that includes Ch 12?
  2. Are the section splits (D-003) and unit splits (D-005) OK?
  3. Keep the stack in spec §3?
  4. Page refs follow your early-release copy (D-002). OK?
