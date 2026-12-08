"""Spaced repetition: SM-2 scheduling over an append-only log of flashcard reviews.

The review log (learner_card_reviews) is the source of truth. A card's schedule (repetitions, ease, interval, due
date) is derived by replaying its reviews through `apply_review`, so it is deterministic, survives export and import
unchanged, and needs no second table to keep in sync.

SM-2 (Wozniak, 1987), with four buttons mapped to quality scores in ReviewSettings.quality:
- quality < 3 ("again"): a lapse. Repetitions restart and the next interval is the first interval; the ease is kept.
- otherwise: repetitions += 1; the interval is the first interval, then the second, then the previous interval
  times the ease (rounded, and always at least one day longer); then the ease changes by
  0.1 - (5 - q) * (0.08 + (5 - q) * 0.02), never below the floor.

New cards come from sections the learner has marked done, at most new_cards_per_day a day (UTC days).
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from typing import cast

from sqlalchemy.orm import Session

from app.api.schemas import ReviewCard, ReviewGrade, ReviewOut, ReviewQueue
from app.config import ReviewSettings, Settings
from app.errors import ContentNotFoundError
from app.models import ContentFlashcard, LearnerCardReview, utcnow
from app.repositories import content as content_repo
from app.repositories import learner as learner_repo

GRADES: tuple[ReviewGrade, ...] = ("again", "hard", "good", "easy")


@dataclass(frozen=True)
class CardState:
    card_id: str
    ease: float
    repetitions: int = 0
    interval_days: int = 0
    reviews: int = 0
    lapses: int = 0
    first_reviewed_at: datetime | None = None
    due_at: datetime | None = None


def new_state(card_id: str, cfg: ReviewSettings) -> CardState:
    return CardState(card_id=card_id, ease=cfg.initial_ease)


def apply_review(state: CardState, grade: ReviewGrade, at: datetime, cfg: ReviewSettings) -> CardState:
    q = cfg.quality[grade]
    if q < 3:
        repetitions, interval, ease, lapses = 0, cfg.first_interval_days, state.ease, state.lapses + 1
    else:
        repetitions = state.repetitions + 1
        if repetitions == 1:
            interval = cfg.first_interval_days
        elif repetitions == 2:
            interval = cfg.second_interval_days
        else:
            interval = max(state.interval_days + 1, round(state.interval_days * state.ease))
        ease = max(cfg.min_ease, state.ease + 0.1 - (5 - q) * (0.08 + (5 - q) * 0.02))
        lapses = state.lapses
    return replace(
        state,
        ease=round(ease, 4),
        repetitions=repetitions,
        interval_days=interval,
        reviews=state.reviews + 1,
        lapses=lapses,
        first_reviewed_at=state.first_reviewed_at or at,
        due_at=at + timedelta(days=interval),
    )


def replay(reviews: list[LearnerCardReview], cfg: ReviewSettings) -> dict[str, CardState]:
    """Fold the review log (oldest first) into the current state of every reviewed card."""
    states: dict[str, CardState] = {}
    for r in reviews:
        prev = states.get(r.card_id) or new_state(r.card_id, cfg)
        states[r.card_id] = apply_review(prev, cast(ReviewGrade, r.grade), r.reviewed_at, cfg)
    return states


def _due(state: CardState) -> datetime:
    """Due date of a reviewed card (every reviewed card has one)."""
    assert state.due_at is not None
    return state.due_at


def _day_start(now: datetime) -> datetime:
    return now.astimezone(UTC).replace(hour=0, minute=0, second=0, microsecond=0)


def _card_out(card: ContentFlashcard, state: CardState | None, now: datetime, cfg: ReviewSettings) -> ReviewCard:
    current = state or new_state(card.id, cfg)
    return ReviewCard(
        id=card.id,
        module_id=card.module_id,
        section_ref=card.section_ref,
        front=card.front,
        back=card.back,
        concepts=card.concepts,
        kind="review" if state else "new",
        due_at=state.due_at if state else None,
        interval_days=current.interval_days,
        reviews=current.reviews,
        next_interval_days={g: apply_review(current, g, now, cfg).interval_days for g in GRADES},
    )


def queue(session: Session, settings: Settings, now: datetime | None = None) -> ReviewQueue:
    cfg, user_id = settings.review, settings.default_user_id
    now = now or utcnow()
    today = _day_start(now)
    cards = content_repo.flashcards(session)
    log = learner_repo.card_reviews(session, user_id)
    states = replay(log, cfg)

    known = [c for c in cards if c.id in states]
    due = sorted((c for c in known if _due(states[c.id]) <= now), key=lambda c: _due(states[c.id]))
    done = {sid for sid, row in learner_repo.progress_map(session, user_id).items() if row.status == "done"}
    unlocked = [c for c in cards if c.id not in states and c.section_ref in done]
    introduced_today = sum(1 for s in states.values() if s.first_reviewed_at and s.first_reviewed_at >= today)
    new_allowed = max(0, cfg.new_cards_per_day - introduced_today)
    new = unlocked[:new_allowed]
    future = [_due(states[c.id]) for c in known if _due(states[c.id]) > now]

    chosen = (due + new)[: cfg.queue_limit]
    return ReviewQueue(
        cards=[_card_out(c, states.get(c.id), now, cfg) for c in chosen],
        due_count=len(due),
        new_count=len(new),
        unlocked_new=len(unlocked),
        reviewed_today=sum(1 for r in log if r.reviewed_at >= today),
        new_per_day=cfg.new_cards_per_day,
        next_due_at=None if due else min(future, default=None),
    )


def counts(session: Session, settings: Settings, now: datetime | None = None) -> tuple[int, int, int]:
    """(due, new available today, reviewed today), for the dashboard."""
    q = queue(session, settings, now)
    return q.due_count, q.new_count, q.reviewed_today


def record(
    session: Session, settings: Settings, card_id: str, grade: ReviewGrade, now: datetime | None = None
) -> ReviewOut:
    if content_repo.get_flashcard(session, card_id) is None:
        raise ContentNotFoundError("flashcard", card_id)
    now = now or utcnow()
    user_id = settings.default_user_id
    session.add(LearnerCardReview(user_id=user_id, card_id=card_id, reviewed_at=now, grade=grade))
    session.commit()
    state = replay(learner_repo.card_reviews(session, user_id, card_id), settings.review)[card_id]
    return ReviewOut(
        card_id=card_id,
        grade=grade,
        reviewed_at=now,
        repetitions=state.repetitions,
        ease=state.ease,
        interval_days=state.interval_days,
        due_at=_due(state),
    )
