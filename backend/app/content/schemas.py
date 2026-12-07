"""Pydantic schemas for every file under content/ (spec §4).

These are the contract between content authors and the app. TypeScript types for the frontend are generated
from the API's OpenAPI schema (P1.2), never written by hand.

IDs are permanent: ch05, ch05.s02, ch05.q07, ch05.f03, and kebab-case term slugs. Never renumber an ID; record any
unavoidable change in content/id-migrations.json.
"""

from __future__ import annotations

from datetime import date
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, HttpUrl, model_validator

MODULE_ID_RE = r"^ch\d{2}$"
SECTION_ID_RE = r"^ch\d{2}\.s\d{2}$"
QUESTION_ID_RE = r"^ch\d{2}\.q\d{2,3}$"
FLASHCARD_ID_RE = r"^ch\d{2}\.f\d{2,3}$"
TERM_SLUG_RE = r"^[a-z0-9]+(?:-[a-z0-9]+)*$"
SECTION_FILE_RE = r"^sections/\d{2}-[a-z0-9]+(?:-[a-z0-9]+)*\.md$"

ModuleId = Annotated[str, Field(pattern=MODULE_ID_RE)]
SectionId = Annotated[str, Field(pattern=SECTION_ID_RE)]
QuestionId = Annotated[str, Field(pattern=QUESTION_ID_RE)]
FlashcardId = Annotated[str, Field(pattern=FLASHCARD_ID_RE)]
TermSlug = Annotated[str, Field(pattern=TERM_SLUG_RE, max_length=120)]
NonEmptyStr = Annotated[str, Field(min_length=1)]


def _check_page_range(value: tuple[int, int]) -> tuple[int, int]:
    start, end = value
    if start < 1 or end < start:
        raise ValueError(f"invalid page range {start}-{end}")
    return value


PageRange = Annotated[tuple[int, int], AfterValidator(_check_page_range)]

ContentStatus = Literal["stub", "draft", "complete"]
QuestionType = Literal["single", "multi", "true_false", "short_answer", "scenario"]
ResourceKind = Literal["video", "paper", "article", "docs", "course", "talk"]


