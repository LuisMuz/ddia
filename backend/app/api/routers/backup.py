from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import SessionDep, SettingsDep
from app.api.schemas import ExportFile, ImportResult
from app.services import backup as backup_service

router = APIRouter(prefix="/api", tags=["backup"])


@router.get("/export", response_model=ExportFile, operation_id="exportLearnerState")
def export_state(session: SessionDep, settings: SettingsDep) -> ExportFile:
    """All learner state (progress, notes, quiz attempts) as one JSON document."""
    return backup_service.export_state(session, settings)


@router.post("/import", response_model=ImportResult, operation_id="importLearnerState")
def import_state(
    body: ExportFile,
    session: SessionDep,
    settings: SettingsDep,
    force: Annotated[bool, Query(description="Replace even if the database has newer changes")] = False,
) -> ImportResult:
    """Replace all learner state with an export. Refuses with 409 if that would discard newer changes."""
    return backup_service.import_state(session, settings, body, force)
