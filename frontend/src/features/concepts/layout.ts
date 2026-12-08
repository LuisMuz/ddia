/** Pure geometry for the concept map: chapter rows, term stops, prerequisite arcs and related-term curves. */
import type { ConceptChapter, ConceptNode } from "../../api/types";

export const ROW = 30; // vertical distance between chapter routes
export const PART_GAP = 50; // room for a part heading above its first chapter
export const STEP = 13; // distance between term stops
export const SECTION_GAP = 7; // extra space where a new section starts
export const GUTTER = 58; // left margin for the prerequisite arcs
export const LABEL = 190; // chapter number and title
export const X0 = GUTTER + LABEL; // where each route starts
export const TOP = 8;

/** A concept's practice state. Status is a shape, never colour alone. */
export type ConceptState = "unpractised" | "weak" | "practised" | "strong";

/** Weak and strong follow the backend thresholds: under 60% needs work, 80% or more is strong. */
export function conceptState(node: Pick<ConceptNode, "score">): ConceptState {
  if (node.score === null) return "unpractised";
  if (node.score < 0.6) return "weak";
  if (node.score < 0.8) return "practised";
  return "strong";
}

export const STATE_WORDS: Record<ConceptState, string> = {
  unpractised: "not practised yet",
  weak: "needs work",
  practised: "practised",
  strong: "strong",
};

export interface PlacedChapter extends ConceptChapter {
  y: number;
  /** Part heading drawn above this row, if it starts a part. */
  partHeading: string | null;
  end: number; // x of the route's last stop
}

export interface PlacedTerm extends ConceptNode {
  x: number;
  y: number;
  row: number;
  col: number;
}

export interface Layout {
  chapters: PlacedChapter[];
  terms: PlacedTerm[];
  bySlug: Map<string, PlacedTerm>;
  rows: PlacedTerm[][];
  width: number;
  height: number;
}

export function layout(chapters: readonly ConceptChapter[], terms: readonly ConceptNode[]): Layout {
  const placedChapters: PlacedChapter[] = [];
  const rows: PlacedTerm[][] = [];
  let y = TOP;
  let part = -1;
  let width = X0;
  chapters.forEach((chapter, row) => {
    let partHeading: string | null = null;
    if (chapter.part_number !== part) {
      part = chapter.part_number;
      partHeading = `Part ${["I", "II", "III"][part - 1] ?? String(part)}: ${chapter.part_title}`;
      y += PART_GAP;
    } else {
      y += ROW;
    }
    let x = X0;
    let section: string | null = null;
    const stops: PlacedTerm[] = [];
    for (const t of terms) {
      if (t.module_id !== chapter.id) continue;
      if (section !== null) x += STEP + (t.first_section !== section ? SECTION_GAP : 0);
      section = t.first_section;
      stops.push({ ...t, x, y, row, col: stops.length });
    }
    rows.push(stops);
    width = Math.max(width, x);
    placedChapters.push({ ...chapter, y, partHeading, end: stops.length ? x : X0 });
  });
  const placed = rows.flat();
  return {
    chapters: placedChapters,
    terms: placed,
    bySlug: new Map(placed.map((t) => [t.slug, t])),
    rows,
    width: width + 24,
    height: y + 22,
  };
}

/** An arc in the left gutter from a prerequisite chapter's row to the chapter that builds on it. */
export function prerequisiteArc(fromY: number, toY: number): string {
  const x = GUTTER - 6;
  const bulge = Math.min(GUTTER - 12, 8 + Math.abs(toY - fromY) * 0.16);
  return `M ${x} ${fromY} C ${x - bulge} ${fromY}, ${x - bulge} ${toY}, ${x} ${toY}`;
}

/** A curve between two related terms: an arch above the route on the same row, an S-curve across rows. */
export function relatedCurve(a: PlacedTerm, b: PlacedTerm): string {
  if (a.y === b.y) {
    const lift = Math.min(26, 8 + Math.abs(b.x - a.x) / 4);
    return `M ${a.x} ${a.y} Q ${(a.x + b.x) / 2} ${a.y - lift} ${b.x} ${b.y}`;
  }
  const mid = (a.y + b.y) / 2;
  return `M ${a.x} ${a.y} C ${a.x} ${mid}, ${b.x} ${mid}, ${b.x} ${b.y}`;
}

/** Keyboard movement between stops: along a route, or to the nearest stop on the next or previous route. */
export function move(l: Layout, from: PlacedTerm, key: string): PlacedTerm | null {
  const row = l.rows[from.row] ?? [];
  switch (key) {
    case "ArrowLeft":
      return row[from.col - 1] ?? null;
    case "ArrowRight":
      return row[from.col + 1] ?? null;
    case "Home":
      return row[0] ?? null;
    case "End":
      return row.at(-1) ?? null;
    case "ArrowUp":
    case "ArrowDown": {
      const step = key === "ArrowUp" ? -1 : 1;
      for (let r = from.row + step; r >= 0 && r < l.rows.length; r += step) {
        const target = l.rows[r] ?? [];
        if (target.length === 0) continue;
        return target.reduce((best, t) => (Math.abs(t.x - from.x) < Math.abs(best.x - from.x) ? t : best));
      }
      return null;
    }
    default:
      return null;
  }
}
