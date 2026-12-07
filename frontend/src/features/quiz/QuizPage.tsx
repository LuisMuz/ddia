import { useState } from "react";
import { Link, useParams } from "react-router";

import type { AttemptOut, ModuleDetail, QuestionOut } from "../../api/types";
import { ErrorMessage, Loading } from "../../components/QueryState";
import { Waypoint } from "../../components/Waypoint";
import { useAttempts, useModule, useQuiz, useSubmitAttempt } from "../../hooks/api";
import { chapterNumber, percent, plural, sectionNumber, stateLabel, waypointState } from "../../lib/sections";
import { points, toAnswerIn, type Answered } from "./grading";
import { QuestionCard } from "./QuestionCard";

type Phase =
  | { kind: "intro" }
  | { kind: "playing"; index: number; startedAt: string; answers: Record<string, Answered> }
  | { kind: "results"; attempt: AttemptOut; answers: Record<string, Answered> };

const WEAK = 0.6;

export function QuizPage() {
  const { moduleId = "" } = useParams();
  const quiz = useQuiz(moduleId);
  const module = useModule(moduleId);
  const attempts = useAttempts(moduleId);
  const submit = useSubmitAttempt(moduleId);
  const [phase, setPhase] = useState<Phase>({ kind: "intro" });

  if (quiz.isPending) return <Loading label="Loading the quiz" />;
  if (quiz.isError) return <ErrorMessage error={quiz.error} onRetry={() => void quiz.refetch()} />;
  const questions = quiz.data.questions;

  function start() {
    setPhase({ kind: "playing", index: 0, startedAt: new Date().toISOString(), answers: {} });
  }

  function finish(answers: Record<string, Answered>, startedAt: string) {
    const body = questions.flatMap((q) => {
      const a = answers[q.id];
      return a ? [toAnswerIn(q, a)] : [];
    });
    submit.mutate(
      { answers: body, started_at: startedAt },
      {
        onSuccess: (attempt) => {
          setPhase({ kind: "results", attempt, answers });
          window.scrollTo({ top: 0 });
        },
      },
    );
  }

  return (
    <div className="mx-auto max-w-2xl px-5 pt-8 pb-20">
      <p className="text-sm text-ink-soft">
        <Link to={`/modules/${moduleId}`} className="hover:underline hover:underline-offset-4">
          Chapter {chapterNumber(moduleId)}: {quiz.data.module_title}
        </Link>
      </p>

      {phase.kind === "intro" && (
        <>
          <h1 className="mt-1 font-read text-3xl font-semibold [font-stretch:100%]">Chapter quiz</h1>
          {questions.length === 0 ? (
            <p className="mt-4 text-ink-soft">
              This chapter has no questions yet. They arrive with its content.
            </p>
          ) : (
            <>
              <p className="mt-3 max-w-[60ch] text-ink-soft">
                {plural(questions.length, "question")}, one at a time. Commit to an answer before you see the
                explanation: recalling it is what makes it stick. Open questions you grade yourself against a
                model answer.
              </p>
              <button
                type="button"
                onClick={start}
                className="mt-6 rounded-md bg-carmine px-4 py-2.5 font-semibold text-paper hover:bg-carmine-deep"
              >
                Start the quiz
              </button>
            </>
          )}
          <History attempts={attempts.data ?? []} />
        </>
      )}

      {phase.kind === "playing" && (
        <div className="mt-6">
          {(() => {
            const question = questions[phase.index];
            if (!question) return null;
            const isLast = phase.index === questions.length - 1;
            return (
              <QuestionCard
                key={question.id}
                question={question}
                number={phase.index + 1}
                total={questions.length}
                isLast={isLast}
                onAnswered={(answered) => {
                  setPhase((p) =>
                    p.kind === "playing" ? { ...p, answers: { ...p.answers, [question.id]: answered } } : p,
                  );
                }}
                onNext={() => {
                  if (isLast) finish(phase.answers, phase.startedAt);
                  else setPhase({ ...phase, index: phase.index + 1 });
                }}
              />
            );
          })()}
          {submit.isPending && <p className="mt-4 text-sm text-ink-soft">Saving your answers…</p>}
          {submit.isError && (
            <p role="alert" className="mt-4 text-sm font-medium text-carmine-deep">
              Your answers were not saved: {submit.error.message}. Try &ldquo;See results&rdquo; again.
            </p>
          )}
        </div>
      )}

      {phase.kind === "results" && (
        <Results
          attempt={phase.attempt}
          answers={phase.answers}
          questions={questions}
          module={module.data}
          onRetake={start}
          history={attempts.data ?? []}
        />
      )}
    </div>
  );
}

