import { useId, useState, type ReactNode } from "react";
import { Link } from "react-router";

import type { QuestionOut } from "../../api/types";
import { Markdown } from "../../components/markdown/Markdown";
import { sectionNumber } from "../../lib/sections";
import { answerText, hasResponse, isCorrect, type Answered, type Response, type SelfGrade } from "./grading";

interface QuestionCardProps {
  question: QuestionOut;
  number: number;
  total: number;
  onAnswered: (answered: Answered) => void;
  onNext: () => void;
  isLast: boolean;
  /** Shown beside the question number, e.g. the chapter a mixed-practice question comes from. */
  context?: ReactNode;
  /** Shown under the explanation once the answer is revealed. */
  afterReveal?: ReactNode;
  /** Label of the button after the last question. */
  finishLabel?: string;
}

const SELF_GRADES: { grade: SelfGrade; label: string }[] = [
  { grade: "correct", label: "I got it" },
  { grade: "partial", label: "Partly" },
  { grade: "wrong", label: "I missed it" },
];

/** One question: the learner commits an answer, then sees the explanation. Retrieval before reveal. */
export function QuestionCard({
  question,
  number,
  total,
  onAnswered,
  onNext,
  isLast,
  context,
  afterReveal,
  finishLabel = "See results",
}: QuestionCardProps) {
  const [response, setResponse] = useState<Response>(question.type === "multi" ? [] : null);
  const [revealed, setRevealed] = useState<Answered | null>(null);
  const [selfGrade, setSelfGrade] = useState<SelfGrade | null>(null);
  const name = useId();
  const locked = revealed !== null;

  function reveal(skipped: boolean) {
    const answered: Answered = { response: skipped ? null : response, selfGrade: null, skipped };
    setRevealed(answered);
    // A skip is final: there is no answer of your own to grade against the model answer.
    if (!question.self_graded || skipped) onAnswered(answered);
  }

  function grade(g: SelfGrade) {
    setSelfGrade(g);
    if (revealed) onAnswered({ ...revealed, selfGrade: g });
  }

  const autoCorrect =
    revealed && !question.self_graded && !revealed.skipped && isCorrect(question, revealed.response);
  const canContinue = revealed !== null && (!question.self_graded || revealed.skipped || selfGrade !== null);

  return (
    <div>
      <p className="text-sm text-ink-soft">
        Question {number} of {total}
        {context}
      </p>
      <fieldset className="mt-2">
        <legend className="font-read text-xl leading-snug font-semibold [font-stretch:100%]">
          {question.prompt}
        </legend>
        <div className="mt-5">
          {question.self_graded ? (
            <>
              <label htmlFor={`${name}-text`} className="text-sm font-medium">
                Your answer, in a sentence or two
              </label>
              <textarea
                id={`${name}-text`}
                rows={4}
                disabled={locked}
                value={typeof response === "string" ? response : ""}
                onChange={(e) => {
                  setResponse(e.target.value);
                }}
                className="mt-1 w-full rounded-sm border border-water-deep bg-paper p-3 font-read leading-relaxed focus:border-ink disabled:text-ink-soft"
              />
            </>
          ) : (
            <Options
              question={question}
              name={name}
              response={response}
              locked={locked}
              onChange={setResponse}
            />
          )}
        </div>
      </fieldset>

      {!locked ? (
        <div className="mt-6 flex flex-wrap items-center gap-5">
          <button
            type="button"
            onClick={() => {
              reveal(false);
            }}
            disabled={!hasResponse(question, response)}
            className="rounded-md bg-carmine px-4 py-2.5 font-semibold text-paper hover:bg-carmine-deep disabled:cursor-not-allowed disabled:opacity-50"
          >
            {question.self_graded ? "Compare with the model answer" : "Check answer"}
          </button>
          <button
            type="button"
            onClick={() => {
              reveal(true);
            }}
            className="text-sm text-ink-soft underline underline-offset-4 hover:text-ink"
          >
            I don&apos;t know, show me
          </button>
        </div>
      ) : (
        <section aria-live="polite" className="mt-6 border-l-[3px] border-ink pl-4">
          {question.self_graded ? (
            <>
              <h3 className="font-semibold">Model answer</h3>
              <p className="mt-1 font-read leading-relaxed [font-stretch:100%]">{answerText(question)}</p>
            </>
          ) : (
            <p className="font-semibold">
              {revealed.skipped ? "The answer: " : autoCorrect ? "Correct. " : "Not quite. The answer: "}
              {!autoCorrect && <span className="font-normal">{answerText(question)}</span>}
            </p>
          )}
          <div className="mt-2 text-ink-soft">
            <Markdown className="prose-read text-base">{question.explanation}</Markdown>
          </div>
          <p className="mt-3 text-sm">
            Revisit{" "}
            <Link to={`/read/${question.section_ref}`} className="underline underline-offset-3">
              section {sectionNumber(question.section_ref)}
            </Link>
          </p>
          {question.self_graded && !revealed.skipped && (
            <fieldset className="mt-4">
              <legend className="text-sm font-medium">How close was your answer?</legend>
              <div className="mt-2 flex flex-wrap gap-2">
                {SELF_GRADES.map((g) => (
                  <button
                    key={g.grade}
                    type="button"
                    aria-pressed={selfGrade === g.grade}
                    onClick={() => {
                      grade(g.grade);
                    }}
                    className={`rounded-md border border-ink px-3 py-1.5 text-sm font-semibold ${
                      selfGrade === g.grade ? "bg-ink text-paper" : "hover:bg-paper-deep"
                    }`}
                  >
                    {g.label}
                  </button>
                ))}
              </div>
            </fieldset>
          )}
          {afterReveal}
        </section>
      )}

      {canContinue && (
        <button
          type="button"
          onClick={onNext}
          className="mt-8 rounded-md bg-carmine px-4 py-2.5 font-semibold text-paper hover:bg-carmine-deep"
        >
          {isLast ? finishLabel : "Next question"}
        </button>
      )}
    </div>
  );
}

