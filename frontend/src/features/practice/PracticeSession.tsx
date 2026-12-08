import { useEffect, useId, useState } from "react";
import { Link, Navigate, useParams, useSearchParams } from "react-router";

import type { AttemptOut, PracticeMode, PracticeQuestion, PracticeSet } from "../../api/types";
import { Markdown } from "../../components/markdown/Markdown";
import { ErrorMessage, Loading } from "../../components/QueryState";
import { usePracticeSet, useSubmitPractice } from "../../hooks/api";
import { chapterNumber, percent, plural, sectionNumber } from "../../lib/sections";
import {
  answerText,
  hasResponse,
  isCorrect,
  points,
  toAnswerIn,
  type Answered,
  type Response,
} from "../quiz/grading";
import { Options, QuestionCard } from "../quiz/QuestionCard";

const MODES: PracticeMode[] = ["mixed", "exam", "drill"];
const WEAK = 0.6;

/** One practice run. The seed in the URL fixes the set, so a reload keeps the same questions. */
export function PracticeSession() {
  const { mode = "" } = useParams();
  const [params] = useSearchParams();
  const seed = Number(params.get("seed"));
  if (!MODES.includes(mode as PracticeMode) || !Number.isInteger(seed) || seed <= 0) {
    return <Navigate to="/practice" replace />;
  }
  const modules = (params.get("modules") ?? "").split(",").filter(Boolean);
  const count = params.get("count") ? Number(params.get("count")) : null;
  return (
    <Session
      key={params.toString()}
      mode={mode as PracticeMode}
      modules={modules}
      count={count}
      seed={seed}
    />
  );
}

function Session({
  mode,
  modules,
  count,
  seed,
}: {
  mode: PracticeMode;
  modules: string[];
  count: number | null;
  seed: number;
}) {
  const set = usePracticeSet(mode, modules, count, seed);
  const submit = useSubmitPractice(mode);
  const [startedAt] = useState(() => new Date().toISOString());
  const [result, setResult] = useState<{ attempt: AttemptOut; answers: Record<string, Answered> } | null>(
    null,
  );

  if (set.isPending) return <Loading label="Drawing questions" />;
  if (set.isError) return <ErrorMessage error={set.error} onRetry={() => void set.refetch()} />;
  const s = set.data;

  function finish(answers: Record<string, Answered>) {
    const body = s.questions.map((q) =>
      toAnswerIn(q, answers[q.id] ?? { response: null, selfGrade: null, skipped: true }),
    );
    submit.mutate(
      { answers: body, started_at: startedAt },
      {
        onSuccess: (attempt) => {
          setResult({ attempt, answers });
          window.scrollTo({ top: 0 });
        },
      },
    );
  }

  return (
    <div className="mx-auto max-w-2xl px-5 pt-8 pb-20">
      <p className="text-sm text-ink-soft">
        <Link to="/practice" className="hover:underline hover:underline-offset-4">
          Practice
        </Link>
      </p>
      {result ? (
        <Results set={s} attempt={result.attempt} answers={result.answers} />
      ) : s.questions.length === 0 ? (
        <>
          <h1 className="mt-1 font-read text-3xl font-semibold [font-stretch:100%]">{s.title}</h1>
          <p className="mt-3 text-ink-soft">
            No questions match. Choose other chapters on the{" "}
            <Link to="/practice" className="underline underline-offset-3">
              practice page
            </Link>
            .
          </p>
        </>
      ) : (
        <>
          <h1 className="mt-1 font-read text-3xl font-semibold [font-stretch:100%]">{s.title}</h1>
          {s.reveal === "end" ? (
            <Exam set={s} startedAt={startedAt} onFinish={finish} saving={submit.isPending} />
          ) : (
            <Run set={s} onFinish={finish} saving={submit.isPending} />
          )}
          {submit.isError && (
            <p role="alert" className="mt-4 text-sm font-medium text-carmine-deep">
              Your answers were not saved: {submit.error.message}. Try again.
            </p>
          )}
        </>
      )}
    </div>
  );
}