interface ResultsProps {
  attempt: AttemptOut;
  answers: Record<string, Answered>;
  questions: QuestionOut[];
  module: ModuleDetail | undefined;
  onRetake: () => void;
  history: AttemptOut[];
}

function Results({ attempt, answers, questions, module, onRetake, history }: ResultsProps) {
  const weak = attempt.concepts.filter((c) => c.score < WEAK);
  const bySection = new Map<string, { earned: number; possible: number }>();
  for (const q of questions) {
    const a = answers[q.id];
    const entry = bySection.get(q.section_ref) ?? { earned: 0, possible: 0 };
    entry.possible += 1;
    entry.earned += a ? points(q, a) : 0;
    bySection.set(q.section_ref, entry);
  }

  return (
    <>
      <h1 className="mt-1 font-read text-3xl font-semibold [font-stretch:100%]">
        You scored {attempt.score} of {attempt.max_score}
      </h1>
      <p className="mt-2 text-ink-soft">
        {percent(attempt.percent)} overall. Sections where you score 80% or more, and that you have marked as
        done, count as mastered on the chart.
      </p>

      {module && (
        <section aria-labelledby="by-section" className="mt-8">
          <h2 id="by-section" className="text-lg font-semibold">
            By section
          </h2>
          <ol className="mt-2 divide-y divide-water-deep border-y border-water-deep">
            {module.sections
              .filter((s) => bySection.has(s.id))
              .map((s) => {
                const r = bySection.get(s.id) ?? { earned: 0, possible: 0 };
                const state = waypointState(s.learner, s.available);
                return (
                  <li key={s.id} className="flex items-center gap-3 py-2.5">
                    <Waypoint state={state} size={20} />
                    <span className="sr-only">{stateLabel(state)}: </span>
                    <Link
                      to={`/read/${s.id}`}
                      className="min-w-0 flex-1 hover:underline hover:underline-offset-4"
                    >
                      {sectionNumber(s.id)} {s.title}
                    </Link>
                    <span className="shrink-0 text-sm text-ink-soft">
                      {r.earned} of {r.possible}
                    </span>
                  </li>
                );
              })}
          </ol>
        </section>
      )}

      <section aria-labelledby="by-concept" className="mt-8">
        <h2 id="by-concept" className="text-lg font-semibold">
          {weak.length > 0 ? `${plural(weak.length, "concept")} to revisit` : "Concepts"}
        </h2>
        {weak.length === 0 && <p className="mt-1 text-ink-soft">No weak concepts in this attempt.</p>}
        <ul className="mt-2 space-y-1.5">
          {[...attempt.concepts]
            .sort((a, b) => a.score - b.score)
            .map((c) => (
              <li key={c.slug} className="flex items-baseline gap-3">
                <Link
                  to={`/glossary/${c.slug}`}
                  className="min-w-0 flex-1 hover:underline hover:underline-offset-4"
                >
                  {c.term}
                </Link>
                <span className={`shrink-0 text-sm ${c.score < WEAK ? "font-semibold" : "text-ink-soft"}`}>
                  {c.score < WEAK && "Needs work, "}
                  {percent(c.score)}
                </span>
              </li>
            ))}
        </ul>
      </section>

      <button
        type="button"
        onClick={onRetake}
        className="mt-10 rounded-md border border-ink px-4 py-2 font-semibold hover:bg-ink hover:text-paper"
      >
        Retake the quiz
      </button>
      <History attempts={history} />
    </>
  );
}

function History({ attempts }: { attempts: AttemptOut[] }) {
  if (attempts.length === 0) return null;
  return (
    <section aria-labelledby="history" className="mt-12">
      <h2 id="history" className="text-lg font-semibold">
        Earlier attempts
      </h2>
      <table className="mt-2 w-full text-sm">
        <thead>
          <tr className="border-b-2 border-ink text-left">
            <th className="py-1.5 font-semibold">Date</th>
            <th className="py-1.5 text-right font-semibold">Score</th>
          </tr>
        </thead>
        <tbody>
          {attempts.slice(0, 10).map((a) => (
            <tr key={a.id} className="border-b border-water-deep">
              <td className="py-1.5">
                {new Date(a.submitted_at).toLocaleString(undefined, {
                  dateStyle: "medium",
                  timeStyle: "short",
                })}
              </td>
              <td className="py-1.5 text-right">
                {a.score} of {a.max_score} ({percent(a.percent)})
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
