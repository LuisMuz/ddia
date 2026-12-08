from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query, status

from app.api.deps import SessionDep, SettingsDep
from app.api.schemas import AttemptIn, AttemptOut, PracticeMode, PracticeSet
from app.services import practice as practice_service

router = APIRouter(prefix="/api/practice", tags=["practice"])


@router.get("/{mode}", response_model=PracticeSet, operation_id="getPracticeSet")
def get_practice_set(
    mode: PracticeMode,
    session: SessionDep,
    settings: SettingsDep,
    modules: Annotated[
        list[str] | None,
        Query(description="Chapters to draw from (ignored by the exam). Default: chapters with a section done."),
    ] = None,
    count: Annotated[int | None, Query(ge=1, le=40, description="Number of questions (mixed and drill)")] = None,
    seed: Annotated[int | None, Query(ge=0, description="Repeat a set by passing its seed back")] = None,
) -> PracticeSet:
    """A cross-chapter set. Weak and unpractised concepts are drawn first, one chapter at a time."""
    return practice_service.practice_set(session, settings, mode, modules, count, seed)


@router.post(
    "/{mode}/attempts",
    response_model=AttemptOut,
    status_code=status.HTTP_201_CREATED,
    operation_id="submitPracticeAttempt",
)
def submit_practice_attempt(
    mode: PracticeMode, body: AttemptIn, session: SessionDep, settings: SettingsDep
) -> AttemptOut:
    return practice_service.submit(session, settings, mode, body)


@router.get("/{mode}/attempts", response_model=list[AttemptOut], operation_id="listPracticeAttempts")
def list_practice_attempts(mode: PracticeMode, session: SessionDep, settings: SettingsDep) -> list[AttemptOut]:
    """Attempt history for one mode, newest first."""
    return practice_service.attempts(session, settings, mode)
