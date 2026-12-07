from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import SessionDep, SettingsDep
from app.api.schemas import SearchKind, SearchResults
from app.services import search as search_service

router = APIRouter(prefix="/api", tags=["search"])


@router.get("/search", response_model=SearchResults, operation_id="search")
def search(
    session: SessionDep,
    settings: SettingsDep,
    q: Annotated[str, Query(min_length=1, max_length=200)],
    type: Annotated[SearchKind | None, Query(description="Restrict to one kind of result")] = None,
    limit: Annotated[int | None, Query(ge=1, le=100)] = None,
) -> SearchResults:
    """Full-text search over sections, glossary terms, quiz questions and your notes."""
    return search_service.search(session, settings, q, type, limit or settings.limits.search_default)
