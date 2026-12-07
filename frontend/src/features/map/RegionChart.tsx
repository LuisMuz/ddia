import { useCallback, useLayoutEffect, useRef, useState } from "react";
import { Link } from "react-router";

import type { ModuleSummary, PartSummary } from "../../api/types";
import { Pin, Waypoint } from "../../components/Waypoint";
import {
  chapterNumber,
  formatPages,
  partNumeral,
  sectionNumber,
  stateLabel,
  waypointState,
  type WaypointState,
} from "../../lib/sections";
import {
  connectorPath,
  GUTTER,
  smoothSegment,
  STRIP_HEIGHT,
  stripFraction,
  stripPoints,
  waveY,
} from "./geometry";

const INKED: ReadonlySet<WaypointState> = new Set(["done", "mastered"]);

function chapterPhrase(module: ModuleSummary): string {
  const p = module.progress;
  if (module.content_status === "stub") return "Coming soon";
  if (module.progress.mastered) return "Mastered";
  if (p.sections_done === 0)
    return p.sections_available === p.sections_total ? "Not started" : "In preparation";
  const mastered = p.sections_mastered > 0 ? `, ${p.sections_mastered} mastered` : "";
  return `${p.sections_done} of ${p.sections_total} done${mastered}`;
}

interface Layout {
  width: number;
  /** Top of each chapter's strip, relative to the region. */
  stripTops: number[];
}

