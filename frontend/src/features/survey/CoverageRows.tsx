import { Link } from "react-router";

import type { PartSummary } from "../../api/types";
import { Waypoint } from "../../components/Waypoint";
import { partNumeral, plural, sectionNumber, stateLabel, waypointState } from "../../lib/sections";

/** Coverage by part as a miniature of the chart: every section's waypoint in reading order, counts in words. */
export function CoverageRows({ parts }: { parts: PartSummary[] }) {
  return (
    <ul className="space-y-6">
      {parts.map((part) => {
        const p = part.progress;
        return (
          <li key={part.number}>
            <p className="flex flex-wrap items-baseline justify-between gap-x-4">
              <span className="font-semibold">
                Part {partNumeral(part.number)}: {part.title}
              </span>
              <span className="text-sm text-ink-soft">
                {p.sections_done} of {plural(p.sections_total, "section")} done, {p.sections_mastered}{" "}
                mastered
              </span>
            </p>
            <ol
              aria-label={`Sections of part ${partNumeral(part.number)}`}
              className="mt-2 flex flex-wrap gap-y-1"
            >
              {part.modules.map((m) => (
                <li key={m.id} className="mr-3 flex">
                  <ol className="flex" aria-label={m.title}>
                    {m.sections.map((s) => {
                      const state = waypointState(s.learner, s.available);
                      const label = `${sectionNumber(s.id)} ${s.title}, ${stateLabel(state)}`;
                      return (
                        <li key={s.id}>
                          {s.available ? (
                            <Link
                              to={`/read/${s.id}`}
                              aria-label={label}
                              title={label}
                              className="block rounded-full"
                            >
                              <Waypoint state={state} size={16} />
                            </Link>
                          ) : (
                            <span role="img" aria-label={label} title={label} className="block">
                              <Waypoint state={state} size={16} />
                            </span>
                          )}
                        </li>
                      );
                    })}
                  </ol>
                </li>
              ))}
            </ol>
          </li>
        );
      })}
    </ul>
  );
}
