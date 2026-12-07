"""Content sync: validated content/ files -> content_* tables, in one transaction.

Guarantees (spec §3, §10):
- Refuses to run if validation reports any error.
- Idempotent: running it twice changes nothing the second time.
- Never deletes or edits learner rows, except renaming content IDs listed in content/id-migrations.json.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any, cast

from sqlalchemy import CursorResult, Table, select, text, tuple_, update
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from app.content import markdown as md
from app.content.issues import Report
from app.content.loader import ContentBundle
from app.errors import ContentValidationError
from app.models import (
    FTS_CONTENT,
    LEARNER_ID_COLUMNS,
    Base,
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

log = logging.getLogger(__name__)


@dataclass
class TableResult:
    inserted: int = 0
    updated: int = 0
    deleted: int = 0


@dataclass
class SyncResult:
    tables: dict[str, TableResult] = field(default_factory=dict)
    learner_ids_renamed: int = 0
    learner_ids_skipped: int = 0
    search_documents: int = 0

    def summary(self) -> str:
        parts = [f"{name}: +{r.inserted} ~{r.updated} -{r.deleted}" for name, r in self.tables.items()]
        parts.append(f"search docs: {self.search_documents}")
        parts.append(f"learner ids renamed: {self.learner_ids_renamed} (skipped {self.learner_ids_skipped})")
        return "; ".join(parts)


def _table(model: type[Base]) -> Table:
    return cast(Table, model.__table__)


def _pk_names(model: type[Base]) -> list[str]:
    return [c.name for c in _table(model).primary_key]


def _upsert(session: Session, model: type[Base], rows: Sequence[dict[str, Any]]) -> TableResult:
    """Insert or update `rows`, then delete rows of `model` whose primary key is not in `rows`."""
    table = _table(model)
    pk = _pk_names(model)
    pk_cols = [table.c[name] for name in pk]
    existing = {tuple(r) for r in session.execute(select(*pk_cols)).all()}
    incoming = {tuple(row[name] for name in pk) for row in rows}
    result = TableResult(inserted=len(incoming - existing), updated=len(incoming & existing))
    for row in rows:
        stmt = sqlite_insert(table).values(**row)
        non_pk = {name: stmt.excluded[name] for name in row if name not in pk}
        stmt = stmt.on_conflict_do_update(index_elements=pk, set_=non_pk) if non_pk else stmt.on_conflict_do_nothing()
        session.execute(stmt)
    stale = existing - incoming
    if stale:
        session.execute(table.delete().where(tuple_(*pk_cols).in_(list(stale))))
    result.deleted = len(stale)
    return result


def _rows(bundle: ContentBundle) -> dict[type[Base], list[dict[str, Any]]]:
    assert bundle.course is not None
    parts = [
        {
            "number": p.number,
            "title": p.title,
            "intro_start": p.intro_pages[0] if p.intro_pages else None,
            "intro_end": p.intro_pages[1] if p.intro_pages else None,
        }
        for p in bundle.course.parts
    ]
    modules, sections, section_terms, questions, flashcards, resources = [], [], [], [], [], []
    for lm in bundle.modules.values():
        m = lm.module
        modules.append(
            {
                "id": m.id,
                "part_number": m.part,
                "order": m.order,
                "title": m.title,
                "slug": m.slug,
                "book_start": m.book_pages[0],
                "book_end": m.book_pages[1],
                "content_status": m.content_status,
                "summary": m.summary,
                "learning_objectives": list(m.learning_objectives),
                "prerequisites": list(m.prerequisites),
                "exercises_md": lm.exercises_md,
                "resources_todo": [t.model_dump(mode="json") for t in lm.resources.resources_todo]
                if lm.resources
                else [],
            }
        )
        for order, s in enumerate(m.sections, start=1):
            body = lm.section_bodies.get(s.id)
            sections.append(
                {
                    "id": s.id,
                    "module_id": m.id,
                    "order": order,
                    "title": s.title,
                    "book_start": s.book_pages[0],
                    "book_end": s.book_pages[1],
                    "file": s.file,
                    "estimated_minutes": s.estimated_minutes,
                    "covers": list(s.covers),
                    "key_takeaways": list(s.key_takeaways),
                    "body_md": body,
                }
            )
            relations = dict.fromkeys(s.terms, "listed")
            for slug in md.term_links(body or ""):
                relations.setdefault(slug, "linked")
            section_terms += [{"section_id": s.id, "term_slug": t, "relation": r} for t, r in relations.items()]
        for pos, q in enumerate(lm.quiz or [], start=1):
            questions.append(
                {
                    "id": q.id,
                    "module_id": m.id,
                    "position": pos,
                    "type": q.type,
                    "prompt": q.prompt,
                    "options": list(q.options) if q.options is not None else None,
                    "answer": q.answer,
                    "explanation": q.explanation,
                    "section_ref": q.section_ref,
                    "concepts": list(q.concepts),
                    "difficulty": q.difficulty,
                }
            )
        for pos, c in enumerate(lm.flashcards or [], start=1):
            flashcards.append(
                {
                    "id": c.id,
                    "module_id": m.id,
                    "position": pos,
                    "front": c.front,
                    "back": c.back,
                    "concepts": list(c.concepts),
                    "section_ref": c.section_ref,
                }
            )
        for pos, r in enumerate(lm.resources.resources if lm.resources else [], start=1):
            resources.append(
                {
                    "module_id": m.id,
                    "position": pos,
                    "title": r.title,
                    "url": str(r.url),
                    "kind": r.kind,
                    "why": r.why,
                    "section_refs": list(r.section_refs),
                    "verified_on": r.verified_on,
                }
            )
    terms = [
        {
            "slug": t.slug,
            "term": t.term,
            "aliases": list(t.aliases),
            "definition": t.definition,
            "long_explanation_md": t.long_explanation_md,
            "related": list(t.related),
            "first_section": t.first_section,
        }
        for t in bundle.terms.values()
    ]
    course = bundle.course
    meta = [
        {
            "key": "course",
            "value": {
                "id": course.id,
                "title": course.title,
                "author": course.author,
                "edition": course.edition,
                "page_numbers": course.page_numbers,
            },
        }
    ]
    # Parents before children: upserts run in this order, so foreign keys always resolve.
    return {
        ContentMeta: meta,
        ContentPart: parts,
        ContentModule: modules,
        ContentSection: sections,
        ContentTerm: terms,
        ContentSectionTerm: section_terms,
        ContentQuestion: questions,
        ContentFlashcard: flashcards,
        ContentResource: resources,
    }


def _apply_id_migrations(session: Session, bundle: ContentBundle, result: SyncResult) -> None:
    """Rename content IDs in learner rows. Idempotent: once renamed, the old ID matches nothing."""
    for mig in bundle.id_migrations:
        for model, column in LEARNER_ID_COLUMNS.get(mig.kind, []):
            col = _table(model).c[column]
            # OR IGNORE: if the learner already has a row under the new ID, keep it and leave the old row alone.
            stmt = update(_table(model)).where(col == mig.old).values({column: mig.new}).prefix_with("OR IGNORE")
            renamed = cast(CursorResult[Any], session.execute(stmt)).rowcount
            remaining = session.execute(select(col).where(col == mig.old)).all()
            result.learner_ids_renamed += renamed
            if remaining:
                result.learner_ids_skipped += len(remaining)
                log.warning(
                    "id migration %s -> %s: %d learner row(s) kept old id (conflict)", mig.old, mig.new, len(remaining)
                )


def _search_docs(bundle: ContentBundle) -> list[dict[str, Any]]:
    docs: list[dict[str, Any]] = []
    for lm in bundle.modules.values():
        mid = lm.module.id
        for s in lm.module.sections:
            body = lm.section_bodies.get(s.id)
            extra = " ".join([*s.covers, *s.key_takeaways])
            docs.append(
                {
                    "kind": "section",
                    "ref_id": s.id,
                    "module_id": mid,
                    "section_id": s.id,
                    "title": s.title,
                    "body": f"{md.plain_text(body or '')} {extra}".strip(),
                }
            )
        for q in lm.quiz or []:
            docs.append(
                {
                    "kind": "question",
                    "ref_id": q.id,
                    "module_id": mid,
                    "section_id": q.section_ref,
                    "title": md.plain_text(q.prompt),
                    "body": md.plain_text(" ".join([*(q.options or []), q.explanation])),
                }
            )
    for t in bundle.terms.values():
        docs.append(
            {
                "kind": "term",
                "ref_id": t.slug,
                "module_id": bundle.section_module(t.first_section),
                "section_id": t.first_section,
                "title": f"{t.term} ({', '.join(t.aliases)})" if t.aliases else t.term,
                "body": md.plain_text(f"{t.definition} {t.long_explanation_md or ''}"),
            }
        )
    return docs


def _rebuild_search_index(session: Session, bundle: ContentBundle) -> int:
    """fts_content is derived from content only, so a full rebuild is cheap and always consistent."""
    session.execute(text(f"DELETE FROM {FTS_CONTENT}"))
    docs = _search_docs(bundle)
    if docs:
        session.execute(
            text(
                f"INSERT INTO {FTS_CONTENT} (kind, ref_id, module_id, section_id, title, body) "
                "VALUES (:kind, :ref_id, :module_id, :section_id, :title, :body)"
            ),
            docs,
        )
    return len(docs)


def sync_content(session: Session, bundle: ContentBundle, report: Report) -> SyncResult:
    """Write validated content into the content tables. The caller owns the transaction (commit/rollback)."""
    if report.errors:
        raise ContentValidationError(
            f"content has {len(report.errors)} error(s); fix them before syncing",
            details=[str(i) for i in report.errors],
        )
    result = SyncResult()
    rows = _rows(bundle)
    # Delete children of removed parents first by upserting in parent->child order; stale children are removed
    # by their own table's pass, and ON DELETE CASCADE covers children of deleted parents.
    for model, model_rows in rows.items():
        result.tables[model.__tablename__] = _upsert(session, model, model_rows)
    result.search_documents = _rebuild_search_index(session, bundle)
    _apply_id_migrations(session, bundle, result)
    return result
