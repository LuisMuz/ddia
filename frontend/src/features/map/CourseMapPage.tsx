import { Link } from "react-router";

import { ErrorMessage, Loading } from "../../components/QueryState";
import { Pin } from "../../components/Waypoint";
import { useCourse, useDashboard } from "../../hooks/api";
import { formatPages, plural, sectionNumber } from "../../lib/sections";
import { MapLegend } from "./MapLegend";
import { RegionChart } from "./RegionChart";

/** Home: the survey chart of the whole book. The one bold element in the app. */
export function CourseMapPage() {
  const course = useCourse();
  const dashboard = useDashboard();

  if (course.isPending) return <Loading label="Drawing the chart" />;
  if (course.isError) return <ErrorMessage error={course.error} onRetry={() => void course.refetch()} />;

  const { progress } = course.data;
  const next = dashboard.data?.continue_reading ?? null;
  const weak = dashboard.data?.weak_concepts ?? [];
  const review = dashboard.data?.review;
  const due = review?.due ?? 0;
  const waiting = due + (review?.new ?? 0);
  const nextPages = next
    ? course.data.parts
        .flatMap((p) => p.modules)
        .flatMap((m) => m.sections)
        .find((s) => s.id === next.id)?.book_pages
    : undefined;

  return (
    <div className="mx-auto max-w-7xl px-5 pt-8 pb-16">
      <div className="max-w-3xl">
        <h1 className="font-read text-3xl leading-tight font-semibold [font-stretch:100%]">
          {course.data.title}
        </h1>
        <p className="mt-2 text-ink-soft">
          You have charted {progress.sections_done} of {plural(progress.sections_total, "section")}
          {progress.sections_mastered > 0 && <>, and mastered {progress.sections_mastered}</>}.{" "}
          {progress.sections_available < progress.sections_total &&
            `So far ${progress.sections_available} sections are written; the rest are drawn dashed.`}
        </p>
      </div>

      {(next || weak.length > 0 || waiting > 0) && (
        <div className="mt-6 flex flex-col gap-4 sm:flex-row sm:items-center sm:gap-8">
          {due > 0 && (
            <Link
              to="/review"
              className="self-start rounded-md bg-carmine px-4 py-2.5 font-semibold text-paper hover:bg-carmine-deep sm:self-auto"
            >
              Review {plural(due, "card")}
            </Link>
          )}
          {(weak.length > 0 || (waiting > 0 && due === 0)) && (
            <p className="order-first text-sm sm:order-last">
              {waiting > 0 && due === 0 && (
                <>
                  <Link to="/review" className="font-semibold underline underline-offset-3">
                    {plural(waiting, "new card")} to learn
                  </Link>
                  {weak.length > 0 && ". "}
                </>
              )}
              {weak.length > 0 && (
                <>
                  <span className="font-semibold">
                    {plural(weak.length, "concept")} {weak.length === 1 ? "needs" : "need"} work:{" "}
                  </span>
                  {weak.slice(0, 4).map((c, i) => (
                    <span key={c.slug}>
                      {i > 0 && ", "}
                      <Link to={`/glossary/${c.slug}`} className="underline underline-offset-3">
                        {c.term}
                      </Link>
                    </span>
                  ))}
                </>
              )}
            </p>
          )}
          {next && (
            <div className="flex items-center gap-4">
              <Link
                to={`/read/${next.id}`}
                className={
                  due > 0
                    ? "inline-flex shrink-0 items-center gap-2 rounded-md border border-ink px-4 py-2.5 font-semibold whitespace-nowrap hover:bg-paper-deep"
                    : "inline-flex shrink-0 items-center gap-2 rounded-md bg-carmine px-4 py-2.5 font-semibold whitespace-nowrap text-paper hover:bg-carmine-deep"
                }
              >
                <Pin size={12} className={due > 0 ? "" : "[&_path]:fill-paper [&_circle]:fill-carmine"} />
                {next.reason === "last_visited" ? "Continue reading" : "Start reading"}
              </Link>
              <p className="text-sm leading-snug">
                <span className="font-medium">
                  {sectionNumber(next.id)} {next.title}
                </span>
                <span className="block text-ink-soft">
                  {next.module_title}
                  {nextPages && `, ${formatPages(nextPages)}`}
                </span>
              </p>
            </div>
          )}
        </div>
      )}

      <div className="mt-12 grid gap-x-6 gap-y-14 lg:grid-cols-3">
        {course.data.parts.map((part) => (
          <RegionChart key={part.number} part={part} hereId={next?.id ?? null} />
        ))}
      </div>
      <MapLegend />
    </div>
  );
}
