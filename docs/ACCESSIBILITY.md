# Accessibility

Target: WCAG 2.2 AA. Last audited in unit X5 (2026-12-07), in both the day and the night chart.

## What was checked

- **Contrast.** Every pairing the colour tokens are used for, by day and by night. Text is at least 4.5:1
  (ink 12.6:1, ink-soft 6.0:1 or more, white-on-carmine buttons 5.6:1 by day and 4.6:1 by night). The focus ring is
  at least 4.6:1.
- **Form fields.** Text inputs, text areas, selects and the chapter chips use the `field` border colour: 3.5:1 by day
  and 5.0:1 by night. The paler `water-deep` colour (1.7:1 by day) is kept for dividers only.
- **Structure,** on 14 pages (every route, plus practice runs and the not-found page):
  - one `h1` per page and no skipped heading levels;
  - every link and button has an accessible name, and every field has a label;
  - no duplicate IDs, and no images without alt text.
- **Keyboard.**
  - A skip link and a visible carmine focus ring; `/` focuses search.
  - Reviews: Space shows the answer, and keys 1–4 grade it.
  - The concept map is a single tab stop; the arrow keys and Home/End move between terms.
  - Diagrams open in a zoom dialog that returns focus when it closes.
- **Status is never colour alone.** Waypoints and concept marks differ by shape: hollow, half-filled, filled, or
  filled with an outer ring.
- **Motion.** The ink-in, unfold and flip animations follow `prefers-reduced-motion`. The reader has no motion.
- **Small screens.** No page scrolls sideways at 390 px. Only the concept map scrolls sideways, inside its own box.

## Accepted exceptions

- The dashed routes on the course map and the concept map are under 3:1 by day (2.2:1). They only connect waypoints;
  each waypoint has an ink outline (12.6:1) and a shape that carries its status.
- The ochre fill of a mastered mark is 2.3:1 on day paper. The mark also has an ink outline and an outer ring, so it
  never relies on the fill.