function where(q: PracticeQuestion): string {
  return `, chapter ${String(chapterNumber(q.module_id))}: ${q.module_title}`;
}

/** Mixed practice and the drill: one question at a time, each explained once answered. */
function Run({
  set,
  onFinish,
  saving,
}: {
  set: PracticeSet;
  onFinish: (answers: Record<string, Answered>) => void;
  saving: boolean;
}) {
  const [index, setIndex] = useState(0);
  const [answers, setAnswers] = useState<Record<string, Answered>>({});
  const question = set.questions[index];
  if (!question) return null;
  const isLast = index === set.questions.length - 1;
  const drill = set.mode === "drill";

  return (
    <div className="mt-6">
      {index === 0 && (
        <p className="mb-6 max-w-[60ch] text-ink-soft">
          {drill
            ? `Answer as you would in an interview: say it aloud or jot an outline, about ${String(Math.round((set.minutes ?? 0) / set.questions.length))} minutes each. Then compare with the model answer.`
            : `${plural(set.questions.length, "question")} from ${plural(set.modules.length, "chapter")}. Commit to an answer before you see the explanation.`}
        </p>
      )}
      {drill && (
        <DrillClock
          key={question.id}
          minutes={(set.minutes ?? 0) / set.questions.length}
          stopped={question.id in answers}
        />
      )}
      <QuestionCard
        key={question.id}
        question={question}
        number={index + 1}
        total={set.questions.length}
        isLast={isLast}
        finishLabel={drill ? "Finish the drill" : "See results"}
        context={where(question)}
        afterReveal={
          question.interview_angle ? (
            <div className="mt-5">
              <h3 className="font-semibold">How it comes up in interviews</h3>
              <Markdown className="prose-read mt-1 text-base">{question.interview_angle}</Markdown>
            </div>
          ) : undefined
        }
        onAnswered={(answered) => {
          setAnswers((a) => ({ ...a, [question.id]: answered }));
        }}
        onNext={() => {
          if (isLast) onFinish(answers);
          else setIndex(index + 1);
        }}
      />
      {saving && <p className="mt-4 text-sm text-ink-soft">Saving your answers…</p>}
    </div>
  );
}

/** A per-question clock for the drill. It only informs: running over never cuts an answer off. */
function DrillClock({ minutes, stopped }: { minutes: number; stopped: boolean }) {
  const total = Math.max(60, Math.round(minutes * 60));
  const [left, setLeft] = useState(total);
  useEffect(() => {
    if (stopped) return;
    const timer = window.setInterval(() => {
      setLeft((l) => l - 1);
    }, 1000);
    return () => {
      window.clearInterval(timer);
    };
  }, [stopped]);
  if (stopped) {
    const used = total - left;
    return (
      <p className="mb-3 text-sm text-ink-soft tabular-nums">
        You took {Math.floor(used / 60)}:{String(used % 60).padStart(2, "0")} of {Math.round(total / 60)}{" "}
        minutes.
      </p>
    );
  }
  const abs = Math.abs(left);
  const clock = `${String(Math.floor(abs / 60))}:${String(abs % 60).padStart(2, "0")}`;
  return (
    <p className="mb-3 text-sm tabular-nums" role="timer" aria-live="off">
      {left >= 0 ? (
        <span className="text-ink-soft">{clock} left for this answer</span>
      ) : (
        <span className="font-semibold">Over time by {clock}: wrap up your answer.</span>
      )}
    </p>
  );
}

