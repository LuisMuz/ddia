import { useEffect, useState } from "react";
import { Link } from "react-router";

import type { ReviewCard, ReviewGrade, ReviewQueue } from "../../api/types";
import { Markdown } from "../../components/markdown/Markdown";
import { ErrorMessage, Loading } from "../../components/QueryState";
import { useReviewCard, useReviewQueue } from "../../hooks/api";
import { plural, sectionNumber } from "../../lib/sections";
import { relativeTime } from "../../lib/time";

const GRADES: { grade: ReviewGrade; label: string; key: string }[] = [
  { grade: "again", label: "Again", key: "1" },
  { grade: "hard", label: "Hard", key: "2" },
  { grade: "good", label: "Good", key: "3" },
  { grade: "easy", label: "Easy", key: "4" },
];

function interval(days: number | undefined): string {
  if (days === undefined) return "a few days";
  return days === 1 ? "1 day" : `${String(days)} days`;
}

function isTypingTarget(target: EventTarget | null): boolean {
  return target instanceof HTMLElement && ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName);
}

/** Flashcard review: one card at a time, answer folded until the learner asks for it, then a self-grade. */
export function ReviewPage() {
  const queue = useReviewQueue();
  const [session, setSession] = useState(0);

  if (queue.isPending) return <Loading label="Gathering cards" />;
  if (queue.isError) return <ErrorMessage error={queue.error} onRetry={() => void queue.refetch()} />;
  return (
    <ReviewSession
      key={session}
      queue={queue.data}
      onRestart={() => {
        void queue.refetch().then(() => {
          setSession((n) => n + 1);
        });
      }}
    />
  );
}

function ReviewSession({ queue, onRestart }: { queue: ReviewQueue; onRestart: () => void }) {
  // The session works from the queue as it was when it started; cards graded "Again" come back once at the end.
  const [cards, setCards] = useState<ReviewCard[]>(() => [...queue.cards]);
  const [index, setIndex] = useState(0);
  const [revealed, setRevealed] = useState(false);
  const [graded, setGraded] = useState(0);
  const [nextDue, setNextDue] = useState<string | null>(null);
  const review = useReviewCard();
  const card = cards.at(index);

  function grade(g: ReviewGrade) {
    if (!card || review.isPending) return;
    review.mutate(
      { cardId: card.id, grade: g },
      {
        onSuccess: (out) => {
          setGraded((n) => n + 1);
          setNextDue((prev) => (prev && prev < out.due_at ? prev : out.due_at));
          const requeue = g === "again" && cards.filter((c) => c.id === card.id).length === 1;
          if (requeue) setCards((cs) => [...cs, { ...card, kind: "review" }]);
          setIndex((i) => i + 1);
          setRevealed(false);
        },
      },
    );
  }

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (!card || event.metaKey || event.ctrlKey || event.altKey || isTypingTarget(event.target)) return;
      if (!revealed && (event.key === " " || event.key === "Enter")) {
        if (event.target instanceof HTMLButtonElement || event.target instanceof HTMLAnchorElement) return;
        event.preventDefault();
        setRevealed(true);
      } else if (revealed) {
        const match = GRADES.find((g) => g.key === event.key);
        if (match) {
          event.preventDefault();
          grade(match.grade);
        }
      }
    }
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("keydown", onKey);
    };
  });

  return (
    <div className="mx-auto max-w-2xl px-5 pt-8 pb-20">
      <h1 className="font-read text-3xl font-semibold [font-stretch:100%]">Review</h1>
      {card ? (
        <>
          <p className="mt-2 text-ink-soft">
            Card {index + 1} of {cards.length}. Recall the answer before you show it, then grade how it went.
          </p>
          <CardFace
            key={`${card.id}-${String(index)}`}
            card={card}
            revealed={revealed}
            onReveal={() => {
              setRevealed(true);
            }}
            onGrade={grade}
            busy={review.isPending}
            repeatsToday={cards.filter((c) => c.id === card.id).length === 1}
          />
          {review.isError && (
            <p role="alert" className="mt-4 text-carmine">
              That grade was not saved. Check that the app's server is running, then grade the card again.
            </p>
          )}
        </>
      ) : (
        <SessionEnd queue={queue} graded={graded} nextDue={nextDue} onRestart={onRestart} />
      )}
    </div>
  );
}

