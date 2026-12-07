/**
 * The app's one orchestrated motion: a waypoint inks in after its section is marked done.
 * The reader records the section here; the next waypoint drawn for it (rail or chart) plays the animation once.
 */
const pending = new Set<string>();

export function queueInkIn(sectionId: string): void {
  pending.add(sectionId);
}

/** True once per queued section: the caller should play the ink-in animation. */
export function takeInkIn(sectionId: string): boolean {
  return pending.delete(sectionId);
}
