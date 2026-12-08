import { Link } from "react-router";

import type { ActivityItem } from "../../api/types";
import { ErrorMessage, Loading } from "../../components/QueryState";
import { Pin } from "../../components/Waypoint";
import { useCourse, useDashboard } from "../../hooks/api";
import { percent, plural, sectionNumber } from "../../lib/sections";
import { relativeTime } from "../../lib/time";
import { CoverageRows } from "./CoverageRows";
import { YourData } from "./YourData";

const ACTIVITY_WORDS: Record<ActivityItem["kind"], string> = {
  section_done: "Marked as done",
  section_visited: "Read",
  quiz_attempt: "Answered questions in",
  note_saved: "Wrote a note on",
};

/** Quiz attempts are keyed by module, or by practice mode for cross-chapter practice. */
function quizLink(key: string): string {
  return ["mixed", "exam", "drill"].includes(key) ? "/practice" : `/quiz/${key}`;
}

function activityLink(item: ActivityItem): string {
  return item.kind === "quiz_attempt" ? quizLink(item.module_id ?? item.ref_id) : `/read/${item.ref_id}`;
}

/** The survey report: what needs work first, then where to continue, then how much of the territory is charted. */
export function SurveyPage() {
  const dashboard = useDashboard();
  const course = useCourse();

  if (dashboard.isPending) return <Loading label="Preparing the survey report" />;
  if (dashboard.isError)
    return <ErrorMessage error={dashboard.error} onRetry={() => void dashboard.refetch()} />;
  const d = dashboard.data;
  const o = d.overall;

  return (
    <div className="mx-auto max-w-3xl px-5 pt-8 pb-20">
      <h1 className="font-read text-3xl font-semibold [font-stretch:100%]">Survey report</h1>
      <p className="mt-2 max-w-[60ch] text-ink-soft">
        {o.sections_done === 0
          ? `Nothing charted yet. ${plural(o.sections_available, "section")} ${o.sections_available === 1 ? "is" : "are"} ready to read.`
          : `You have done ${o.sections_done} of ${plural(o.sections_total, "section")} (${percent(o.percent_done)}) and mastered ${o.sections_mastered}. Mastered means done, with 80% or more on the section's quiz questions.`}
      </p>

      <section aria-labelledby="reviews" className="mt-10">
        <h2 id="reviews" className="text-lg font-semibold">
          Reviews
        </h2>
        {d.review.due + d.review.new === 0 ? (
          <p className="mt-1 text-ink-soft">
            {d.review.reviewed_today > 0
              ? `You reviewed ${plural(d.review.reviewed_today, "card")} today, and nothing else is due.`
              : "No cards due. Mark sections as done to add their flashcards to your reviews."}
          </p>
        ) : (
          <div className="mt-1 flex flex-wrap items-center gap-x-6 gap-y-3">
            <p>
              {[
                d.review.due > 0 &&
                  `${plural(d.review.due, "card")} ${d.review.due === 1 ? "is" : "are"} due`,
                d.review.new > 0 && `${plural(d.review.new, "new card")} ready to learn`,
              ]
                .filter(Boolean)
                .join(", and ")}
              .{d.review.reviewed_today > 0 && ` You have reviewed ${String(d.review.reviewed_today)} today.`}
            </p>
            <Link
              to="/review"
              className="rounded-md bg-carmine px-4 py-2.5 font-semibold text-paper hover:bg-carmine-deep"
            >
              Start reviewing
            </Link>
          </div>
        )}
      </section>

      <section aria-labelledby="needs-work" className="mt-10">
        <h2 id="needs-work" className="text-lg font-semibold">
          Needs work
        </h2>
        {d.weak_concepts.length === 0 ? (
          <p className="mt-1 text-ink-soft">
            {d.quiz.length === 0 && d.review.reviewed_today === 0
              ? "Nothing measured yet. After a quiz or a review, concepts under 60% appear here."
              : "No weak concepts. Every concept you have practised is at 60% or more."}
          </p>
        ) : (
          <>
            <p className="mt-1 text-ink-soft">
              {plural(d.weak_concepts.length, "concept")} under 60%, weighting your most recent quiz answers
              and card reviews most. Reread where each is taught, then test yourself again.
            </p>
            <ul className="mt-3 divide-y divide-water-deep border-y border-water-deep">
              {d.weak_concepts.map((c) => (
                <li key={c.slug} className="flex flex-wrap items-baseline gap-x-3 gap-y-1 py-2">
                  <Link
                    to={`/glossary/${c.slug}`}
                    className="min-w-0 flex-1 font-medium hover:underline hover:underline-offset-4"
                  >
                    {c.term}
                  </Link>
                  <span className="shrink-0 text-sm text-ink-soft">
                    {percent(c.score)} over {plural(c.observations, "answer")}
                  </span>
                  {c.section_id && (
                    <Link
                      to={`/read/${c.section_id}`}
                      className="shrink-0 text-sm underline underline-offset-3"
                    >
                      Reread {sectionNumber(c.section_id)}
                    </Link>
                  )}
                </li>
              ))}
            </ul>
          </>
        )}
      </section>

      {d.continue_reading && (
        <section aria-labelledby="continue" className="mt-10">
          <h2 id="continue" className="text-lg font-semibold">
            {d.continue_reading.reason === "last_visited" ? "Continue reading" : "Read next"}
          </h2>
          <div className="mt-3 flex flex-wrap items-center gap-4">
            <Link
              to={`/read/${d.continue_reading.id}`}
              className="inline-flex items-center gap-2 rounded-md border border-ink px-4 py-2.5 font-semibold hover:bg-paper-deep"
            >
              <Pin size={12} />
              {sectionNumber(d.continue_reading.id)} {d.continue_reading.title}
            </Link>
            <span className="text-sm text-ink-soft">{d.continue_reading.module_title}</span>
          </div>
        </section>
      )}

      <section aria-labelledby="coverage" className="mt-10">
        <h2 id="coverage" className="text-lg font-semibold">
          Coverage by part
        </h2>
        <div className="mt-3">
          {course.data ? <CoverageRows parts={course.data.parts} /> : <Loading label="Loading the chart" />}
        </div>
      </section>

      {d.quiz.length > 0 && (
        <section aria-labelledby="quizzes" className="mt-10">
          <h2 id="quizzes" className="text-lg font-semibold">
            Quiz results
          </h2>
          <table className="mt-2 w-full text-sm">
            <thead>
              <tr className="border-b-2 border-ink text-left">
                <th className="py-1.5 font-semibold">Chapter</th>
                <th className="py-1.5 text-right font-semibold">Attempts</th>
                <th className="py-1.5 text-right font-semibold">Latest</th>
                <th className="py-1.5 text-right font-semibold">Best</th>
              </tr>
            </thead>
            <tbody>
              {d.quiz.map((q) => (
                <tr key={q.module_id} className="border-b border-water-deep">
                  <td className="py-1.5">
                    <Link to={quizLink(q.module_id)} className="hover:underline hover:underline-offset-4">
                      {q.module_title}
                    </Link>
                  </td>
                  <td className="py-1.5 text-right">{q.attempts}</td>
                  <td className="py-1.5 text-right">{percent(q.latest_score)}</td>
                  <td className="py-1.5 text-right">{percent(q.best_score)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}

      {d.recent_activity.length > 0 && (
        <section aria-labelledby="activity" className="mt-10">
          <h2 id="activity" className="text-lg font-semibold">
            Recent activity
          </h2>
          <ul className="mt-2 space-y-1.5 text-sm">
            {d.recent_activity.map((a) => (
              <li key={`${a.kind}:${a.ref_id}:${a.at}`} className="flex gap-3">
                <span className="w-28 shrink-0 text-ink-soft">{relativeTime(a.at)}</span>
                <span>
                  {ACTIVITY_WORDS[a.kind]}{" "}
                  <Link to={activityLink(a)} className="font-medium hover:underline hover:underline-offset-4">
                    {a.title}
                  </Link>
                  {a.detail && <span className="text-ink-soft">, {a.detail}</span>}
                </span>
              </li>
            ))}
          </ul>
        </section>
      )}

      <div className="mt-12 border-t border-water-deep pt-8">
        <YourData />
      </div>
    </div>
  );
}
