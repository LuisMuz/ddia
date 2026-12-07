"""Course map, module detail and section detail, with learner state merged in."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.api.schemas import (
    CourseView,
    ModuleDetail,
    ModuleSummary,
    PartSummary,
    ResourceOut,
    SectionDetail,
    SectionLearnerState,
    SectionRef,
    SectionSummary,
    TermCard,
)
from app.config import Settings
from app.errors import ContentNotFoundError
from app.models import ContentFlashcard, ContentModule, ContentQuestion, ContentSection, ContentTerm
from app.repositories import content as content_repo
from app.services.mastery import LearnerSnapshot, stats


def section_ref(section: ContentSection) -> SectionRef:
    return SectionRef(
        id=section.id, title=section.title, module_id=section.module_id, module_title=section.module.title
    )


def _module_summary(module: ContentModule, snap: LearnerSnapshot) -> tuple[ModuleSummary, list[SectionLearnerState]]:
    states = [snap.section_state(s) for s in module.sections]
    sections = [
        SectionSummary(
            id=s.id,
            order=s.order,
            title=s.title,
            book_pages=(s.book_start, s.book_end),
            estimated_minutes=s.estimated_minutes,
            available=s.body_md is not None,
            learner=state,
        )
        for s, state in zip(module.sections, states, strict=True)
    ]
    summary = ModuleSummary(
        id=module.id,
        part=module.part_number,
        order=module.order,
        title=module.title,
        slug=module.slug,
        book_pages=(module.book_start, module.book_end),
        content_status=module.content_status,
        summary=module.summary,
        prerequisites=list(module.prerequisites),
        sections=sections,
        progress=snap.module_progress(module, states),
    )
    return summary, states


def course_view(session: Session, settings: Settings) -> CourseView:
    meta = content_repo.course_meta(session)
    if meta is None:
        raise ContentNotFoundError("course", "course.json (run `make content-sync`)")
    snap = LearnerSnapshot.load(session, settings.default_user_id, settings.mastery)
    parts: list[PartSummary] = []
    all_states: list[SectionLearnerState] = []
    all_available = 0
    for part in content_repo.parts_with_modules(session):
        modules, part_states, part_available = [], [], 0
        for module in part.modules:
            summary, states = _module_summary(module, snap)
            modules.append(summary)
            part_states += states
            part_available += summary.progress.sections_available
        intro = (part.intro_start, part.intro_end) if part.intro_start and part.intro_end else None
        parts.append(
            PartSummary(
                number=part.number,
                title=part.title,
                intro_pages=intro,
                modules=modules,
                progress=stats(part_states, part_available),
            )
        )
        all_states += part_states
        all_available += part_available
    return CourseView(
        title=meta["title"],
        author=meta["author"],
        edition=meta["edition"],
        page_numbers=meta["page_numbers"],
        parts=parts,
        progress=stats(all_states, all_available),
    )


def module_detail(session: Session, settings: Settings, module_id: str) -> ModuleDetail:
    module = content_repo.get_module(session, module_id)
    if module is None:
        raise ContentNotFoundError("module", module_id)
    snap = LearnerSnapshot.load(session, settings.default_user_id, settings.mastery)
    summary, _ = _module_summary(module, snap)
    return ModuleDetail(
        **summary.model_dump(),
        learning_objectives=list(module.learning_objectives),
        exercises_md=module.exercises_md,
        resources=[ResourceOut.model_validate(r) for r in content_repo.resources(session, module_id)],
        question_count=content_repo.count_by_module(session, ContentQuestion, module_id),
        flashcard_count=content_repo.count_by_module(session, ContentFlashcard, module_id),
    )


def _in_reading_order(terms: list[tuple[ContentTerm, str]], body_md: str | None) -> list[tuple[ContentTerm, str]]:
    """Terms in the order the section first links them; unlinked ones keep their alphabetical order at the end."""
    body = body_md or ""

    def first_use(item: tuple[ContentTerm, str]) -> int:
        at = body.find(f"[[{item[0].slug}")
        return at if at >= 0 else len(body) + 1

    return sorted(terms, key=first_use)


def section_detail(session: Session, settings: Settings, section_id: str) -> SectionDetail:
    ordered = content_repo.sections_in_course_order(session)
    index = next((i for i, s in enumerate(ordered) if s.id == section_id), None)
    if index is None:
        raise ContentNotFoundError("section", section_id)
    section = ordered[index]
    snap = LearnerSnapshot.load(session, settings.default_user_id, settings.mastery)
    terms = [
        TermCard(slug=t.slug, term=t.term, aliases=list(t.aliases), definition=t.definition)
        for t, _rel in _in_reading_order(content_repo.section_terms(session, section_id), section.body_md)
    ]
    return SectionDetail(
        id=section.id,
        module_id=section.module_id,
        module_title=section.module.title,
        order=section.order,
        title=section.title,
        book_pages=(section.book_start, section.book_end),
        estimated_minutes=section.estimated_minutes,
        covers=list(section.covers),
        key_takeaways=list(section.key_takeaways),
        body_md=section.body_md,
        terms=terms,
        prev=section_ref(ordered[index - 1]) if index > 0 else None,
        next=section_ref(ordered[index + 1]) if index + 1 < len(ordered) else None,
        learner=snap.section_state(section),
    )
