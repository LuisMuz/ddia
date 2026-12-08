"""Export and import all learner state as one JSON document."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Session

from app.api.schemas import (
    ExportAnswer,
    ExportAttempt,
    ExportCardReview,
    ExportFile,
    ExportNote,
    ExportProgress,
    ImportResult,
)
from app.config import Settings
from app.errors import ProgressConflictError
from app.models import (
    LearnerCardReview,
    LearnerNote,
    LearnerQuizAnswer,
    LearnerQuizAttempt,
    LearnerSectionProgress,
    utcnow,
)
from app.repositories import learner as learner_repo


def export_state(session: Session, settings: Settings) -> ExportFile:
    user_id = settings.default_user_id
    progress = sorted(learner_repo.progress_map(session, user_id).values(), key=lambda p: p.section_id)
    notes = sorted(learner_repo.notes(session, user_id), key=lambda n: n.section_id)
    attempts = sorted(learner_repo.attempts(session, user_id), key=lambda a: (a.submitted_at, a.id))
    return ExportFile(
        exported_at=utcnow(),
        user_id=user_id,
        section_progress=[ExportProgress.model_validate(p) for p in progress],
        notes=[ExportNote.model_validate(n) for n in notes],
        quiz_attempts=[
            ExportAttempt(
                module_id=a.module_id,
                started_at=a.started_at,
                submitted_at=a.submitted_at,
                score=a.score,
                max_score=a.max_score,
                answers=[ExportAnswer.model_validate(ans) for ans in a.answers],
            )
            for a in attempts
        ],
        card_reviews=[ExportCardReview.model_validate(r) for r in learner_repo.card_reviews(session, user_id)],
    )


def _change_times(session: Session, user_id: int) -> list[datetime]:
    stamps: list[datetime] = []
    stamps += [p.updated_at for p in learner_repo.progress_map(session, user_id).values()]
    stamps += [n.updated_at for n in learner_repo.notes(session, user_id)]
    stamps += [a.submitted_at for a in learner_repo.attempts(session, user_id)]
    stamps += [r.reviewed_at for r in learner_repo.card_reviews(session, user_id)]
    return stamps


def import_state(session: Session, settings: Settings, data: ExportFile, force: bool) -> ImportResult:
    """Replace the learner's state with the file's contents, in one transaction.

    Refuses (ProgressConflictError) if the database holds changes newer than the export, unless `force`:
    importing an old backup must never silently discard newer progress.
    """
    user_id = settings.default_user_id
    if not force:
        newer = [t for t in _change_times(session, user_id) if t > data.exported_at]
        if newer:
            raise ProgressConflictError(
                f"{len(newer)} learner change(s) are newer than this export "
                f"({data.exported_at.isoformat()}); import with force=true to replace them",
            )
    replaced = learner_repo.has_any_data(session, user_id)
    learner_repo.delete_all(session, user_id)
    session.flush()
    for p in data.section_progress:
        session.add(LearnerSectionProgress(user_id=user_id, **p.model_dump()))
    for n in data.notes:
        session.add(LearnerNote(user_id=user_id, **n.model_dump()))
        learner_repo.reindex_note(session, user_id, n.section_id, n.body_md)
    for a in data.quiz_attempts:
        attempt = LearnerQuizAttempt(
            user_id=user_id,
            module_id=a.module_id,
            started_at=a.started_at,
            submitted_at=a.submitted_at,
            score=a.score,
            max_score=a.max_score,
            answers=[LearnerQuizAnswer(**ans.model_dump()) for ans in a.answers],
        )
        session.add(attempt)
    for r in data.card_reviews:
        session.add(LearnerCardReview(user_id=user_id, **r.model_dump()))
    session.commit()
    return ImportResult(
        section_progress=len(data.section_progress),
        notes=len(data.notes),
        quiz_attempts=len(data.quiz_attempts),
        card_reviews=len(data.card_reviews),
        replaced=replaced,
    )
