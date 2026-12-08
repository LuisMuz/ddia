from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import SessionDep, SettingsDep
from app.api.schemas import ConceptGraph
from app.services import concepts as concepts_service

router = APIRouter(prefix="/api", tags=["concepts"])


@router.get("/concepts", response_model=ConceptGraph, operation_id="getConceptGraph")
def get_concept_graph(session: SessionDep, settings: SettingsDep) -> ConceptGraph:
    return concepts_service.concept_graph(session, settings)
