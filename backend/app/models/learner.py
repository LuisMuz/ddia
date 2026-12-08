"""Learner tables: read-write state owned by the learner. Content sync never touches these.

Every table carries `user_id` (default 1) so more users can be added later without a data migration.
Content is referenced by stable ID strings, never by foreign key (see content/id-migrations.json).
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, CheckConstraint, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, UTCDateTime, utcnow

DEFAULT_USER_ID = 1


class LearnerSectionProgress(Base):
    __tablename__ = "learner_section_progress"
    __table_args__ = (CheckConstraint("status IN ('not_started', 'reading', 'done')", name="progress_status"),)

    user_id: Mapped[int] = mapped_column(Integer, primary_key=True, default=DEFAULT_USER_ID)
    section_id: Mapped[str] = mapped_column(String(16), primary_key=True)
    status: Mapped[str] = mapped_column(String(16), default="not_started")
    first_opened_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    last_visited_at: Mapped[datetime | None] = mapped_column(UTCDateTime, index=True)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow)


class LearnerQuizAttempt(Base):
    __tablename__ = "learner_quiz_attempts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, default=DEFAULT_USER_ID, index=True)
    module_id: Mapped[str] = mapped_column(String(8), index=True)
    started_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    submitted_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    score: Mapped[float] = mapped_column(Float)
    max_score: Mapped[float] = mapped_column(Float)

    answers: Mapped[list[LearnerQuizAnswer]] = relationship(
        back_populates="attempt", cascade="all, delete-orphan", order_by="LearnerQuizAnswer.id"
    )


class LearnerQuizAnswer(Base):
    __tablename__ = "learner_quiz_answers"
    __table_args__ = (
        CheckConstraint("self_grade IS NULL OR self_grade IN ('correct', 'partial', 'wrong')", name="self_grade"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    attempt_id: Mapped[int] = mapped_column(ForeignKey("learner_quiz_attempts.id", ondelete="CASCADE"), index=True)
    question_id: Mapped[str] = mapped_column(String(16), index=True)
    # What the learner chose: int, list[int], bool, or free text.
    response: Mapped[Any] = mapped_column(JSON)
    # Only for self-graded questions (short_answer, open scenario).
    self_grade: Mapped[str | None] = mapped_column(String(8))
    points: Mapped[float] = mapped_column(Float)

    attempt: Mapped[LearnerQuizAttempt] = relationship(back_populates="answers")


class LearnerNote(Base):
    __tablename__ = "learner_notes"

    user_id: Mapped[int] = mapped_column(Integer, primary_key=True, default=DEFAULT_USER_ID)
    section_id: Mapped[str] = mapped_column(String(16), primary_key=True)
    body_md: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow)


class LearnerCardReview(Base):
    """One flashcard review. Append-only: each card's SM-2 schedule is derived by replaying its reviews."""

    __tablename__ = "learner_card_reviews"
    __table_args__ = (CheckConstraint("grade IN ('again', 'hard', 'good', 'easy')", name="card_grade"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, default=DEFAULT_USER_ID, index=True)
    card_id: Mapped[str] = mapped_column(String(16), index=True)
    reviewed_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    grade: Mapped[str] = mapped_column(String(8))


# Columns that hold content IDs, by ID kind. Used to apply content/id-migrations.json to learner rows.
LEARNER_ID_COLUMNS: dict[str, list[tuple[type[Base], str]]] = {
    "section": [(LearnerSectionProgress, "section_id"), (LearnerNote, "section_id")],
    "module": [(LearnerQuizAttempt, "module_id")],
    "question": [(LearnerQuizAnswer, "question_id")],
    "flashcard": [(LearnerCardReview, "card_id")],
}
