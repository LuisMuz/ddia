"""Glossary list and term pages with backlinks."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.api.schemas import TermAppearance, TermCard, TermDetail, TermSummary
from app.errors import ContentNotFoundError, UnknownTermError
from app.models import ContentTerm
from app.repositories import content as content_repo


def _module_of(section_id: str) -> str:
    return section_id.split(".", 1)[0]


def _summary(t: ContentTerm) -> TermSummary:
    return TermSummary(
        slug=t.slug,
        term=t.term,
        aliases=list(t.aliases),
        definition=t.definition,
        first_section=t.first_section,
        module_id=_module_of(t.first_section),
    )


def list_terms(session: Session, module_id: str | None = None, query: str | None = None) -> list[TermSummary]:
    """A-Z glossary. `module_id` keeps terms introduced in or used by that module; `query` matches
    the term, its aliases or its definition (case-insensitive substring)."""
    terms = content_repo.all_terms(session)
    if module_id:
        if content_repo.get_module(session, module_id) is None:
            raise ContentNotFoundError("module", module_id)
        used = content_repo.module_ids_for_terms(session)
        terms = [t for t in terms if _module_of(t.first_section) == module_id or module_id in used.get(t.slug, set())]
    if query and query.strip():
        q = query.strip().casefold()
        terms = [
            t
            for t in terms
            if q in t.term.casefold() or any(q in a.casefold() for a in t.aliases) or q in t.definition.casefold()
        ]
    return [_summary(t) for t in terms]


def term_detail(session: Session, slug: str) -> TermDetail:
    term = content_repo.get_term(session, slug)
    if term is None:
        raise UnknownTermError(slug)
    related = sorted(content_repo.terms_by_slug(session, list(term.related)), key=lambda t: t.term.casefold())
    appearances = [
        TermAppearance(
            id=s.id,
            title=s.title,
            module_id=s.module_id,
            module_title=s.module.title,
            relation=rel,
        )
        for s, rel in content_repo.term_appearances(session, slug)
    ]
    question_count = sum(slug in q.concepts for q in content_repo.questions(session))
    return TermDetail(
        **_summary(term).model_dump(),
        long_explanation_md=term.long_explanation_md,
        related=[TermCard(slug=t.slug, term=t.term, aliases=list(t.aliases), definition=t.definition) for t in related],
        appears_in=appearances,
        question_count=question_count,
    )
