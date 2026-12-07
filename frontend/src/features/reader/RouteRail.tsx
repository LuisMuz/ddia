import { Link } from "react-router";

import type { ModuleDetail } from "../../api/types";
import { Pin, Waypoint } from "../../components/Waypoint";
import { chapterNumber, sectionNumber, stateLabel, waypointState } from "../../lib/sections";

const INKED = new Set(["done", "mastered"]);

/** The chapter's route, top to bottom, with the current section marked. Shown beside the reading column. */
export function RouteRail({ module, currentId }: { module: ModuleDetail; currentId: string }) {
  const states = module.sections.map((s) => waypointState(s.learner, s.available));
  return (
    <nav aria-label={`Sections of chapter ${chapterNumber(module.id)}`} className="text-sm">
      <p className="mb-3 leading-snug">
        <Link to={`/modules/${module.id}`} className="font-semibold hover:underline hover:underline-offset-4">
          {chapterNumber(module.id)}. {module.title}
        </Link>
      </p>
      <ol>
        {module.sections.map((section, i) => {
          const state = states[i] ?? "not_started";
          const next = states[i + 1];
          const current = section.id === currentId;
          const inked = INKED.has(state) && next !== undefined && INKED.has(next);
          const label = (
            <>
              <span className="text-ink-soft">{sectionNumber(section.id)}</span> {section.title}
              <span className="sr-only">, {stateLabel(state)}</span>
            </>
          );
          return (
            <li key={section.id} className="relative flex gap-2.5 pb-4 last:pb-0">
              {next !== undefined && (
                <span
                  aria-hidden="true"
                  className={`absolute top-6 bottom-0 left-[10.5px] border-l-2 ${
                    inked ? "border-ink" : "border-dashed border-contour"
                  }`}
                />
              )}
              <span className="relative shrink-0">
                {/* Remount on status change so a just-finished section inks in. */}
                <Waypoint key={state} state={state} sectionId={section.id} surface="rail" />
                {current && <Pin size={11} className="absolute top-1 -left-4" />}
              </span>
              {section.available && !current ? (
                <Link
                  to={`/read/${section.id}`}
                  className="pt-0.5 leading-snug hover:underline hover:underline-offset-4"
                >
                  {label}
                </Link>
              ) : (
                <span
                  aria-current={current ? "page" : undefined}
                  className={`pt-0.5 leading-snug ${current ? "font-semibold" : "text-ink-soft"}`}
                >
                  {label}
                  {!section.available && <span className="block text-xs">Coming soon</span>}
                </span>
              )}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
