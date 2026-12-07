"""Content sync: idempotent, refuses invalid content, and never loses learner data (spec §9 item 4)."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.content.sync import SyncResult, sync_content
from app.content.validator import validate_dir
from app.db import session_scope
from app.errors import ContentValidationError
from app.models import (
    CONTENT_TABLES,
    LEARNER_TABLES,
    Base,
    ContentModule,
    ContentQuestion,
    ContentSection,
    ContentSectionTerm,
    LearnerNote,
    LearnerQuizAnswer,
    LearnerQuizAttempt,
    LearnerSectionProgress,
)
from tests.factory import edit_json

MOD = Path("modules/ch01-test-chapter")
T0 = datetime(2026, 12, 6, 10, 0, tzinfo=UTC)


def run_sync(factory: sessionmaker[Session], content_dir: Path) -> SyncResult:
    bundle, report = validate_dir(content_dir)
    with session_scope(factory) as session:
        return sync_content(session, bundle, report)


def snapshot(factory: sessionmaker[Session], models: list[type[Base]]) -> dict[str, list[tuple[Any, ...]]]:
    """Every row of every table, as sorted tuples, so two snapshots can be compared exactly."""
    out: dict[str, list[tuple[Any, ...]]] = {}
    with factory() as session:
        for model in models:
            table = model.__table__
            rows = session.execute(select(table)).all()
            out[model.__tablename__] = sorted((tuple(r) for r in rows), key=repr)
    return out


def add_learner_data(factory: sessionmaker[Session]) -> None:
    with session_scope(factory) as s:
        s.add(LearnerSectionProgress(section_id="ch01.s01", status="done", completed_at=T0, last_visited_at=T0))
        s.add(LearnerSectionProgress(section_id="ch01.s02", status="reading", last_visited_at=T0))
        s.add(LearnerNote(section_id="ch01.s01", body_md="my *notes*"))
        attempt = LearnerQuizAttempt(module_id="ch01", score=2.5, max_score=4, submitted_at=T0)
        attempt.answers = [
            LearnerQuizAnswer(question_id="ch01.q01", response=1, points=1),
            LearnerQuizAnswer(question_id="ch01.q04", response="text", self_grade="partial", points=0.5),
        ]
        s.add(attempt)


def test_first_sync_populates_content(session_factory: sessionmaker[Session], content_dir: Path) -> None:
    result = run_sync(session_factory, content_dir)
    assert result.tables["content_sections"].inserted == 2
    assert result.tables["content_questions"].inserted == 8
    with session_factory() as s:
        section = s.get(ContentSection, "ch01.s01")
        assert section is not None and section.body_md and "## Big idea" in section.body_md
        module = s.get(ContentModule, "ch01")
        assert module is not None and module.exercises_md and module.resources_todo[0]["title"] == "A paper to find"
        relations = {(r.section_id, r.term_slug, r.relation) for r in s.scalars(select(ContentSectionTerm))}
        assert ("ch01.s01", "term-1", "listed") in relations


def test_sync_is_idempotent(session_factory: sessionmaker[Session], content_dir: Path) -> None:
    run_sync(session_factory, content_dir)
    before = snapshot(session_factory, CONTENT_TABLES)
    result = run_sync(session_factory, content_dir)
    assert all(r.inserted == 0 and r.deleted == 0 for r in result.tables.values())
    assert snapshot(session_factory, CONTENT_TABLES) == before


def test_resync_keeps_learner_data_unchanged(session_factory: sessionmaker[Session], content_dir: Path) -> None:
    run_sync(session_factory, content_dir)
    add_learner_data(session_factory)
    before = snapshot(session_factory, LEARNER_TABLES)

    # Change content substantially: edit text, drop a question, drop a whole section.
    edit_json(content_dir / MOD / "quiz.json", lambda qs: [q for q in qs if q["id"] != "ch01.q01"])
    edit_json(content_dir / MOD / "module.json", lambda m: m.update(content_status="draft", sections=m["sections"][:1]))
    edit_json(content_dir / MOD / "quiz.json", lambda qs: [q for q in qs if q["section_ref"] == "ch01.s01"])
    edit_json(content_dir / MOD / "flashcards.json", lambda cs: [c for c in cs if c["section_ref"] == "ch01.s01"])
    edit_json(content_dir / "glossary/term-2.json", lambda t: t.update(first_section="ch01.s01"))
    edit_json(content_dir / MOD / "module.json", lambda m: m["sections"][0]["terms"].append("term-2"))
    result = run_sync(session_factory, content_dir)

    assert result.tables["content_sections"].deleted == 1
    assert result.tables["content_questions"].deleted == 5
    assert snapshot(session_factory, LEARNER_TABLES) == before  # learner rows untouched, even orphaned ones
    run_sync(session_factory, content_dir)
    assert snapshot(session_factory, LEARNER_TABLES) == before


def test_invalid_content_is_refused_and_db_unchanged(session_factory: sessionmaker[Session], content_dir: Path) -> None:
    run_sync(session_factory, content_dir)
    before = snapshot(session_factory, CONTENT_TABLES)
    section = content_dir / MOD / "sections/01-section-1.md"
    section.write_text(section.read_text() + "\n[[missing-term]]\n")
    with pytest.raises(ContentValidationError) as exc_info:
        run_sync(session_factory, content_dir)
    assert any("unknown-term" in d for d in exc_info.value.details)
    assert snapshot(session_factory, CONTENT_TABLES) == before


def test_id_migrations_rename_learner_rows(session_factory: sessionmaker[Session], content_dir: Path) -> None:
    run_sync(session_factory, content_dir)
    add_learner_data(session_factory)
    # Renumber question ch01.q01 -> ch01.q09 in content and record the migration.
    edit_json(content_dir / MOD / "quiz.json", lambda qs: qs[0].update(id="ch01.q09"))
    edit_json(
        content_dir / "id-migrations.json",
        lambda d: d["migrations"].append(
            {"kind": "question", "old": "ch01.q01", "new": "ch01.q09", "date": "2026-12-06", "reason": "test"}
        ),
    )
    result = run_sync(session_factory, content_dir)
    assert result.learner_ids_renamed == 1
    with session_factory() as s:
        ids = set(s.scalars(select(LearnerQuizAnswer.question_id)))
        assert ids == {"ch01.q09", "ch01.q04"}
        assert s.get(ContentQuestion, "ch01.q01") is None
    again = run_sync(session_factory, content_dir)
    assert again.learner_ids_renamed == 0


def test_id_migration_conflict_keeps_both_rows(session_factory: sessionmaker[Session], content_dir: Path) -> None:
    """If the learner already has progress under the new id, the old row is left alone (no data loss)."""
    run_sync(session_factory, content_dir)
    add_learner_data(session_factory)
    edit_json(
        content_dir / "id-migrations.json",
        lambda d: d["migrations"].append(
            {"kind": "section", "old": "ch01.s09", "new": "ch01.s02", "date": "2026-12-06", "reason": "test"}
        ),
    )
    with session_scope(session_factory) as s:
        s.add(LearnerSectionProgress(section_id="ch01.s09", status="done"))
    result = run_sync(session_factory, content_dir)
    assert result.learner_ids_skipped == 1
    with session_factory() as s:
        assert s.scalar(select(func.count()).select_from(LearnerSectionProgress)) == 3
