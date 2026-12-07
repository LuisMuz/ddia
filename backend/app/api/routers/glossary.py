from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import SessionDep
from app.api.schemas import TermDetail, TermSummary
from app.services import glossary as glossary_service

router = APIRouter(prefix="/api", tags=["glossary"])


@router.get("/glossary", response_model=list[TermSummary], operation_id="listTerms")
def list_terms(
    session: SessionDep,
    module: Annotated[str | None, Query(description="Only terms introduced in or used by this module")] = None,
    q: Annotated[str | None, Query(description="Filter by term, alias or definition text")] = None,
) -> list[TermSummary]:
    return glossary_service.list_terms(session, module, q)


@router.get("/terms/{slug}", response_model=TermDetail, operation_id="getTerm")
def get_term(slug: str, session: SessionDep) -> TermDetail:
    return glossary_service.term_detail(session, slug)