interface OptionsProps {
  question: QuestionOut;
  name: string;
  response: Response;
  locked: boolean;
  onChange: (response: Response) => void;
}

export function Options({ question, name, response, locked, onChange }: OptionsProps) {
  const choices: { value: number | boolean; label: string }[] =
    question.type === "true_false"
      ? [
          { value: true, label: "True" },
          { value: false, label: "False" },
        ]
      : (question.options ?? []).map((label, i) => ({ value: i, label }));
  const multi = question.type === "multi";
  const selected = (value: number | boolean) =>
    multi ? Array.isArray(response) && response.includes(value as number) : response === value;

  function toggle(value: number | boolean) {
    if (!multi) {
      onChange(value);
      return;
    }
    const current = Array.isArray(response) ? response : [];
    const v = value as number;
    onChange(current.includes(v) ? current.filter((x) => x !== v) : [...current, v]);
  }

  return (
    <>
      {multi && <p className="mb-2 text-sm text-ink-soft">Choose every answer that applies.</p>}
      <ul className="space-y-2">
        {choices.map((c) => {
          const id = `${name}-${String(c.value)}`;
          const isAnswer =
            locked &&
            (Array.isArray(question.answer)
              ? question.answer.includes(c.value as number)
              : question.answer === c.value);
          return (
            <li key={id}>
              <label
                htmlFor={id}
                className={`flex cursor-pointer items-start gap-3 rounded-md border px-3 py-2.5 ${
                  selected(c.value) ? "border-ink bg-paper-deep" : "border-water-deep hover:border-ink"
                } ${locked ? "cursor-default" : ""}`}
              >
                <input
                  id={id}
                  type={multi ? "checkbox" : "radio"}
                  name={name}
                  checked={selected(c.value)}
                  disabled={locked}
                  onChange={() => {
                    toggle(c.value);
                  }}
                  className="mt-1 accent-ink"
                />
                <span className="flex-1">{c.label}</span>
                {isAnswer && <span className="text-sm font-semibold">Answer</span>}
                {locked && !isAnswer && selected(c.value) && (
                  <span className="text-sm text-ink-soft">Your answer</span>
                )}
              </label>
            </li>
          );
        })}
      </ul>
    </>
  );
}