function CardFace({
  card,
  revealed,
  onReveal,
  onGrade,
  busy,
  repeatsToday,
}: {
  card: ReviewCard;
  revealed: boolean;
  onReveal: () => void;
  onGrade: (g: ReviewGrade) => void;
  busy: boolean;
  repeatsToday: boolean;
}) {
  return (
    <article aria-label="Flashcard" className="mt-6 rounded-sm border border-ink bg-paper">
      <div className="px-6 pt-6 pb-5">
        <p className="text-sm text-ink-soft">
          {card.kind === "new" ? "New card" : `Seen ${plural(card.reviews, "time")}`}, from{" "}
          <Link to={`/read/${card.section_ref}`} className="underline underline-offset-3 hover:text-ink">
            section {sectionNumber(card.section_ref)}
          </Link>
        </p>
        <h2 className="mt-3 font-read text-xl leading-snug font-semibold [font-stretch:100%]">
          {card.front}
        </h2>
      </div>
      {revealed ? (
        <div className="unfold border-t border-dashed border-ink-soft px-6 pt-5 pb-6" aria-live="polite">
          <Markdown className="prose-read text-base">{card.back}</Markdown>
          <fieldset className="mt-6">
            <legend className="text-sm font-medium">How well did you recall it?</legend>
            <div className="mt-2 grid grid-cols-2 gap-2 sm:grid-cols-4">
              {GRADES.map((g) => {
                const hint =
                  g.grade === "again" && repeatsToday
                    ? "Repeat at the end"
                    : `Next in ${interval(card.next_interval_days[g.grade])}`;
                return (
                  <button
                    key={g.grade}
                    type="button"
                    aria-label={`${g.label}, ${hint.toLowerCase()}`}
                    disabled={busy}
                    onClick={() => {
                      onGrade(g.grade);
                    }}
                    aria-keyshortcuts={g.key}
                    className="rounded-md border border-ink px-3 py-2 text-left hover:bg-paper-deep disabled:opacity-50"
                  >
                    <span className="block font-semibold">{g.label}</span>
                    <span className="block text-sm text-ink-soft">{hint}</span>
                  </button>
                );
              })}
            </div>
          </fieldset>
        </div>
      ) : (
        <div className="border-t border-dashed border-ink-soft px-6 py-5">
          <button
            type="button"
            onClick={onReveal}
            aria-keyshortcuts="Space"
            className="rounded-md bg-carmine px-4 py-2.5 font-semibold text-paper hover:bg-carmine-deep"
          >
            Show answer
          </button>
          <span className="ml-4 text-sm text-ink-soft">or press Space</span>
        </div>
      )}
    </article>
  );
}

function SessionEnd({
  queue,
  graded,
  nextDue,
  onRestart,
}: {
  queue: ReviewQueue;
  graded: number;
  nextDue: string | null;
  onRestart: () => void;
}) {
  const due = nextDue ?? queue.next_due_at;
  const lockedNew = queue.unlocked_new - queue.new_count;
  if (graded === 0 && queue.unlocked_new === 0 && queue.next_due_at === null) {
    return (
      <p className="mt-4 max-w-[60ch]">
        No cards yet. Each section's flashcards join your reviews when you mark the section as done.{" "}
        <Link to="/" className="underline underline-offset-3">
          Find a section on the chart
        </Link>
        .
      </p>
    );
  }
  return (
    <div className="mt-4 max-w-[60ch] space-y-3">
      <p>
        {graded > 0 ? `Done for now: you reviewed ${plural(graded, "card")}.` : "No cards due right now."}
        {due && ` The next card is due ${relativeTime(due)}.`}
      </p>
      {lockedNew > 0 && (
        <p className="text-ink-soft">
          {plural(lockedNew, "new card")} {lockedNew === 1 ? "waits" : "wait"} for tomorrow: you learn up to{" "}
          {queue.new_per_day} new cards a day, so each one gets proper spacing.
        </p>
      )}
      <div className="flex flex-wrap gap-5 pt-2">
        <button type="button" onClick={onRestart} className="underline underline-offset-4">
          Check for more cards
        </button>
        <Link to="/survey" className="underline underline-offset-4">
          See the survey report
        </Link>
      </div>
    </div>
  );
}
