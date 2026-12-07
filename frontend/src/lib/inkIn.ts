/**
 * The app's one orchestrated motion: a waypoint inks in after its section is marked done.
 * The reader queues the section; the next waypoint drawn for it on each surface (the reader's route rail, then the
 * chart) plays the animation once.
 */
export type InkSurface = "rail" | "map";

const pending: Record<InkSurface, Set<string>> = { rail: new Set(), map: new Set() };

export function queueInkIn(sectionId: string): void {
  pending.rail.add(sectionId);
  pending.map.add(sectionId);
}

/** True once per queued section and surface: the caller should play the ink-in animation. */
export function takeInkIn(sectionId: string, surface: InkSurface): boolean {
  return pending[surface].delete(sectionId);
}
