# DDIA Study — agent protocol
You build this app across many sessions. You have no memory; the ledger is your memory.

Every session:
1. Read docs/build/build-state.json and the top 2 entries of docs/build/SESSION_LOG.md.
2. Resume the in_progress unit at its first non-done sub-step, else start next_unit.
3. Read only what that unit needs (the build spec, AGENT_PROMPT.md, kept locally and not in git; one chapter extract range).
4. Save after every sub-step: files → ledger → git commit (format below).
5. Finish with: validate/tests → ledger + resume_note → make state → SESSION_LOG entry → commit → short report.
Autonomous (user rule, 2026-12-07): after a unit is done, start next_unit at once; never wait for "continue".
Keep going until the ledger is all done. If a session ends (usage limit), the next session resumes from the ledger.
At Checkpoint A, still write the review request in the report, but keep going; apply the user's feedback when it comes.
One unit at a time. Never load the whole PDF. Never invent links. After checkpoint A, content units do not change app code.
Full spec: AGENT_PROMPT.md (local only, gitignored; ask the user for it if missing)

Commits (user rule, overrides spec §10's "prefixed by the unit ID"): `<type>(<unit>): <imperative summary>`,
lower-case summary, no trailing period, ≤ 72 chars, body for the why. Types: feat (user-facing capability),
fix, refactor, perf, test, docs, style (formatting only), infra (tooling, deps, Makefile, build config),
db (schema, migrations), content (files under content/), chore (ledger/state bookkeeping).
E.g. `feat(P1.3): add course map chart`, `chore(P1.3): update ledger`, `docs: record commit convention`.

Book: 1st edition, First Release (March 2017), 12 chapters. source/ddia.pdf → ddia-new.pdf. Book page = PDF page − 22.
Frontend package manager: **bun** (bun install / bun run / bunx), never npm. Binary: ~/.bun/bin/bun (Makefile adds it to PATH).

## Design (user request — applies to every frontend unit: P1.3, P1.4, X3, X5)
Full brief: docs/DESIGN.md. Read it before touching frontend/ UI.
- Make it unique and learning-driven; no generic AI look. Load the `frontend-design` skill before UI work.
- Concept "survey chart": the course is a territory you chart. The course map is an original
  route/waypoint chart where sections ink in as you learn. That is the one bold element; everything else is quiet.
- Learning first: retrieval before reveal (answers stay folded until you commit), mastery shown apart from
  "done", the book page ref always visible, due reviews and weak concepts surfaced before "continue reading".
- Tokens: paper #EEF1EC, ink #1D2B3A, contour #8FA89A, water #C9D6DE, carmine #B3264A (you-are-here / primary
  action only), ochre #C99A2E (mastered). Literata for reading, Archivo (semi-condensed) for UI; mono only in code.
- Avoid: cream+terracotta, dark+acid-green, broadsheet hairlines, identical rounded-card grids, all-caps eyebrows,
  "A · B · C" meta strings, "→" on buttons, stat-tile soup, confetti/streak gamification, motion in the reader.
- Status is never colour-only (waypoint shapes differ). WCAG AA contrast, keyboard paths, visible focus, reduced motion.
- Verify visually: run the app and screenshot it with the claude-in-chrome skill; critique, then remove one accessory.
