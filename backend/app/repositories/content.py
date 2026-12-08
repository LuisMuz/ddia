"""Read-only queries over the content_* tables."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models import (
    ContentFlashcard,
    ContentMeta,
    ContentModule,
    ContentPart,
    ContentQuestion,
    ContentResource,
    ContentSection,
    ContentSectionTerm,
    ContentTerm,
)


def course_meta(session: Session) -> dict[str, Any] | None:
    row = session.get(ContentMeta, "course")
    return dict(row.value) if row is not None else None


def parts_with_modules(session: Session) -> list[ContentPart]:
    stmt = (
        select(ContentPart)
        .options(selectinload(ContentPart.modules).selectinload(ContentModule.sections))
        .order_by(ContentPart.number)
    )
    return list(session.scalars(stmt))


def get_module(session: Session, module_id: str) -> ContentModule | None:
    stmt = select(ContentModule).options(selectinload(ContentModule.sections)).where(ContentModule.id == module_id)
    return session.scalars(stmt).first()


def get_section(session: Session, section_id: str) -> ContentSection | None:
    return session.get(ContentSection, section_id)


def sections_in_course_order(session: Session) -> list[ContentSection]:
    stmt = (
        select(ContentSection)
        .join(ContentModule)
        .options(selectinload(ContentSection.module))
        .order_by(ContentModule.order, ContentSection.order)
    )
    return list(session.scalars(stmt))


def section_terms(session: Session, section_id: str) -> list[tuple[ContentTerm, str]]:
    stmt = (
        select(ContentTerm, ContentSectionTerm.relation)
        .join(ContentSectionTerm, ContentSectionTerm.term_slug == ContentTerm.slug)
        .where(ContentSectionTerm.section_id == section_id)
        .order_by(ContentTerm.term)
    )
    return [(t, rel) for t, rel in session.execute(stmt).all()]


def listed_terms_by_section(session: Session) -> dict[str, set[str]]:
    out: dict[str, set[str]] = defaultdict(set)
    stmt = select(ContentSectionTerm.section_id, ContentSectionTerm.term_slug).where(
        ContentSectionTerm.relation == "listed"
    )
    for section_id, slug in session.execute(stmt).all():
        out[section_id].add(slug)
    return out


def all_terms(session: Session) -> list[ContentTerm]:
    return list(session.scalars(select(ContentTerm).order_by(func.lower(ContentTerm.term))))


def get_term(session: Session, slug: str) -> ContentTerm | None:
    return session.get(ContentTerm, slug)


def terms_by_slug(session: Session, slugs: list[str]) -> list[ContentTerm]:
    if not slugs:
        return []
    return list(session.scalars(select(ContentTerm).where(ContentTerm.slug.in_(slugs))))


def term_appearances(session: Session, slug: str) -> list[tuple[ContentSection, str]]:
    stmt = (
        select(ContentSection, ContentSectionTerm.relation)
        .join(ContentSectionTerm, ContentSectionTerm.section_id == ContentSection.id)
        .join(ContentModule)
        .options(selectinload(ContentSection.module))
        .where(ContentSectionTerm.term_slug == slug)
        .order_by(ContentModule.order, ContentSection.order)
    )
    return [(s, rel) for s, rel in session.execute(stmt).all()]


def module_ids_for_terms(session: Session) -> dict[str, set[str]]:
    """Term slug -> modules whose sections list or link it."""
    out: dict[str, set[str]] = defaultdict(set)
    stmt = select(ContentSectionTerm.term_slug, ContentSection.module_id).join(
        ContentSection, ContentSection.id == ContentSectionTerm.section_id
    )
    for slug, module_id in session.execute(stmt).all():
        out[slug].add(module_id)
    return out


def questions(session: Session, module_id: str | None = None) -> list[ContentQuestion]:
    stmt = select(ContentQuestion).order_by(ContentQuestion.module_id, ContentQuestion.position)
    if module_id is not None:
        stmt = stmt.where(ContentQuestion.module_id == module_id)
    return list(session.scalars(stmt))


def flashcards(session: Session) -> list[ContentFlashcard]:
    """Every card in course order (module IDs sort in course order: ch01 ... ch12)."""
    stmt = select(ContentFlashcard).order_by(ContentFlashcard.module_id, ContentFlashcard.position)
    return list(session.scalars(stmt))


def get_flashcard(session: Session, card_id: str) -> ContentFlashcard | None:
    return session.get(ContentFlashcard, card_id)


def count_by_module(session: Session, model: type[ContentQuestion] | type[ContentFlashcard], module_id: str) -> int:
    stmt = select(func.count()).select_from(model).where(model.module_id == module_id)
    return int(session.scalar(stmt) or 0)


def resources(session: Session, module_id: str) -> list[ContentResource]:
    stmt = select(ContentResource).where(ContentResource.module_id == module_id).order_by(ContentResource.position)
    return list(session.scalars(stmt))


def section_ids(session: Session) -> set[str]:
    return set(session.scalars(select(ContentSection.id)))
