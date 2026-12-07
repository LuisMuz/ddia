import { Link, useParams } from "react-router";

import type { ModuleDetail } from "../../api/types";
import { Markdown } from "../../components/markdown/Markdown";
import { ErrorMessage, Loading } from "../../components/QueryState";
import { Waypoint } from "../../components/Waypoint";
import { useModule } from "../../hooks/api";
import {
  chapterNumber,
  formatPages,
  percent,
  plural,
  sectionNumber,
  stateLabel,
  waypointState,
} from "../../lib/sections";

/** A chapter's overview: what it covers, its route of sections, the quiz, exercises and further reading. */
export function ModulePage() {
  const { moduleId = "" } = useParams();
  const module = useModule(moduleId);

  if (module.isPending) return <Loading label="Opening the chapter" />;
  if (module.isError) return <ErrorMessage error={module.error} onRetry={() => void module.refetch()} />;
  const m = module.data;
  const stub = m.content_status === "stub";

  return (
    <div className="mx-auto max-w-5xl px-5 pt-8 pb-20">
      <p className="text-sm text-ink-soft">
        <Link to="/" className="hover:underline hover:underline-offset-4">
          Chart
        </Link>
        <span aria-hidden="true" className="mx-1.5">
          /
        </span>
        Chapter {chapterNumber(m.id)}
      </p>
      <h1 className="mt-1 font-read text-3xl leading-tight font-semibold [font-stretch:100%]">{m.title}</h1>
      <p className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1">
        <span className="rounded-sm bg-ink px-2 py-0.5 text-sm font-semibold text-paper">
          Read: {formatPages(m.book_pages)}
        </span>
        <span className="text-sm text-ink-soft">{progressPhrase(m)}</span>
      </p>

      {stub ? (
        <p className="mt-8 max-w-[60ch] font-read text-read leading-relaxed">
          This chapter is not written yet. Read {formatPages(m.book_pages)} in the book; its sections are
          listed below so you can plan.
        </p>
      ) : (
        <div className="mt-8 grid gap-10 md:grid-cols-[minmax(0,1fr)_18rem]">
          <div>
            {m.summary && (
              <p className="font-read text-read leading-relaxed [font-stretch:100%]">{m.summary}</p>
            )}
            {m.learning_objectives.length > 0 && (
              <>
                <h2 className="mt-8 text-lg font-semibold">After this chapter you can</h2>
                <ul className="mt-2 list-disc space-y-1 pl-5">
                  {m.learning_objectives.map((o) => (
                    <li key={o}>{o}</li>
                  ))}
                </ul>
              </>
            )}
          </div>
          <QuizBox module={m} />
        </div>
      )}

      <h2 className="mt-12 text-lg font-semibold">Sections</h2>
      <ol className="mt-3 divide-y divide-water-deep border-y border-water-deep">
        {m.sections.map((s) => {
          const state = waypointState(s.learner, s.available);
          return (
            <li key={s.id} className="flex items-center gap-3 py-3">
              <Waypoint state={state} size={20} />
              <div className="min-w-0 flex-1">
                {s.available ? (
                  <Link to={`/read/${s.id}`} className="font-medium hover:underline hover:underline-offset-4">
                    {sectionNumber(s.id)} {s.title}
                  </Link>
                ) : (
                  <span className="font-medium text-ink-soft">
                    {sectionNumber(s.id)} {s.title}
                  </span>
                )}
                <span className="sr-only">, {stateLabel(state)}</span>
              </div>
              <span className="shrink-0 text-sm text-ink-soft">{formatPages(s.book_pages)}</span>
            </li>
          );
        })}
      </ol>

      {m.exercises_md && (
        <section aria-labelledby="exercises" className="mt-12">
          <h2 id="exercises" className="text-lg font-semibold">
            Exercises
          </h2>
          <Markdown className="prose-read mt-2">{m.exercises_md.replace(/^# .*\n/, "")}</Markdown>
        </section>
      )}

      {m.resources.length > 0 && (
        <section aria-labelledby="resources" className="mt-12">
          <h2 id="resources" className="text-lg font-semibold">
            Further reading
          </h2>
          <ul className="mt-3 space-y-4">
            {m.resources.map((r) => (
              <li key={r.url} className="max-w-[66ch]">
                <a
                  href={r.url}
                  target="_blank"
                  rel="noreferrer"
                  className="font-medium underline underline-offset-4"
                >
                  {r.title}
                </a>
                <span className="ml-2 text-sm text-ink-soft">{r.kind}</span>
                <p className="mt-0.5 text-ink-soft">{r.why}</p>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}

function progressPhrase(m: ModuleDetail): string {
  const p = m.progress;
  if (m.content_status === "stub") return `${plural(p.sections_total, "section")}, coming soon`;
  const parts = [`${p.sections_done} of ${plural(p.sections_total, "section")} done`];
  if (p.sections_mastered > 0) parts.push(`${p.sections_mastered} mastered`);
  return parts.join(", ");
}

function QuizBox({ module: m }: { module: ModuleDetail }) {
  if (m.question_count === 0) return null;
  const latest = m.progress.latest_quiz_score;
  return (
    <aside className="self-start rounded-md border border-ink p-4">
      <h2 className="font-semibold">Chapter quiz</h2>
      <p className="mt-1 text-sm text-ink-soft">
        {plural(m.question_count, "question")}.{" "}
        {latest === null ? "You have not taken it yet." : `Your latest score: ${percent(latest)}.`} Scoring
        80% or more on a section&apos;s questions marks it mastered.
      </p>
      <Link
        to={`/quiz/${m.id}`}
        className="mt-3 inline-block rounded-md border border-ink px-3 py-1.5 font-semibold hover:bg-ink hover:text-paper"
      >
        {latest === null ? "Take the quiz" : "Retake the quiz"}
      </Link>
    </aside>
  );
}
