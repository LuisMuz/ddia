import { useState } from "react";

import { takeInkIn, type InkSurface } from "../lib/inkIn";
import type { WaypointState } from "../lib/sections";

interface WaypointProps {
  state: WaypointState;
  /** Section id, used to play the ink-in animation once after the section is marked done. */
  sectionId?: string;
  /** Where the waypoint is drawn; each surface plays a queued ink-in once. */
  surface?: InkSurface;
  size?: number;
  className?: string;
}

/**
 * A section's status as a shape (never colour alone): hollow = not started, half = reading,
 * filled green = done, ochre with a contour ring = mastered, dashed = coming soon.
 */
export function Waypoint({ state, sectionId, surface = "map", size = 22, className }: WaypointProps) {
  const [inking] = useState(
    () =>
      sectionId !== undefined && (state === "done" || state === "mastered") && takeInkIn(sectionId, surface),
  );
  const filled = state === "done" || state === "mastered";
  return (
    <svg
      viewBox="0 0 24 24"
      width={size}
      height={size}
      aria-hidden="true"
      focusable="false"
      className={`${className ?? ""} ${inking && filled ? "ink-in" : ""}`}
    >
      {state === "mastered" && (
        <circle
          cx="12"
          cy="12"
          r="10.6"
          fill="var(--color-paper)"
          stroke="var(--color-ink)"
          strokeWidth="1"
        />
      )}
      {state === "uncharted" ? (
        <circle
          cx="12"
          cy="12"
          r="6.5"
          fill="var(--color-paper)"
          stroke="var(--color-ink-soft)"
          strokeWidth="1.3"
          strokeDasharray="2.2 2.2"
        />
      ) : (
        <>
          <circle cx="12" cy="12" r="7" fill="var(--color-paper)" />
          {filled && (
            <circle
              className="wp-fill"
              cx="12"
              cy="12"
              r="7"
              fill={state === "mastered" ? "var(--color-ochre)" : "var(--color-lowland)"}
            />
          )}
          {state === "reading" && <path d="M12 5 A7 7 0 0 0 12 19 Z" fill="var(--color-ink)" />}
          <circle cx="12" cy="12" r="7" fill="none" stroke="var(--color-ink)" strokeWidth="1.7" />
        </>
      )}
    </svg>
  );
}

/** The "you are here" pin. Carmine is reserved for this and the single primary action. */
export function Pin({ size = 18, className }: { size?: number; className?: string }) {
  return (
    <svg viewBox="0 0 16 20" width={size} height={(size * 20) / 16} aria-hidden="true" className={className}>
      <path
        d="M8 1 a6.5 6.5 0 0 1 6.5 6.5 c0 4.6 -6.5 11 -6.5 11 s-6.5 -6.4 -6.5 -11 A6.5 6.5 0 0 1 8 1z"
        fill="var(--color-carmine)"
        stroke="var(--color-paper)"
        strokeWidth="1.2"
      />
      <circle cx="8" cy="7.5" r="2.4" fill="var(--color-paper)" />
    </svg>
  );
}
