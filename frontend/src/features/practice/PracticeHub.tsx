import { useState, type SubmitEvent } from "react";
import { useNavigate } from "react-router";

import type { AttemptOut, PracticeMode } from "../../api/types";
import { ErrorMessage, Loading } from "../../components/QueryState";
import { useCourse, usePracticeAttempts } from "../../hooks/api";
import { chapterNumber, percent } from "../../lib/sections";

const COUNTS = [6, 12, 24] as const;

function newSeed(): number {
  return Math.floor(Math.random() * 2_000_000_000) + 1;
}

/** Where cross-chapter practice starts: mixed practice, the final exam, or an interview drill. */
export function PracticeHub() {
  const course = useCourse();
  const navigate = useNavigate();

  if (course.isPending) return <Loading label="Loading chapters" />;
  if (course.isError) return <ErrorMessage error={course.error} onRetry={() => void course.refetch()} />;
  const modules = course.data.parts.flatMap((p) => p.modules).filter((m) => m.content_status !== "stub");
  const studied = modules.filter((m) => m.progress.sections_done > 0).map((m) => m.id);

  function start(mode: PracticeMode, params: Record<string, string> = {}) {
    const search = new URLSearchParams({ ...params, seed: String(newSeed()) });
    void navigate(`/practice/${mode}?${search.toString()}`);
  }

  return (
    <div className="mx-auto max-w-3xl px-5 pt-8 pb-20">
      <h1 className="font-read text-3xl font-semibold [font-stretch:100%]">Practice</h1>
      <p className="mt-2 max-w-[62ch] text-ink-soft">
        Test yourself across chapters. Questions from different chapters, mixed together, are harder than one
        chapter at a time, and that effort is what makes recall last. Concepts that need work come first.
      </p>

      <MixedForm
        modules={modules.map((m) => ({ id: m.id, title: m.title }))}
        studied={studied}
        onStart={(chosen, count) => {
          start("mixed", { modules: chosen.join(","), count: String(count) });
        }}
      />

      <section aria-labelledby="exam" className="mt-12">
        <h2 id="exam" className="font-read text-xl font-semibold [font-stretch:100%]">
          Final exam
        </h2>
        <p className="mt-1 max-w-[62ch]">
          Three questions from every chapter, about an hour. Answers and explanations wait until you finish,
          as in a real exam, so you see where you stand.
        </p>
        <LastResult mode="exam" />
        <button
          type="button"
          onClick={() => {
            start("exam");
          }}
          className="mt-4 rounded-md border border-ink px-4 py-2 font-semibold hover:bg-ink hover:text-paper"
        >
          Start the final exam
        </button>
      </section>

      <section aria-labelledby="drill" className="mt-12">
        <h2 id="drill" className="font-read text-xl font-semibold [font-stretch:100%]">
          Interview drill
        </h2>
        <p className="mt-1 max-w-[62ch]">
          Five open questions, answered as you would in a system design interview: talk it through or write an
          outline against the clock, then compare with a model answer and grade yourself. Each answer also
          shows how the topic tends to come up in interviews.
        </p>
        <LastResult mode="drill" />
        <button
          type="button"
          onClick={() => {
            start("drill", studied.length ? { modules: studied.join(",") } : {});
          }}
          className="mt-4 rounded-md border border-ink px-4 py-2 font-semibold hover:bg-ink hover:text-paper"
        >
          Start an interview drill
        </button>
      </section>
    </div>
  );
}

function MixedForm({
  modules,
  studied,
  onStart,
}: {
  modules: { id: string; title: string }[];
  studied: string[];
  onStart: (chosen: string[], count: number) => void;
}) {
  const [chosen, setChosen] = useState<string[]>(() => (studied.length ? studied : modules.map((m) => m.id)));
  const [count, setCount] = useState<number>(12);

  function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    if (chosen.length) onStart(chosen, count);
  }

  return (
    <section aria-labelledby="mixed" className="mt-10">
      <h2 id="mixed" className="font-read text-xl font-semibold [font-stretch:100%]">
        Mixed practice
      </h2>
      <p className="mt-1 max-w-[62ch]">
        Questions from the chapters you choose, interleaved. Each answer is explained straight away.
        {studied.length > 0 && " The chapters you have studied are chosen to start with."}
      </p>
      <LastResult mode="mixed" />
      <form onSubmit={submit} className="mt-4">
        <fieldset>
          <legend className="text-sm font-medium">Chapters</legend>
          <div className="mt-2 flex flex-wrap gap-2">
            {modules.map((m) => {
              const on = chosen.includes(m.id);
              return (
                <label
                  key={m.id}
                  title={m.title}
                  className={`flex cursor-pointer items-center gap-1.5 rounded-sm border px-2.5 py-1 text-sm has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-carmine ${
                    on ? "border-ink bg-ink text-paper" : "border-water-deep hover:border-ink"
                  }`}
                >
                  <input
                    type="checkbox"
                    checked={on}
                    onChange={() => {
                      setChosen((c) => (on ? c.filter((x) => x !== m.id) : [...c, m.id].sort()));
                    }}
                    className="sr-only"
                  />
                  <span aria-hidden="true">{chapterNumber(m.id)}</span>
                  <span className="sr-only">
                    Chapter {chapterNumber(m.id)}: {m.title}
                  </span>
                </label>
              );
            })}
          </div>
        </fieldset>
        <div className="mt-4 flex flex-wrap items-end gap-5">
          <label className="text-sm font-medium">
            Questions
            <select
              value={count}
              onChange={(e) => {
                setCount(Number(e.target.value));
              }}
              className="mt-1 block rounded-sm border border-water-deep bg-paper px-2 py-1.5 font-normal"
            >
              {COUNTS.map((n) => (
                <option key={n} value={n}>
                  {n}
                </option>
              ))}
            </select>
          </label>
          <button
            type="submit"
            disabled={chosen.length === 0}
            className="rounded-md border border-ink px-4 py-2 font-semibold hover:bg-ink hover:text-paper disabled:cursor-not-allowed disabled:opacity-50"
          >
            Start mixed practice
          </button>
          {chosen.length === 0 && <p className="text-sm text-ink-soft">Choose at least one chapter.</p>}
        </div>
      </form>
    </section>
  );
}

function LastResult({ mode }: { mode: PracticeMode }) {
  const attempts = usePracticeAttempts(mode);
  const last: AttemptOut | undefined = attempts.data?.[0];
  if (!last) return null;
  const date = new Date(last.submitted_at).toLocaleDateString(undefined, { day: "numeric", month: "short" });
  return (
    <p className="mt-2 text-sm text-ink-soft">
      Last time ({date}): {last.score} of {last.max_score}, {percent(last.percent)}.
      {attempts.data && attempts.data.length > 1 && ` ${String(attempts.data.length)} attempts so far.`}
    </p>
  );
}
