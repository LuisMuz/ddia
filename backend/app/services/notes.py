"""The learner's markdown notes per section. Notes are indexed for search (fts_notes)."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.api.schemas import NoteOut
from app.config import Settings
from app.errors import ContentNotFoundError
from app.models import LearnerNote, utcnow
from app.repositories import content as content_repo
from app.repositories import learner as learner_repo


def _require_section(session: Session, section_id: str) -> None:
    if content_repo.get_section(session, section_id) is None:
        raise ContentNotFoundError("section", section_id)


def _out(section_id: str, note: LearnerNote | None) -> NoteOut:
    if note is None:
        return NoteOut(section_id=section_id, body_md="", created_at=None, updated_at=None)
    return NoteOut(section_id=section_id, body_md=note.body_md, created_at=note.created_at, updated_at=note.updated_at)


def get_note(session: Session, settings: Settings, section_id: str) -> NoteOut:
    _require_section(session, section_id)
    return _out(section_id, learner_repo.get_note(session, settings.default_user_id, section_id))


def save_note(session: Session, settings: Settings, section_id: str, body_md: str) -> NoteOut:
    """Create, replace or (with an empty body) delete the note."""
    _require_section(session, section_id)
    user_id = settings.default_user_id
    note = learner_repo.get_note(session, user_id, section_id)
    if not body_md.strip():
        if note is not None:
            session.delete(note)
        learner_repo.reindex_note(session, user_id, section_id, None)
        session.commit()
        return _out(section_id, None)
    now = utcnow()
    if note is None:
        note = LearnerNote(user_id=user_id, section_id=section_id, body_md=body_md, created_at=now, updated_at=now)
        session.add(note)
    else:
        note.body_md = body_md
        note.updated_at = now
    learner_repo.reindex_note(session, user_id, section_id, body_md)
    session.commit()
    return _out(section_id, note)
