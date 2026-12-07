from __future__ import annotations

from fastapi import APIRouter, status

from app.api.deps import SessionDep, SettingsDep
from app.api.schemas import AttemptIn, AttemptOut, QuizOut
from app.services import quiz as quiz_service

router = APIRouter(prefix="/api/quiz", tags=["quiz"])


@router.get("/{module_id}", response_model=QuizOut, operation_id="getQuiz")
def get_quiz(module_id: str, session: SessionDep) -> QuizOut:
    return quiz_service.get_quiz(session, module_id)


@router.post(
    "/{module_id}/attempts",
    response_model=AttemptOut,
    status_code=status.HTTP_201_CREATED,
    operation_id="submitQuizAttempt",
)
def submit_attempt(module_id: str, body: AttemptIn, session: SessionDep, settings: SettingsDep) -> AttemptOut:
    """Grade and store an attempt. Self-graded questions need self_grade."""
    return quiz_service.submit_attempt(session, settings, module_id, body)


@router.get("/{module_id}/attempts", response_model=list[AttemptOut], operation_id="listQuizAttempts")
def list_attempts(module_id: str, session: SessionDep, settings: SettingsDep) -> list[AttemptOut]:
    """Attempt history, newest first."""
    return quiz_service.list_attempts(session, settings, module_id)
