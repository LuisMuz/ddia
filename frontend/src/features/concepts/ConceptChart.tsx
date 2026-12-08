import { useState, type KeyboardEvent } from "react";

import { ConceptMark } from "./ConceptMark";
import {
  conceptState,
  GUTTER,
  move,
  prerequisiteArc,
  relatedCurve,
  STATE_WORDS,
  X0,
  type Layout,
  type PlacedTerm,
} from "./layout";

interface Props {
  layout: Layout;
  selected: PlacedTerm;
  related: ReadonlySet<string>;
  onSelect: (term: PlacedTerm) => void;
}

function chapterName(l: Layout, id: string): string {
  const c = l.chapters.find((ch) => ch.id === id);
  return c ? `chapter ${String(c.number)}` : id;
}

/** The chart itself: one route per chapter, a stop per term, prerequisite arcs in the left margin. */
export function ConceptChart({ layout: l, selected, related, onSelect }: Props) {
  const [hover, setHover] = useState<PlacedTerm | null>(null);
  const focusChapter = l.chapters.find((c) => c.id === selected.module_id);

  function onKeyDown(event: KeyboardEvent<SVGGElement>, from: PlacedTerm) {
    const next = move(l, from, event.key);
    if (!next) return;
    event.preventDefault();
    onSelect(next);
    // Move DOM focus with the selection (roving tabindex).
    requestAnimationFrame(() => {
      document.getElementById(`concept-${next.slug}`)?.focus();
    });
  }

  const label = hover && hover.slug !== selected.slug ? hover : null;

  return (
    <svg
      viewBox={`0 0 ${String(l.width)} ${String(l.height)}`}
      width={l.width}
      height={l.height}
      className="block max-w-none font-ui"
      role="group"
      aria-label="Concept map"
      aria-describedby="concept-map-help"
    >
      {/* Prerequisite arcs: emphasised for the chapter of the selected term. */}
      <g fill="none">
        {l.chapters.flatMap((c) =>
          c.prerequisites.map((p) => {
            const from = l.chapters.find((ch) => ch.id === p);
            if (!from) return null;
            const active = c.id === focusChapter?.id;
            return (
              <path
                key={`${p}-${c.id}`}
                d={prerequisiteArc(from.y, c.y)}
                stroke={active ? "var(--color-ink)" : "var(--color-contour)"}
                strokeWidth={active ? 1.6 : 1}
                markerEnd={active ? "url(#arrow-ink)" : "url(#arrow-contour)"}
              />
            );
          }),
        )}
      </g>
      <defs>
        {(["ink", "contour"] as const).map((tone) => (
          <marker
            key={tone}
            id={`arrow-${tone}`}
            viewBox="0 0 6 6"
            refX="5"
            refY="3"
            markerWidth="6"
            markerHeight="6"
            orient="auto"
          >
            <path d="M0 0 L6 3 L0 6 Z" fill={`var(--color-${tone})`} />
          </marker>
        ))}
      </defs>

      {l.chapters.map((c) => (
        <g key={c.id}>
          {c.partHeading && (
            <text x={GUTTER + 4} y={c.y - 22} className="fill-ink-soft text-[11px] font-semibold">
              {c.partHeading}
            </text>
          )}
          <text x={GUTTER + 4} y={c.y + 4} className="fill-ink font-read text-[15px] font-semibold">
            {c.number}
          </text>
          <text
            x={GUTTER + 26}
            y={c.y + 4}
            className={`text-[12.5px] ${c.id === selected.module_id ? "fill-ink font-semibold" : "fill-ink-soft"}`}
          >
            {c.title.length > 27 ? `${c.title.slice(0, 25).trimEnd()}…` : c.title}
            <title>{c.title}</title>
          </text>
          <line
            x1={X0 - 9}
            x2={c.end + 9}
            y1={c.y}
            y2={c.y}
            stroke="var(--color-contour)"
            strokeWidth="1.4"
            strokeDasharray={c.available ? "5 3" : "2 3"}
          />
        </g>
      ))}

      {/* Related-term curves for the selection. */}
      <g fill="none" stroke="var(--color-ink)" strokeWidth="1.1" opacity="0.75">
        {[...related].map((slug) => {
          const other = l.bySlug.get(slug);
          return other ? <path key={slug} d={relatedCurve(selected, other)} /> : null;
        })}
      </g>

      {l.terms.map((t) => {
        const state = conceptState(t);
        const isSelected = t.slug === selected.slug;
        const isRelated = related.has(t.slug);
        return (
          <g
            key={t.slug}
            id={`concept-${t.slug}`}
            role="button"
            tabIndex={isSelected ? 0 : -1}
            aria-pressed={isSelected}
            aria-label={`${t.term}, ${chapterName(l, t.module_id)}, ${STATE_WORDS[state]}${isRelated ? ", related" : ""}`}
            className="cursor-pointer outline-none [&:focus-visible>.focus-ring]:visible"
            onClick={() => {
              onSelect(t);
            }}
            onKeyDown={(e) => {
              onKeyDown(e, t);
            }}
            onMouseEnter={() => {
              setHover(t);
            }}
            onMouseLeave={() => {
              setHover(null);
            }}
          >
            <circle cx={t.x} cy={t.y} r={7.5} fill="transparent" />
            {isRelated && (
              <circle
                cx={t.x}
                cy={t.y}
                r={7.6}
                fill="var(--color-paper)"
                stroke="var(--color-ink)"
                strokeWidth="1.4"
              />
            )}
            <ConceptMark state={state} x={t.x} y={t.y} />
            {isSelected && (
              <circle cx={t.x} cy={t.y} r={8.6} fill="none" stroke="var(--color-carmine)" strokeWidth="2.2" />
            )}
            <circle
              className="focus-ring invisible"
              cx={t.x}
              cy={t.y}
              r={11.5}
              fill="none"
              stroke="var(--color-carmine)"
              strokeWidth="1.5"
              strokeDasharray="2 2"
            />
          </g>
        );
      })}

      <MapLabel term={selected} width={l.width} bold />
      {label && <MapLabel term={label} width={l.width} />}
    </svg>
  );
}

/** A label above a stop, with a paper halo so it stays legible over routes and curves. */
function MapLabel({ term, width, bold = false }: { term: PlacedTerm; width: number; bold?: boolean }) {
  const nearEnd = term.x > width - 110;
  return (
    <text
      x={nearEnd ? term.x + 8 : term.x}
      y={term.y - 13}
      textAnchor={nearEnd ? "end" : "middle"}
      pointerEvents="none"
      paintOrder="stroke"
      stroke="var(--color-paper)"
      strokeWidth="4"
      strokeLinejoin="round"
      className={`fill-ink text-[12.5px] ${bold ? "font-semibold" : ""}`}
    >
      {term.term}
    </text>
  );
}
