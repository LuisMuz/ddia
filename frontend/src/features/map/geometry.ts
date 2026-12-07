/**
 * Geometry of the survey route. Each chapter's sections sit on a gently winding strip; strips alternate direction
 * down a region (boustrophedon) so the road between chapters runs in the side gutter and never crosses text.
 */
export const STRIP_HEIGHT = 56;
/** Distance from the region edge to the first and last waypoint; the inter-chapter road bends inside it. */
export const GUTTER = 26;
const AMPLITUDE = 7;

export interface Point {
  x: number;
  y: number;
}

/** Fraction (0–1) along the usable strip width for waypoint `index` of `count`, honouring direction. */
export function stripFraction(index: number, count: number, reverse: boolean): number {
  const t = count <= 1 ? 0.5 : index / (count - 1);
  return reverse ? 1 - t : t;
}

/** Vertical offset of a waypoint within the strip: a soft wave so the route reads as a path, not a ruler. */
export function waveY(index: number): number {
  return STRIP_HEIGHT / 2 + AMPLITUDE * Math.sin(index * 1.9 + 0.6);
}

export function stripPoints(count: number, width: number, reverse: boolean): Point[] {
  const usable = Math.max(width - 2 * GUTTER, 0);
  return Array.from({ length: count }, (_, i) => ({
    x: GUTTER + usable * stripFraction(i, count, reverse),
    y: waveY(i),
  }));
}

/** A smooth path through consecutive points (Catmull-Rom converted to cubic Béziers). */
export function smoothSegment(points: Point[], i: number): string {
  const p0 = points[i - 1] ?? points[i];
  const p1 = points[i];
  const p2 = points[i + 1];
  const p3 = points[i + 2] ?? p2;
  if (!p0 || !p1 || !p2 || !p3) return "";
  const k = 1 / 6;
  const c1 = { x: p1.x + (p2.x - p0.x) * k, y: p1.y + (p2.y - p0.y) * k };
  const c2 = { x: p2.x - (p3.x - p1.x) * k, y: p2.y - (p3.y - p1.y) * k };
  const f = (n: number) => n.toFixed(1);
  return `M${f(p1.x)} ${f(p1.y)} C${f(c1.x)} ${f(c1.y)} ${f(c2.x)} ${f(c2.y)} ${f(p2.x)} ${f(p2.y)}`;
}

/** The road from one chapter's last waypoint down to the next chapter's first, bulging into the gutter. */
export function connectorPath(from: Point, to: Point, side: "left" | "right"): string {
  const bulge = side === "right" ? GUTTER - 4 : -(GUTTER - 4);
  const f = (n: number) => n.toFixed(1);
  return `M${f(from.x)} ${f(from.y)} C${f(from.x + bulge)} ${f(from.y + 8)} ${f(to.x + bulge)} ${f(to.y - 8)} ${f(to.x)} ${f(to.y)}`;
}