function useRegionLayout(count: number) {
  const region = useRef<HTMLDivElement>(null);
  const strips = useRef<(HTMLDivElement | null)[]>([]);
  const [layout, setLayout] = useState<Layout>({ width: 0, stripTops: [] });

  const measure = useCallback(() => {
    const el = region.current;
    if (!el) return;
    const origin = el.getBoundingClientRect().top;
    const stripTops = strips.current
      .slice(0, count)
      .map((s) => (s ? s.getBoundingClientRect().top - origin : 0));
    const width = strips.current[0]?.clientWidth ?? 0;
    setLayout((prev) =>
      prev.width === width && prev.stripTops.join() === stripTops.join() ? prev : { width, stripTops },
    );
  }, [count]);

  useLayoutEffect(() => {
    measure();
    const el = region.current;
    if (!el || typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(measure);
    observer.observe(el);
    return () => {
      observer.disconnect();
    };
  }, [measure]);

  return { region, strips, layout };
}

interface RegionChartProps {
  part: PartSummary;
  /** Section the learner should read next ("you are here"). */
  hereId: string | null;
}

/** One part of the book as a region on the chart: its chapters stacked, joined by one continuous route. */
export function RegionChart({ part, hereId }: RegionChartProps) {
  const modules = part.modules;
  const { region, strips, layout } = useRegionLayout(modules.length);
  const first = modules[0];
  const last = modules[modules.length - 1];
  const chapters = first && last ? `Chapters ${chapterNumber(first.id)}–${chapterNumber(last.id)}` : "";

  return (
    <section aria-labelledby={`part-${part.number}`} className="relative">
      <h2
        id={`part-${part.number}`}
        className="font-read text-lg leading-snug font-semibold [font-stretch:100%]"
      >
        <span className="text-ink-soft">Part {partNumeral(part.number)}:</span> {part.title}
      </h2>
      <p className="mt-0.5 text-sm text-ink-soft">{chapters}</p>

      <div ref={region} className="relative mt-5">
        <Roads modules={modules} layout={layout} />
        <ol className="relative space-y-7">
          {modules.map((module, k) => (
            <li key={module.id}>
              <Territory
                module={module}
                reverse={k % 2 === 1}
                width={layout.width}
                hereId={hereId}
                stripRef={(el) => {
                  strips.current[k] = el;
                }}
              />
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}

function Roads({ modules, layout }: { modules: ModuleSummary[]; layout: Layout }) {
  if (layout.width === 0 || layout.stripTops.length < modules.length) return null;
  const roads = modules.slice(0, -1).map((module, k) => {
    const next = modules[k + 1];
    const topA = layout.stripTops[k];
    const topB = layout.stripTops[k + 1];
    if (!next || topA === undefined || topB === undefined) return null;
    const reverse = k % 2 === 1;
    const a = stripPoints(module.sections.length, layout.width, reverse).at(-1);
    const b = stripPoints(next.sections.length, layout.width, !reverse)[0];
    if (!a || !b) return null;
    const lastSection = module.sections.at(-1);
    const firstNext = next.sections[0];
    const inked =
      lastSection !== undefined &&
      firstNext !== undefined &&
      INKED.has(waypointState(lastSection.learner, lastSection.available)) &&
      INKED.has(waypointState(firstNext.learner, firstNext.available));
    const uncharted = module.content_status === "stub" || next.content_status === "stub";
    return (
      <path
        key={module.id}
        d={connectorPath({ x: a.x, y: topA + a.y }, { x: b.x, y: topB + b.y }, reverse ? "left" : "right")}
        fill="none"
        stroke={inked ? "var(--color-ink)" : "var(--color-contour)"}
        strokeWidth={inked ? 2 : 1.6}
        strokeDasharray={inked ? undefined : uncharted ? "2 5" : "5 4"}
        strokeLinecap="round"
      />
    );
  });
  return (
    <svg
      aria-hidden="true"
      className="pointer-events-none absolute inset-0 h-full w-full overflow-visible"
      width={layout.width}
    >
      {roads}
    </svg>
  );
}

interface TerritoryProps {
  module: ModuleSummary;
  reverse: boolean;
  width: number;
  hereId: string | null;
  stripRef: (el: HTMLDivElement | null) => void;
}

function Territory({ module, reverse, width, hereId, stripRef }: TerritoryProps) {
  const stub = module.content_status === "stub";
  const sections = module.sections;
  const states = sections.map((s) => waypointState(s.learner, s.available));
  const points = width > 0 ? stripPoints(sections.length, width, reverse) : [];
  const here = sections.find((s) => s.id === hereId);
  const titleId = `territory-${module.id}`;

  return (
    <article aria-labelledby={titleId}>
      <div className="flex items-baseline gap-3 px-8">
        <span
          aria-hidden="true"
          className="w-7 shrink-0 text-right font-read text-2xl text-ink-soft [font-stretch:100%]"
        >
          {chapterNumber(module.id)}
        </span>
        <div className="min-w-0">
          <h3 id={titleId} className="text-base leading-snug font-semibold">
            <Link to={`/modules/${module.id}`} className="hover:underline hover:underline-offset-4">
              <span className="sr-only">Chapter {chapterNumber(module.id)}: </span>
              {module.title}
            </Link>
          </h3>
          <p className="mt-0.5 text-sm text-ink-soft">
            <span>{formatPages(module.book_pages)}</span>
            <span className="mx-2 inline-block h-3 w-px translate-y-0.5 bg-water-deep" aria-hidden="true" />
            <span className={module.progress.mastered ? "font-semibold text-ink" : undefined}>
              {module.progress.mastered && <SummitMark />}
              {chapterPhrase(module)}
            </span>
          </p>
          {here && (
            <p className="mt-1 flex items-center gap-1.5 text-sm">
              <Pin size={11} />
              <span>
                <span className="sr-only">You are here: </span>
                <Link to={`/read/${here.id}`} className="font-medium underline underline-offset-3">
                  {sectionNumber(here.id)} {here.title}
                </Link>
              </span>
            </p>
          )}
        </div>
      </div>

      <div ref={stripRef} className="relative mt-1" style={{ height: STRIP_HEIGHT }}>
        {width > 0 && (
          <svg aria-hidden="true" className="absolute inset-0" width={width} height={STRIP_HEIGHT}>
            {points.slice(0, -1).map((_, i) => {
              const inked =
                INKED.has(states[i] ?? "not_started") && INKED.has(states[i + 1] ?? "not_started");
              return (
                <path
                  key={i}
                  d={smoothSegment(points, i)}
                  fill="none"
                  stroke={inked ? "var(--color-ink)" : "var(--color-contour)"}
                  strokeWidth={inked ? 2 : 1.6}
                  strokeDasharray={inked ? undefined : stub ? "2 5" : "5 4"}
                  strokeLinecap="round"
                />
              );
            })}
          </svg>
        )}
        <ol aria-label={`Sections of chapter ${chapterNumber(module.id)}`}>
          {sections.map((section, i) => {
            const state = states[i] ?? "not_started";
            const isHere = section.id === hereId;
            const label = `${sectionNumber(section.id)} ${section.title}, ${stateLabel(state)}, ${formatPages(section.book_pages)}${isHere ? ", you are here" : ""}`;
            const style = {
              left: `calc(${GUTTER}px + (100% - ${2 * GUTTER}px) * ${stripFraction(i, sections.length, reverse)})`,
              top: waveY(i),
            };
            const marker = (
              <>
                <Waypoint state={state} sectionId={section.id} />
                {isHere && <Pin size={14} className="absolute -top-4 left-1/2 -translate-x-1/2" />}
                <span
                  aria-hidden="true"
                  className="waypoint-tip pointer-events-none absolute top-7 left-1/2 z-10 hidden w-max max-w-56 -translate-x-1/2 rounded-sm bg-ink px-2 py-1 text-xs leading-snug text-paper"
                >
                  {sectionNumber(section.id)} {section.title}
                  <span className="block text-water">
                    {stateLabel(state)}, {formatPages(section.book_pages)}
                  </span>
                </span>
              </>
            );
            return (
              <li
                key={section.id}
                className="waypoint absolute flex -translate-x-1/2 -translate-y-1/2 items-center justify-center"
                style={style}
              >
                {section.available ? (
                  <Link
                    to={`/read/${section.id}`}
                    aria-label={label}
                    className="relative block rounded-full p-1"
                  >
                    {marker}
                  </Link>
                ) : (
                  <span role="img" aria-label={label} className="relative block p-1">
                    {marker}
                  </span>
                )}
              </li>
            );
          })}
        </ol>
      </div>
    </article>
  );
}

function SummitMark() {
  return (
    <svg viewBox="0 0 12 10" className="mr-1 inline-block h-2.5 w-3 align-baseline" aria-hidden="true">
      <path d="M1 9 L6 1.5 L11 9 Z" fill="var(--color-ochre)" stroke="var(--color-ink)" strokeWidth="1.1" />
    </svg>
  );
}
