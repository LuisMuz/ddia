"""The concept map: every glossary term placed by chapter, linked to its related terms, with mastery."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.api.schemas import ConceptChapter, ConceptEdge, ConceptGraph, ConceptNode
from app.config import Settings
from app.repositories import content as content_repo
from app.services.mastery import concept_mastery


def concept_graph(session: Session, settings: Settings) -> ConceptGraph:
    chapters: list[ConceptChapter] = []
    for part in content_repo.parts_with_modules(session):
        for module in part.modules:
            chapters.append(
                ConceptChapter(
                    id=module.id,
                    number=int(module.id.removeprefix("ch")),
                    title=module.title,
                    part_number=part.number,
                    part_title=part.title,
                    prerequisites=list(module.prerequisites),
                    available=module.content_status != "stub",
                )
            )

    position = {s.id: i for i, s in enumerate(content_repo.sections_in_course_order(session))}
    mastery = {m.slug: m for m in concept_mastery(session, settings)}
    terms = content_repo.all_terms(session)
    nodes = [
        ConceptNode(
            slug=t.slug,
            term=t.term,
            definition=t.definition,
            module_id=t.first_section.split(".", 1)[0],
            first_section=t.first_section,
            position=position.get(t.first_section, len(position)),
            score=mastery[t.slug].score if t.slug in mastery else None,
            observations=mastery[t.slug].observations if t.slug in mastery else 0,
        )
        for t in terms
    ]
    nodes.sort(key=lambda n: (n.position, n.term.casefold()))

    known = {t.slug for t in terms}
    pairs: set[tuple[str, str]] = set()
    for t in terms:
        for other in t.related:
            if other in known and other != t.slug:
                a, b = sorted((t.slug, other))
                pairs.add((a, b))
    edges = [ConceptEdge(source=a, target=b) for a, b in sorted(pairs)]
    return ConceptGraph(chapters=chapters, terms=nodes, edges=edges)
