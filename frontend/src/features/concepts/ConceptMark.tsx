import type { ConceptState } from "./layout";

const R = 4.6;

/** A concept's state drawn at (x, y): hollow, half filled, filled green, or ochre with an outer ring. */
export function ConceptMark({ state, x, y }: { state: ConceptState; x: number; y: number }) {
  return (
    <>
      {state === "strong" && (
        <circle
          cx={x}
          cy={y}
          r={R + 2.4}
          fill="var(--color-paper)"
          stroke="var(--color-ink)"
          strokeWidth="0.8"
        />
      )}
      <circle
        cx={x}
        cy={y}
        r={R}
        fill={
          state === "strong"
            ? "var(--color-ochre)"
            : state === "practised"
              ? "var(--color-lowland)"
              : "var(--color-paper)"
        }
      />
      {state === "weak" && (
        <path d={`M ${x} ${y - R} A ${R} ${R} 0 0 0 ${x} ${y + R} Z`} fill="var(--color-ink)" />
      )}
      <circle cx={x} cy={y} r={R} fill="none" stroke="var(--color-ink)" strokeWidth="1.3" />
    </>
  );
}

/** The same mark as a standalone inline icon, for the legend and the side panel. */
export function ConceptIcon({ state }: { state: ConceptState }) {
  return (
    <svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true" focusable="false" className="shrink-0">
      <ConceptMark state={state} x={8} y={8} />
    </svg>
  );
}
