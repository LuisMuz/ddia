"""Section status changes and visits."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.api.schemas import ProgressStatus, SectionLearnerState
from app.config import Settings
from app.errors import ContentNotFoundError
from app.models import ContentSection, utcnow
from app.repositories import content as content_repo
from app.repositories import learner as learner_repo
from app.services.mastery import LearnerSnapshot


def _require_section(session: Session, section_id: str) -> ContentSection:
    section = content_repo.get_section(session, section_id)
    if section is None:
        raise ContentNotFoundError("section", section_id)
    return section


def _state(session: Session, settings: Settings, section: ContentSection) -> SectionLearnerState:
    return LearnerSnapshot.load(session, settings.default_user_id, settings.mastery).section_state(section)


def set_status(session: Session, settings: Settings, section_id: str, status: ProgressStatus) -> SectionLearnerState:
    """Set a section's status. Marking done records completed_at; leaving done clears it."""
    section = _require_section(session, section_id)
    row = learner_repo.get_or_create_progress(session, settings.default_user_id, section_id)
    now = utcnow()
    if status == "done" and row.status != "done":
        row.completed_at = now
    elif status != "done":
        row.completed_at = None
    if status != "not_started" and row.first_opened_at is None:
        row.first_opened_at = now
    row.status = status
    row.updated_at = now
    session.commit()
    return _state(session, settings, section)


def record_visit(session: Session, settings: Settings, section_id: str) -> SectionLearnerState:
    """The learner opened the section: remember it for "continue where you left off".

    A first visit moves not_started to reading; it never changes done.
    """
    section = _require_section(session, section_id)
    row = learner_repo.get_or_create_progress(session, settings.default_user_id, section_id)
    now = utcnow()
    row.last_visited_at = now
    if row.first_opened_at is None:
        row.first_opened_at = now
    if row.status == "not_started":
        row.status = "reading"
    row.updated_at = now
    session.commit()
    return _state(session, settings, section)
