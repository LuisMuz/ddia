# DDIA Study — design brief

Recorded in P0.1 at the user's request: the app must look distinctive, not templated, and every visual choice
should serve learning. Frontend units (P1.3, P1.4, X3, X5) follow this brief. Load the `frontend-design` skill
before UI work, and verify screens in a real browser (claude-in-chrome skill) with screenshots.

## Subject, audience, job

- **Subject:** *Designing Data-Intensive Applications*, a book about logs, replicas, partitions, clocks and the
  trade-offs between them.
- **Audience:** one engineer preparing for system-design interviews and production work, reading the book
  alongside the app, often in long focused sessions.
- **Primary job:** tell the learner what to study next, make reading calm, and make recall effortful (in the good way).

## Concept: the survey chart

The book is a territory, and the learner is surveying it. Parts are regions, chapters are territories, and sections
are waypoints on a route. A waypoint is drawn in outline until visited, inked when done, and filled with the
"summit" tint when mastered. This metaphor carries the whole app: "you are here" markers, route-style breadcrumbs,
and a dashboard that reads as a survey report, not a wall of KPI tiles.

The chart is **original**. Do not imitate the book's illustrated chapter maps or its cover art.

**Spend boldness in one place:** the course map. The reader, quiz and review screens are quiet and disciplined.

## Tokens

### Colour (light, "day chart")

| Name | Hex | Use |
| --- | --- | --- |
| paper | `#EEF1EC` | App background (cool drafting-film grey-green, deliberately not cream) |
| ink | `#1D2B3A` | Text, outlines, inked waypoints |
| contour | `#8FA89A` | Decorative contour lines, rules, inactive route. Never text |
| water | `#C9D6DE` | Not-started / unexplored areas, quiet surfaces |
| carmine | `#B3264A` | "You are here", the single primary action, focus ring. Nothing else |
| ochre | `#C99A2E` | Mastered (summit) fills, always with an ink outline and ink label |

Supporting: done fill `#4E8A5E` (lowland green, fill only; darkened from #6F9A6B in P1.3 so done and mastered stay apart under colour-vision deficiency, ΔE 11.5 protan, 18.4 normal), error uses carmine plus an icon and text.
Dark mode (X5) is a "night chart": paper `#142030`, ink `#DCE3E8`, same roles. Do not use near-black `#0B0B0B`/`#111`.
Text contrast must meet WCAG AA; contour, ochre and green are fills or lines, never text on paper.

### Type

- **Literata** (variable, optical sizes): section reading text, headings in the reader, flashcard faces.
  Body around 18–19px, line-height ~1.6, measure 60–70ch.
- **Archivo** (variable, use the semi-condensed width): UI, navigation, map labels, tables, buttons.
- **JetBrains Mono**: code blocks only. Never for small data labels.
- Scale: a modular scale (ratio ~1.25) with deliberate weights. Sentence case everywhere. No all-caps labels,
  no tracked-out eyebrows above headings.

### Status (never colour alone)

| Status | Waypoint | Fill |
| --- | --- | --- |
| not started | hollow circle | none |
| reading | half-filled circle | ink, half |
| done | filled circle | lowland green + ink stroke |
| mastered | filled circle with an outer contour ring | ochre + ink stroke |
| current | carmine "you are here" pin beside the waypoint | — |

## Screens

```text
Course map (home)                        Reader
┌──────────────────────────────────────┐  ┌──────┬──────────────────────┬──────────┐
│ 12 cards due, 3 concepts need work    │  │route │ Section title        │ margin   │
│ (surfaced first, one line)            │  │ o    │ Read: pp. 152–161    │ term     │
│                                       │  │ ●    │ Big idea             │ notes    │
│  Foundations ── Distributed ── Derived│  │ ◐ ◀  │ Explanation …        │ (side-   │
│   ch1 ●●●◐   ch5 ○○○      ch10 ○○     │  │ ○    │ [diagram]            │  notes)  │
│   ch2 ○○○    ch6 ○○       ch11 ○○     │  │ ○    │ Check yourself [fold]│          │
│   route lines connect prerequisites   │  │      │ Mark as done         │          │
└──────────────────────────────────────┘  └──────┴──────────────────────┴──────────┘
```

- **Course map:** an SVG chart. Three regions left to right, chapters as territories, sections as waypoints on a
  route, prerequisites as roads between chapters. Stubs are drawn as dashed, uncharted outlines labelled
  "coming soon". Left-aligned text; the chart itself is the layout.
- **Reader:** one 60–70ch column, left-aligned. The left rail is the chapter's route with the current waypoint.
  The right margin holds glossary sidenotes and notes. Term hover cards open on hover and on focus.
  "Read: pp. X–Y" sits under the title, never buried. No motion while reading.
- **Check yourself / quiz:** the learner commits an answer (or a confidence rating for recall) before seeing
  the explanation. One question at a time, a narrow centred column. Results show per-concept outcomes on a
  small version of the chart, not as a percentage alone.
- **Review (SRS):** one card, flips on action (motion that answers the user is fine), self-grade buttons
  labelled by what they do ("Again", "Hard", "Good", "Easy").
- **Dashboard ("survey report"):** order is due reviews → weak concepts → continue reading → coverage by part.
  Prose plus a miniature chart, not a grid of identical stat cards.

## Motion

One orchestrated moment only: when a section is marked done, its waypoint inks in on the chart (and in the
reader's route rail). Everything else is still. Respect `prefers-reduced-motion`.

## Learning principles (design must express these)

1. Retrieval before re-reading: answers stay folded until the learner commits.
2. Progress measures knowledge, not activity: "mastered" is visibly different from "done". No streaks, confetti or points.
3. The book is primary: every section and quiz explanation points to its pages.
4. Spacing and interleaving: due reviews and weak concepts come before new reading.
5. Always show where the learner is: the "you are here" pin, the route rail and route breadcrumbs.

## Words

Plain, active, sentence case. Buttons say what they do ("Mark as done", "Check answer", "Export progress"),
and the confirmation reuses the verb ("Marked as done"). Empty states invite an action
("No cards due. Start Chapter 2 to add more."). Errors say what happened and how to fix it, without apologising.

## Avoid (generic tells)

Cream background with a terracotta accent; near-black with an acid-green accent; broadsheet hairlines with zero
radius; identical rounded cards with the same grey shadow; gradient washes; all-caps eyebrows; "A · B · C" meta
strings; "WORD — fragment" labels; "→" on buttons; monospace data labels; fade-and-slide-up on every section.

## Mermaid

Theme Mermaid through `themeVariables` from these tokens (ink lines, paper background, water fills, carmine for
the highlighted node only), so diagrams look native to the chart.