class ContentModel(BaseModel):
    """Strict base: unknown keys are errors, and JSON types must match exactly (no "1" for 1)."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


# --------------------------------------------------------------------------- course.json


class CoursePart(ContentModel):
    number: Annotated[int, Field(ge=1)]
    title: NonEmptyStr
    intro_pages: PageRange | None = None
    modules: list[ModuleId]


class Course(ContentModel):
    id: NonEmptyStr
    title: NonEmptyStr
    author: NonEmptyStr
    edition: NonEmptyStr
    page_numbers: NonEmptyStr
    parts: Annotated[list[CoursePart], Field(min_length=1)]


# --------------------------------------------------------------------------- module.json


class SectionMeta(ContentModel):
    id: SectionId
    title: NonEmptyStr
    book_pages: PageRange
    file: Annotated[str, Field(pattern=SECTION_FILE_RE)]
    estimated_minutes: Annotated[int, Field(ge=1, le=240)]
    # TOC headings this section covers (from the book's table of contents).
    covers: list[NonEmptyStr] = []
    terms: list[TermSlug] = []
    key_takeaways: list[NonEmptyStr] = []


class Module(ContentModel):
    id: ModuleId
    part: Annotated[int, Field(ge=1)]
    order: Annotated[int, Field(ge=1)]
    title: NonEmptyStr
    slug: Annotated[str, Field(pattern=TERM_SLUG_RE)]
    book_pages: PageRange
    references_pages: PageRange | None = None
    content_status: ContentStatus
    summary: str
    learning_objectives: list[NonEmptyStr] = []
    prerequisites: list[ModuleId] = []
    sections: Annotated[list[SectionMeta], Field(min_length=1)]

    @model_validator(mode="after")
    def _sections_belong_to_module(self) -> Module:
        for i, section in enumerate(self.sections, start=1):
            expected = f"{self.id}.s{i:02d}"
            if section.id != expected:
                raise ValueError(f"section {i} has id {section.id!r}; expected {expected!r} (ids are sequential)")
            if not section.file.startswith(f"sections/{i:02d}-"):
                raise ValueError(f"section {section.id} file {section.file!r} must start with 'sections/{i:02d}-'")
        if self.content_status != "stub" and not self.summary.strip():
            raise ValueError("summary is required once content_status is not 'stub'")
        return self


# --------------------------------------------------------------------------- glossary/<slug>.json


class GlossaryTerm(ContentModel):
    slug: TermSlug
    term: NonEmptyStr
    aliases: list[NonEmptyStr] = []
    definition: NonEmptyStr
    long_explanation_md: str | None = None
    related: list[TermSlug] = []
    first_section: SectionId


# --------------------------------------------------------------------------- quiz.json


class Question(ContentModel):
    """One quiz question. `answer` depends on `type`:

    - single: option index (int); multi: list of option indexes; true_false: bool;
    - short_answer: model answer text (self-graded);
    - scenario: option index when `options` is given, otherwise model answer text (self-graded).
    """

    id: QuestionId
    type: QuestionType
    prompt: NonEmptyStr
    options: list[NonEmptyStr] | None = None
    answer: bool | int | list[int] | str
    explanation: NonEmptyStr
    section_ref: SectionId
    concepts: Annotated[list[TermSlug], Field(min_length=1)]
    difficulty: Annotated[int, Field(ge=1, le=3)]

    @property
    def self_graded(self) -> bool:
        return self.type == "short_answer" or (self.type == "scenario" and self.options is None)

    @model_validator(mode="after")
    def _answer_matches_type(self) -> Question:
        opts, ans = self.options, self.answer

        def index_ok(i: object) -> bool:
            return isinstance(i, int) and not isinstance(i, bool) and opts is not None and 0 <= i < len(opts)

        if self.type in ("single", "multi") and (opts is None or len(opts) < 2):
            raise ValueError(f"{self.type} questions need at least 2 options")
        if self.type == "single" and not index_ok(ans):
            raise ValueError("single: answer must be the index of one option")
        if self.type == "multi" and not (
            isinstance(ans, list) and ans and len(set(ans)) == len(ans) and all(index_ok(i) for i in ans)
        ):
            raise ValueError("multi: answer must be a non-empty list of distinct option indexes")
        if self.type == "true_false" and (opts is not None or not isinstance(ans, bool)):
            raise ValueError("true_false: no options, answer must be true or false")
        if self.type == "short_answer" and (opts is not None or not isinstance(ans, str) or not ans.strip()):
            raise ValueError("short_answer: no options, answer must be the model answer text")
        if self.type == "scenario":
            if opts is not None and (len(opts) < 2 or not index_ok(ans)):
                raise ValueError("scenario with options: at least 2 options and answer = option index")
            if opts is None and (not isinstance(ans, str) or not ans.strip()):
                raise ValueError("open scenario: answer must be the model answer text")
        return self


# --------------------------------------------------------------------------- flashcards.json


class Flashcard(ContentModel):
    id: FlashcardId
    front: NonEmptyStr
    back: NonEmptyStr
    concepts: list[TermSlug] = []
    section_ref: SectionId


# --------------------------------------------------------------------------- resources.json


class Resource(ContentModel):
    title: NonEmptyStr
    url: HttpUrl
    kind: ResourceKind
    why: NonEmptyStr
    section_refs: list[SectionId] = []
    verified_on: date


class ResourceTodo(ContentModel):
    """A resource candidate whose URL has not been verified yet. Never guess the URL."""

    title: NonEmptyStr
    kind: ResourceKind
    author: str | None = None
    why: str | None = None
    note: str | None = None


class ResourcesFile(ContentModel):
    resources: list[Resource] = []
    resources_todo: list[ResourceTodo] = []


# --------------------------------------------------------------------------- id-migrations.json

IdKind = Literal["module", "section", "question", "flashcard", "term"]


class IdMigration(ContentModel):
    kind: IdKind
    old: NonEmptyStr
    new: NonEmptyStr
    date: date
    reason: NonEmptyStr


class IdMigrationsFile(ContentModel):
    migrations: list[IdMigration] = []
