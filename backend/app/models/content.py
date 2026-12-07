"""Content tables: a read-only projection of content/ files, rebuilt by `make content-sync`.

Never write to these from the API. Learner tables refer to content by ID string only (no foreign keys),
so content sync can replace content rows freely.
"""

from __future__ import annotations

from datetime import date
from typing import Any

from sqlalchemy import JSON, CheckConstraint, Date, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class ContentMeta(Base):
    """Key/value content metadata (e.g. "course": title, author, edition from course.json)."""

    __tablename__ = "content_meta"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[Any] = mapped_column(JSON)


class ContentPart(Base):
    __tablename__ = "content_parts"

    number: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    title: Mapped[str] = mapped_column(String(200))
    intro_start: Mapped[int | None] = mapped_column(Integer)
    intro_end: Mapped[int | None] = mapped_column(Integer)

    modules: Mapped[list[ContentModule]] = relationship(back_populates="part", order_by="ContentModule.order")


class ContentModule(Base):
    __tablename__ = "content_modules"
    __table_args__ = (CheckConstraint("content_status IN ('stub', 'draft', 'complete')", name="content_status"),)

    id: Mapped[str] = mapped_column(String(8), primary_key=True)
    part_number: Mapped[int] = mapped_column(ForeignKey("content_parts.number", ondelete="CASCADE"))
    order: Mapped[int] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(200))
    slug: Mapped[str] = mapped_column(String(120))
    book_start: Mapped[int] = mapped_column(Integer)
    book_end: Mapped[int] = mapped_column(Integer)
    content_status: Mapped[str] = mapped_column(String(16))
    summary: Mapped[str] = mapped_column(Text, default="")
    learning_objectives: Mapped[list[str]] = mapped_column(JSON, default=list)
    prerequisites: Mapped[list[str]] = mapped_column(JSON, default=list)
    exercises_md: Mapped[str | None] = mapped_column(Text)
    resources_todo: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)

    part: Mapped[ContentPart] = relationship(back_populates="modules")
    sections: Mapped[list[ContentSection]] = relationship(
        back_populates="module", order_by="ContentSection.order", cascade="all, delete-orphan"
    )


class ContentSection(Base):
    __tablename__ = "content_sections"

    id: Mapped[str] = mapped_column(String(16), primary_key=True)
    module_id: Mapped[str] = mapped_column(ForeignKey("content_modules.id", ondelete="CASCADE"), index=True)
    order: Mapped[int] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(200))
    book_start: Mapped[int] = mapped_column(Integer)
    book_end: Mapped[int] = mapped_column(Integer)
    file: Mapped[str] = mapped_column(String(200))
    estimated_minutes: Mapped[int] = mapped_column(Integer)
    covers: Mapped[list[str]] = mapped_column(JSON, default=list)
    key_takeaways: Mapped[list[str]] = mapped_column(JSON, default=list)
    # None until the section's markdown file exists (stub sections).
    body_md: Mapped[str | None] = mapped_column(Text)

    module: Mapped[ContentModule] = relationship(back_populates="sections")


class ContentTerm(Base):
    __tablename__ = "content_terms"

    slug: Mapped[str] = mapped_column(String(120), primary_key=True)
    term: Mapped[str] = mapped_column(String(200))
    aliases: Mapped[list[str]] = mapped_column(JSON, default=list)
    definition: Mapped[str] = mapped_column(Text)
    long_explanation_md: Mapped[str | None] = mapped_column(Text)
    related: Mapped[list[str]] = mapped_column(JSON, default=list)
    first_section: Mapped[str] = mapped_column(String(16))


class ContentSectionTerm(Base):
    """Terms a section introduces or uses (from module.json `terms` plus inline [[links]])."""

    __tablename__ = "content_section_terms"

    section_id: Mapped[str] = mapped_column(ForeignKey("content_sections.id", ondelete="CASCADE"), primary_key=True)
    term_slug: Mapped[str] = mapped_column(ForeignKey("content_terms.slug", ondelete="CASCADE"), primary_key=True)
    # "listed": in module.json terms; "linked": only referenced inline with [[slug]].
    relation: Mapped[str] = mapped_column(String(16))


class ContentQuestion(Base):
    __tablename__ = "content_questions"
    __table_args__ = (
        CheckConstraint("type IN ('single', 'multi', 'true_false', 'short_answer', 'scenario')", name="question_type"),
        CheckConstraint("difficulty BETWEEN 1 AND 3", name="difficulty"),
    )

    id: Mapped[str] = mapped_column(String(16), primary_key=True)
    module_id: Mapped[str] = mapped_column(ForeignKey("content_modules.id", ondelete="CASCADE"), index=True)
    position: Mapped[int] = mapped_column(Integer)
    type: Mapped[str] = mapped_column(String(16))
    prompt: Mapped[str] = mapped_column(Text)
    options: Mapped[list[str] | None] = mapped_column(JSON)
    # int (option index), list[int], bool, or str (model answer for self-graded questions).
    answer: Mapped[Any] = mapped_column(JSON)
    explanation: Mapped[str] = mapped_column(Text)
    section_ref: Mapped[str] = mapped_column(String(16), index=True)
    concepts: Mapped[list[str]] = mapped_column(JSON, default=list)
    difficulty: Mapped[int] = mapped_column(Integer)


class ContentFlashcard(Base):
    __tablename__ = "content_flashcards"

    id: Mapped[str] = mapped_column(String(16), primary_key=True)
    module_id: Mapped[str] = mapped_column(ForeignKey("content_modules.id", ondelete="CASCADE"), index=True)
    position: Mapped[int] = mapped_column(Integer)
    front: Mapped[str] = mapped_column(Text)
    back: Mapped[str] = mapped_column(Text)
    concepts: Mapped[list[str]] = mapped_column(JSON, default=list)
    section_ref: Mapped[str] = mapped_column(String(16))


class ContentResource(Base):
    __tablename__ = "content_resources"
    __table_args__ = (
        CheckConstraint("kind IN ('video', 'paper', 'article', 'docs', 'course', 'talk')", name="resource_kind"),
    )

    module_id: Mapped[str] = mapped_column(ForeignKey("content_modules.id", ondelete="CASCADE"), primary_key=True)
    position: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    title: Mapped[str] = mapped_column(String(300))
    url: Mapped[str] = mapped_column(String(1000))
    kind: Mapped[str] = mapped_column(String(16))
    why: Mapped[str] = mapped_column(Text)
    section_refs: Mapped[list[str]] = mapped_column(JSON, default=list)
    verified_on: Mapped[date] = mapped_column(Date)


# Full-text search: SQLite FTS5 virtual tables, created by migration 0002 (Alembic cannot autogenerate them).
# Names start with "fts_" so Alembic autogenerate and drift checks ignore them and their shadow tables.
FTS_PREFIX = "fts_"
FTS_CONTENT = "fts_content"  # sections, terms, questions; rebuilt by content sync
FTS_NOTES = "fts_notes"  # learner notes; maintained by the notes service and import