/** The exam: answers can be changed until the end; nothing is revealed before you finish. */
function Exam({
  set,
  startedAt,
  onFinish,
  saving,
}: {
  set: PracticeSet;
  startedAt: string;
  onFinish: (answers: Record<string, Answered>) => void;
  saving: boolean;
}) {
  const [index, setIndex] = useState(0);
  const [responses, setResponses] = useState<Record<string, Response>>({});
  const [confirming, setConfirming] = useState(false);
  const name = useId();
  const question = set.questions[index];
  const minutesIn = useMinutesSince(startedAt);
  if (!question) return null;
  const answered = set.questions.filter((q) => hasResponse(q, responses[q.id] ?? null)).length;
  const unanswered = set.questions.length - answered;
  const isLast = index === set.questions.length - 1;

  function finish() {
    if (unanswered > 0 && !confirming) {
      setConfirming(true);
      return;
    }
    const answers: Record<string, Answered> = {};
    for (const q of set.questions) {
      const r = responses[q.id] ?? null;
      answers[q.id] = {
        response: hasResponse(q, r) ? r : null,
        selfGrade: null,
        skipped: !hasResponse(q, r),
      };
    }
    onFinish(answers);
  }

  return (
    <div className="mt-2">
      <p className="text-ink-soft">
        {plural(set.questions.length, "question")}, about {set.minutes} minutes. {answered} answered,{" "}
        {minutesIn} {minutesIn === 1 ? "minute" : "minutes"} in.
      </p>
      <div className="mt-6">
        <p className="text-sm text-ink-soft">
          Question {index + 1} of {set.questions.length}
          {where(question)}
        </p>
        <fieldset className="mt-2">
          <legend className="font-read text-xl leading-snug font-semibold [font-stretch:100%]">
            {question.prompt}
          </legend>
          <div className="mt-5">
            <Options
              key={question.id}
              question={question}
              name={`${name}-${question.id}`}
              response={responses[question.id] ?? (question.type === "multi" ? [] : null)}
              locked={false}
              onChange={(r) => {
                setResponses((rs) => ({ ...rs, [question.id]: r }));
                setConfirming(false);
              }}
            />
          </div>
        </fieldset>
        <div className="mt-6 flex flex-wrap items-center gap-4">
          <button
            type="button"
            disabled={index === 0}
            onClick={() => {
              setIndex(index - 1);
            }}
            className="rounded-md border border-water-deep px-4 py-2 hover:border-ink disabled:opacity-40"
          >
            Previous question
          </button>
          {!isLast && (
            <button
              type="button"
              onClick={() => {
                setIndex(index + 1);
              }}
              className="rounded-md border border-ink px-4 py-2 font-semibold hover:bg-paper-deep"
            >
              Next question
            </button>
          )}
          <button
            type="button"
            onClick={finish}
            disabled={saving}
            className={`rounded-md px-4 py-2.5 font-semibold ${
              isLast || confirming
                ? "bg-carmine text-paper hover:bg-carmine-deep"
                : "text-sm text-ink-soft underline underline-offset-4 hover:text-ink"
            }`}
          >
            {confirming ? "Finish the exam anyway" : "Finish the exam"}
          </button>
        </div>
        {confirming && (
          <p role="alert" className="mt-3 text-sm">
            {plural(unanswered, "question")} {unanswered === 1 ? "has" : "have"} no answer and will score
            zero.
          </p>
        )}
      </div>
    </div>
  );
}

function useMinutesSince(iso: string): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = window.setInterval(() => {
      setNow(Date.now());
    }, 30_000);
    return () => {
      window.clearInterval(timer);
    };
  }, []);
  return Math.max(0, Math.floor((now - new Date(iso).getTime()) / 60_000));
}

