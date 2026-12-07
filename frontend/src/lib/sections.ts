/** Small, pure helpers for naming and describing chapters and sections. */
import type { ProgressStatus, SectionLearnerState } from "../api/types";

/** What a waypoint shows. "uncharted" is a section whose content is not written yet. */
export type WaypointState = "uncharted" | "not_started" | "reading" | "done" | "mastered";

export function waypointState(learner: SectionLearnerState, available = true): WaypointState {
  if (!available) return "uncharted";
  if (learner.mastered) return "mastered";
  return learner.status;
}

const STATE_WORDS: Record<WaypointState, string> = {
  uncharted: "coming soon",
  not_started: "not started",
  reading: "reading",
  done: "done",
  mastered: "mastered",
};

export function stateLabel(state: WaypointState): string {
  return STATE_WORDS[state];
}

export const STATUS_WORDS: Record<ProgressStatus, string> = {
  not_started: "Not started",
  reading: "Reading",
  done: "Done",
};

/** "ch05" → 5 */
export function chapterNumber(moduleId: string): number {
  return Number.parseInt(moduleId.replace(/^ch/, ""), 10);
}

/** "ch05.s02" → "5.2" */
export function sectionNumber(sectionId: string): string {
  const match = /^ch(\d+)\.s(\d+)$/.exec(sectionId);
  if (!match) return sectionId;
  return `${Number(match[1])}.${Number(match[2])}`;
}

/** [151, 192] → "pp. 151–192"; [6, 6] → "p. 6" */
export function formatPages(pages: readonly [number, number] | readonly number[] | null | undefined): string {
  if (!pages || pages.length < 2) return "";
  const [start, end] = pages as [number, number];
  return start === end ? `p. ${start}` : `pp. ${start}–${end}`;
}

const ROMAN = ["", "I", "II", "III", "IV", "V", "VI"];
export function partNumeral(n: number): string {
  return ROMAN[n] ?? String(n);
}

export function percent(value: number): string {
  return `${Math.round(value * 100)}%`;
}

export function plural(n: number, one: string, many = `${one}s`): string {
  return `${n} ${n === 1 ? one : many}`;
}
