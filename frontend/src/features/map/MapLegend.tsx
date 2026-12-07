import { Pin, Waypoint } from "../../components/Waypoint";
import type { WaypointState } from "../../lib/sections";

const ITEMS: { state: WaypointState; label: string }[] = [
  { state: "not_started", label: "Not started" },
  { state: "reading", label: "Reading" },
  { state: "done", label: "Done" },
  { state: "mastered", label: "Mastered (quiz score 80% or more)" },
  { state: "uncharted", label: "Coming soon" },
];

export function MapLegend() {
  return (
    <div className="mt-12 border-t border-water-deep pt-4">
      <h2 className="sr-only">Key</h2>
      <ul className="flex flex-wrap items-center gap-x-6 gap-y-2 text-sm text-ink-soft">
        {ITEMS.map((item) => (
          <li key={item.state} className="flex items-center gap-1.5">
            <Waypoint state={item.state} size={18} />
            {item.label}
          </li>
        ))}
        <li className="flex items-center gap-1.5">
          <Pin size={12} />
          You are here
        </li>
      </ul>
    </div>
  );
}
