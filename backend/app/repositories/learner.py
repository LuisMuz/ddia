"""Queries and writes for the learner_* tables and the notes search index. Every function is scoped to a user."""

from __future__ import annotations

from sqlalchemy import delete, select, text
from sqlalchemy.orm import Session, selectinload

from app.models import (
    FTS_NOTES,
    LearnerCardReview,
    LearnerNote,
    LearnerQuizAnswer,
    LearnerQuizAttempt,
    LearnerSectionProgress,
)

# --------------------------------------------------------------------------- section progress


def progress_map(session: Session, user_id: int) -> dict[str, LearnerSectionProgress]:
    rows = session.scalars(select(LearnerSectionProgress).where(LearnerSectionProgress.user_id == user_id))
    return {r.section_id: r for r in rows}


def get_progress(session: Session, user_id: int, section_id: str) -> LearnerSectionProgress | None:
    return session.get(LearnerSectionProgress, (user_id, section_id))


def get_or_create_progress(session: Session, user_id: int, section_id: str) -> LearnerSectionProgress:
    row = get_progress(session, user_id, section_id)
    if row is None:
        row = LearnerSectionProgress(user_id=user_id, section_id=section_id, status="not_started")
        session.add(row)
    return row


# --------------------------------------------------------------------------- notes


def get_note(session: Session, user_id: int, section_id: str) -> LearnerNote | None:
    return session.get(LearnerNote, (user_id, section_id))


def notes(session: Session, user_id: int) -> list[LearnerNote]:
    return list(session.scalars(select(LearnerNote).where(LearnerNote.user_id == user_id)))


def note_section_ids(session: Session, user_id: int) -> set[str]:
    stmt = select(LearnerNote.section_id).where(LearnerNote.user_id == user_id, LearnerNote.body_md != "")
    return set(session.scalars(stmt))


def reindex_note(session: Session, user_id: int, section_id: str, body_md: str | None) -> None:
    """Keep fts_notes in step with learner_notes for one note (None or empty body removes it)."""
    session.execute(
        text(f"DELETE FROM {FTS_NOTES} WHERE user_id = :u AND section_id = :s"), {"u": user_id, "s": section_id}
    )
    if body_md:
        session.execute(
            text(f"INSERT INTO {FTS_NOTES} (user_id, section_id, body) VALUES (:u, :s, :b)"),
            {"u": user_id, "s": section_id, "b": body_md},
        )


# --------------------------------------------------------------------------- quiz attempts


def attempts(session: Session, user_id: int, module_id: str | None = None) -> list[LearnerQuizAttempt]:
    """Newest first, with answers loaded."""
    stmt = (
        select(LearnerQuizAttempt)
        .options(selectinload(LearnerQuizAttempt.answers))
        .where(LearnerQuizAttempt.user_id == user_id)
        .order_by(LearnerQuizAttempt.submitted_at.desc(), LearnerQuizAttempt.id.desc())
    )
    if module_id is not None:
        stmt = stmt.where(LearnerQuizAttempt.module_id == module_id)
    return list(session.scalars(stmt))


def latest_points_by_question(session: Session, user_id: int) -> dict[str, float]:
    """For each question, the points from the most recent attempt that answered it."""
    latest: dict[str, float] = {}
    for attempt in attempts(session, user_id):  # newest first: first seen wins
        for answer in attempt.answers:
            latest.setdefault(answer.question_id, answer.points)
    return latest


# --------------------------------------------------------------------------- flashcard reviews


def card_reviews(session: Session, user_id: int, card_id: str | None = None) -> list[LearnerCardReview]:
    """Oldest first, the order in which the SM-2 schedule is replayed."""
    stmt = (
        select(LearnerCardReview)
        .where(LearnerCardReview.user_id == user_id)
        .order_by(LearnerCardReview.reviewed_at, LearnerCardReview.id)
    )
    if card_id is not None:
        stmt = stmt.where(LearnerCardReview.card_id == card_id)
    return list(session.scalars(stmt))


# --------------------------------------------------------------------------- whole-user operations


def delete_all(session: Session, user_id: int) -> None:
    """Remove every learner row for the user (used by import in replace mode)."""
    attempt_ids = select(LearnerQuizAttempt.id).where(LearnerQuizAttempt.user_id == user_id)
    session.execute(delete(LearnerQuizAnswer).where(LearnerQuizAnswer.attempt_id.in_(attempt_ids)))
    session.execute(delete(LearnerQuizAttempt).where(LearnerQuizAttempt.user_id == user_id))
    session.execute(delete(LearnerNote).where(LearnerNote.user_id == user_id))
    session.execute(delete(LearnerCardReview).where(LearnerCardReview.user_id == user_id))
    session.execute(delete(LearnerSectionProgress).where(LearnerSectionProgress.user_id == user_id))
    session.execute(text(f"DELETE FROM {FTS_NOTES} WHERE user_id = :u"), {"u": user_id})


def has_any_data(session: Session, user_id: int) -> bool:
    for model in (LearnerSectionProgress, LearnerNote, LearnerQuizAttempt, LearnerCardReview):
        if session.scalar(select(model).where(model.user_id == user_id).limit(1)) is not None:
            return True
    return False
