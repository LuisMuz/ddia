from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import SessionDep, SettingsDep
from app.api.schemas import CourseView, ModuleDetail, ProgressUpdate, SectionDetail, SectionLearnerState
from app.services import course as course_service
from app.services import progress as progress_service

router = APIRouter(prefix="/api", tags=["course"])


@router.get("/course", response_model=CourseView, operation_id="getCourse")
def get_course(session: SessionDep, settings: SettingsDep) -> CourseView:
    """Parts, modules and sections, with the learner's status merged in."""
    return course_service.course_view(session, settings)


@router.get("/modules/{module_id}", response_model=ModuleDetail, operation_id="getModule")
def get_module(module_id: str, session: SessionDep, settings: SettingsDep) -> ModuleDetail:
    return course_service.module_detail(session, settings, module_id)


@router.get("/sections/{section_id}", response_model=SectionDetail, operation_id="getSection")
def get_section(section_id: str, session: SessionDep, settings: SettingsDep) -> SectionDetail:
    return course_service.section_detail(session, settings, section_id)


@router.put(
    "/progress/sections/{section_id}",
    response_model=SectionLearnerState,
    operation_id="setSectionStatus",
    tags=["progress"],
)
def set_section_status(
    section_id: str, body: ProgressUpdate, session: SessionDep, settings: SettingsDep
) -> SectionLearnerState:
    """Set status: not_started, reading or done."""
    return progress_service.set_status(session, settings, section_id, body.status)


@router.post(
    "/progress/sections/{section_id}/visit",
    response_model=SectionLearnerState,
    operation_id="recordSectionVisit",
    tags=["progress"],
)
def record_visit(section_id: str, session: SessionDep, settings: SettingsDep) -> SectionLearnerState:
    """Remember the visit for "continue where you left off"; a first visit moves not_started to reading."""
    return progress_service.record_visit(session, settings, section_id)
