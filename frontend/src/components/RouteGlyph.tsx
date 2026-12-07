/** The wordmark glyph: a short survey route with a done, a mastered and an unvisited waypoint, and the pin. */
export function RouteGlyph({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" className={className} aria-hidden="true" focusable="false">
      <path
        d="M5 25 C 10 25, 9 15, 15 15 S 21 7, 27 7"
        fill="none"
        stroke="var(--color-ink)"
        strokeWidth="1.6"
        strokeDasharray="0"
      />
      <circle
        cx="5"
        cy="25"
        r="3.3"
        fill="var(--color-lowland)"
        stroke="var(--color-ink)"
        strokeWidth="1.4"
      />
      <circle cx="15" cy="15" r="3.3" fill="var(--color-ochre)" stroke="var(--color-ink)" strokeWidth="1.4" />
      <circle cx="27" cy="7" r="3.3" fill="var(--color-paper)" stroke="var(--color-ink)" strokeWidth="1.4" />
      <path
        d="M15 4.5 a3 3 0 0 1 3 3 c0 2.2 -3 5 -3 5 s-3 -2.8 -3 -5 a3 3 0 0 1 3 -3z"
        fill="var(--color-carmine)"
      />
    </svg>
  );
}