function Results({
  set,
  attempt,
  answers,
}: {
  set: PracticeSet;
  attempt: AttemptOut;
  answers: Record<string, Answered>;
}) {
  const byChapter = new Map<string, { title: string; earned: number; possible: number }>();
  for (const q of set.questions) {
    const a = answers[q.id];
    const row = byChapter.get(q.module_id) ?? { title: q.module_title, earned: 0, possible: 0 };
    row.possible += 1;
    row.earned += a ? points(q, a) : 0;
    byChapter.set(q.module_id, row);
  }
  const weak = attempt.concepts.filter((c) => c.score < WEAK).sort((a, b) => a.score - b.score);
  const missed = set.questions.filter((q) => {
    const a = answers[q.id];
    return !a || points(q, a) < 1;
  });
  const [again] = useState(
    () =>
      new URLSearchParams({
        ...(set.mode === "exam" ? {} : { modules: set.modules.join(",") }),
        ...(set.mode === "mixed" ? { count: String(set.questions.length) } : {}),
        seed: String(Math.floor(Math.random() * 2_000_000_000) + 1),
      }),
  );

  return (
    <>
      <h1 className="mt-1 font-read text-3xl font-semibold [font-stretch:100%]">
        You scored {attempt.score} of {attempt.max_score}
      </h1>
      <p className="mt-2 text-ink-soft">
        {percent(attempt.percent)} in {set.title.toLowerCase()}. These answers count towards each
        concept&apos;s mastery and each section&apos;s quiz score.
      </p>

      <section aria-labelledby="by-chapter" className="mt-8">
        <h2 id="by-chapter" className="text-lg font-semibold">
          By chapter
        </h2>
        <ol className="mt-2 divide-y divide-water-deep border-y border-water-deep">
          {[...byChapter.entries()]
            .sort(([a], [b]) => a.localeCompare(b))
            .map(([id, r]) => (
              <li key={id} className="flex items-baseline gap-3 py-2">
                <Link to={`/quiz/${id}`} className="min-w-0 flex-1 hover:underline hover:underline-offset-4">
                  {chapterNumber(id)}. {r.title}
                </Link>
                <span
                  className={`shrink-0 text-sm ${r.earned / r.possible < WEAK ? "font-semibold" : "text-ink-soft"}`}
                >
                  {r.earned} of {r.possible}
                </span>
              </li>
            ))}
        </ol>
      </section>

      {weak.length > 0 && (
        <section aria-labelledby="revisit" className="mt-8">
          <h2 id="revisit" className="text-lg font-semibold">
            {plural(weak.length, "concept")} to revisit
          </h2>
          <ul className="mt-2 space-y-1">
            {weak.map((c) => (
              <li key={c.slug} className="flex items-baseline gap-3">
                <Link
                  to={`/glossary/${c.slug}`}
                  className="min-w-0 flex-1 hover:underline hover:underline-offset-4"
                >
                  {c.term}
                </Link>
                <span className="text-sm text-ink-soft">{percent(c.score)}</span>
              </li>
            ))}
          </ul>
        </section>
      )}

      {set.reveal === "end" && missed.length > 0 && (
        <section aria-labelledby="missed" className="mt-8">
          <h2 id="missed" className="text-lg font-semibold">
            Questions you missed
          </h2>
          <ol className="mt-2 space-y-5">
            {missed.map((q) => {
              const a = answers[q.id];
              return (
                <li key={q.id} className="border-l-[3px] border-ink pl-4">
                  <p className="font-read font-semibold [font-stretch:100%]">{q.prompt}</p>
                  <p className="mt-1 text-sm">
                    {a && !a.skipped && !isCorrect(q, a.response)
                      ? "Your answer was wrong. "
                      : "Not answered. "}
                    <span className="font-semibold">Answer: {answerText(q)}</span>
                  </p>
                  <Markdown className="prose-read mt-1 text-base text-ink-soft">{q.explanation}</Markdown>
                  <p className="mt-1 text-sm">
                    Revisit{" "}
                    <Link to={`/read/${q.section_ref}`} className="underline underline-offset-3">
                      section {sectionNumber(q.section_ref)} {q.section_title}
                    </Link>
                  </p>
                </li>
              );
            })}
          </ol>
        </section>
      )}

      <div className="mt-10 flex flex-wrap items-center gap-5">
        <Link
          to={`/practice/${set.mode}?${again.toString()}`}
          className="rounded-md border border-ink px-4 py-2 font-semibold hover:bg-ink hover:text-paper"
        >
          {set.mode === "exam" ? "Take another exam" : "Practise again with new questions"}
        </Link>
        <Link to="/practice" className="underline underline-offset-4">
          Back to practice
        </Link>
      </div>
    </>
  );
}
