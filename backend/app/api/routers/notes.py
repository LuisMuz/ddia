from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import SessionDep, SettingsDep
from app.api.schemas import NoteIn, NoteOut
from app.services import notes as notes_service

router = APIRouter(prefix="/api/notes", tags=["notes"])


@router.get("/{section_id}", response_model=NoteOut, operation_id="getNote")
def get_note(section_id: str, session: SessionDep, settings: SettingsDep) -> NoteOut:
    return notes_service.get_note(session, settings, section_id)


@router.put("/{section_id}", response_model=NoteOut, operation_id="saveNote")
def save_note(section_id: str, body: NoteIn, session: SessionDep, settings: SettingsDep) -> NoteOut:
    """Save the note; an empty body deletes it."""
    return notes_service.save_note(session, settings, section_id, body.body_md)
