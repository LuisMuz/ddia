from __future__ import annotations

from fastapi import APIRouter, status

from app.api.deps import SessionDep, SettingsDep
from app.api.schemas import ReviewIn, ReviewOut, ReviewQueue
from app.services import review as review_service

router = APIRouter(prefix="/api/review", tags=["review"])


@router.get("/due", response_model=ReviewQueue, operation_id="getReviewQueue")
def get_due(session: SessionDep, settings: SettingsDep) -> ReviewQueue:
    """Today's queue: due cards (most overdue first), then new cards from sections marked done."""
    return review_service.queue(session, settings)


@router.post(
    "/{card_id}",
    response_model=ReviewOut,
    status_code=status.HTTP_201_CREATED,
    operation_id="reviewCard",
)
def review_card(card_id: str, body: ReviewIn, session: SessionDep, settings: SettingsDep) -> ReviewOut:
    """Record a review and return the card's new SM-2 schedule."""
    return review_service.record(session, settings, card_id, body.grade)
