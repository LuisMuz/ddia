"""Request and response models for the HTTP API.

These are the API contract: the frontend's TypeScript types are generated from the OpenAPI schema built from
them (`make types`). Content-file schemas live separately in app.content.schemas.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

ProgressStatus = Literal["not_started", "reading", "done"]
ContentStatus = Literal["stub", "draft", "complete"]
QuestionType = Literal["single", "multi", "true_false", "short_answer", "scenario"]
SelfGrade = Literal["correct", "partial", "wrong"]
ReviewGrade = Literal["again", "hard", "good", "easy"]
SearchKind = Literal["section", "term", "question", "note"]
AnswerValue = bool | int | list[int] | str


class ApiModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --------------------------------------------------------------------------- shared pieces


class SectionRef(ApiModel):
    id: str
    title: str
    module_id: str
    module_title: str


class SectionLearnerState(ApiModel):
    status: ProgressStatus = "not_started"
    mastered: bool = False
    quiz_score: float | None = Field(None, description="Share of points (0-1) on quiz questions covering this section")
    first_opened_at: datetime | None = None
    last_visited_at: datetime | None = None
    completed_at: datetime | None = None
    has_note: bool = False


class ProgressStats(ApiModel):
    sections_total: int
    sections_available: int = Field(description="Sections whose content has been written")
    sections_done: int
    sections_mastered: int
    percent_done: float = Field(description="sections_done / sections_total, 0-1")


# --------------------------------------------------------------------------- course map


class SectionSummary(ApiModel):
    id: str
    order: int
    title: str
    book_pages: tuple[int, int]
    estimated_minutes: int
    available: bool
    learner: SectionLearnerState


class ModuleProgress(ProgressStats):
    mastered: bool
    latest_quiz_score: float | None


class ModuleSummary(ApiModel):
    id: str
    part: int
    order: int
    title: str
    slug: str
    book_pages: tuple[int, int]
    content_status: ContentStatus
    summary: str
    prerequisites: list[str]
    sections: list[SectionSummary]
    progress: ModuleProgress


class PartSummary(ApiModel):
    number: int
    title: str
    intro_pages: tuple[int, int] | None
    modules: list[ModuleSummary]
    progress: ProgressStats


class CourseView(ApiModel):
    title: str
    author: str
    edition: str
    page_numbers: str
    parts: list[PartSummary]
    progress: ProgressStats


# --------------------------------------------------------------------------- module and section detail


class ResourceOut(ApiModel):
    title: str
    url: str
    kind: str
    why: str
    section_refs: list[str]
    verified_on: date


class ModuleDetail(ModuleSummary):
    learning_objectives: list[str]
    exercises_md: str | None
    resources: list[ResourceOut]
    question_count: int
    flashcard_count: int


class TermCard(ApiModel):
    """Enough to render a hover card."""

    slug: str
    term: str
    aliases: list[str]
    definition: str


class SectionDetail(ApiModel):
    id: str
    module_id: str
    module_title: str
    order: int
    title: str
    book_pages: tuple[int, int]
    estimated_minutes: int
    covers: list[str]
    key_takeaways: list[str]
    body_md: str | None = Field(description="Markdown, or null while the section is still a stub")
    terms: list[TermCard] = Field(description="Terms listed for the section or linked inline with [[slug]]")
    prev: SectionRef | None
    next: SectionRef | None
    learner: SectionLearnerState


class ProgressUpdate(ApiModel):
    status: ProgressStatus


# --------------------------------------------------------------------------- glossary


class TermSummary(TermCard):
    first_section: str
    module_id: str | None


class TermAppearance(SectionRef):
    relation: Literal["listed", "linked"]


class TermDetail(TermSummary):
    long_explanation_md: str | None
    related: list[TermCard]
    appears_in: list[TermAppearance]
    question_count: int


# --------------------------------------------------------------------------- concept map


class ConceptChapter(ApiModel):
    """A chapter row on the concept map, with the chapters it builds on."""

    id: str
    number: int
    title: str
    part_number: int
    part_title: str
    prerequisites: list[str]
    available: bool = Field(description="True when the chapter's content is written")


class ConceptNode(ApiModel):
    slug: str
    term: str
    definition: str
    module_id: str
    first_section: str
    position: int = Field(description="Course order of the section that introduces the term (0-based)")
    score: float | None = Field(description="Concept mastery 0-1; null until the concept has been practised")
    observations: int


class ConceptEdge(ApiModel):
    source: str
    target: str


class ConceptGraph(ApiModel):
    chapters: list[ConceptChapter]
    terms: list[ConceptNode] = Field(description="Every glossary term, in course order")
    edges: list[ConceptEdge] = Field(description="Related-term links, one per pair")


# --------------------------------------------------------------------------- search


class SearchHit(ApiModel):
    kind: SearchKind
    id: str = Field(description="Section id, term slug, question id, or the note's section id")
    title: str
    module_id: str | None
    section_id: str | None
    snippet_html: str = Field(description="HTML-escaped text; matches wrapped in <mark>")
    score: float = Field(description="BM25 rank; lower is better")


class SearchResults(ApiModel):
    query: str
    results: list[SearchHit]


# --------------------------------------------------------------------------- quiz


class QuestionOut(ApiModel):
    id: str
    type: QuestionType
    prompt: str
    options: list[str] | None
    answer: AnswerValue = Field(description="Shown only after the learner commits an answer (UI rule)")
    explanation: str
    section_ref: str
    concepts: list[str]
    difficulty: int
    self_graded: bool


class QuizOut(ApiModel):
    module_id: str
    module_title: str
    questions: list[QuestionOut]


class AnswerIn(ApiModel):
    question_id: str
    response: AnswerValue | None = Field(None, description="Option index, indexes, boolean or free text")
    self_grade: SelfGrade | None = Field(None, description="Required for self-graded questions")


class AttemptIn(ApiModel):
    started_at: datetime | None = None
    answers: list[AnswerIn] = Field(min_length=1)


class AnswerOut(ApiModel):
    question_id: str
    response: AnswerValue | None
    self_grade: SelfGrade | None
    points: float
    correct: bool


class ConceptScore(ApiModel):
    slug: str
    term: str
    earned: float
    possible: float
    score: float = Field(description="earned / possible, 0-1")


class AttemptOut(ApiModel):
    id: int
    module_id: str
    started_at: datetime | None
    submitted_at: datetime
    score: float
    max_score: float
    percent: float
    answers: list[AnswerOut]
    concepts: list[ConceptScore]


# --------------------------------------------------------------------------- practice

PracticeMode = Literal["mixed", "exam", "drill"]


class PracticeQuestion(QuestionOut):
    module_id: str
    module_title: str
    section_title: str
    interview_angle: str | None = Field(description="The section's interview angle (markdown), in drills only")


class PracticeSet(ApiModel):
    mode: PracticeMode
    title: str
    seed: int = Field(description="Pass back to get the same set again")
    reveal: Literal["each", "end"] = Field(description="Show answers after each question, or only at the end")
    minutes: int | None = Field(description="Suggested time for the whole set")
    modules: list[str] = Field(description="Chapters the questions were drawn from")
    questions: list[PracticeQuestion]


# --------------------------------------------------------------------------- notes


class NoteIn(ApiModel):
    body_md: str = Field(max_length=100_000)


class NoteOut(ApiModel):
    section_id: str
    body_md: str
    created_at: datetime | None
    updated_at: datetime | None


# --------------------------------------------------------------------------- dashboard


class PartProgress(ApiModel):
    number: int
    title: str
    progress: ProgressStats


class ContinueReading(SectionRef):
    status: ProgressStatus
    reason: Literal["last_visited", "next_up"]


class ModuleQuizStat(ApiModel):
    module_id: str
    module_title: str
    attempts: int
    latest_score: float
    best_score: float
    average_score: float


class ActivityItem(ApiModel):
    kind: Literal["section_done", "section_visited", "quiz_attempt", "note_saved"]
    at: datetime
    title: str
    ref_id: str
    module_id: str | None
    detail: str | None = None


class ConceptMastery(ApiModel):
    slug: str
    term: str
    score: float = Field(description="Exponential moving average of quiz points and card grades, 0-1")
    observations: int = Field(description="Quiz answers and card reviews that touched this concept")
    last_seen_at: AwareDatetime
    section_id: str | None = Field(description="Where the concept is first taught")


class ReviewCounts(ApiModel):
    due: int = Field(description="Cards whose next review is due now")
    new: int = Field(description="New cards that can be introduced today")
    reviewed_today: int


class StudyNext(ApiModel):
    kind: Literal["review", "weak_concept", "read"]
    title: str
    detail: str
    section_id: str | None = None
    term_slug: str | None = None


class Dashboard(ApiModel):
    overall: ProgressStats
    parts: list[PartProgress]
    continue_reading: ContinueReading | None
    study_next: StudyNext | None
    review: ReviewCounts
    quiz: list[ModuleQuizStat]
    weak_concepts: list[ConceptMastery]
    recent_activity: list[ActivityItem]


# --------------------------------------------------------------------------- spaced repetition


class ReviewCard(ApiModel):
    id: str
    module_id: str
    section_ref: str
    front: str
    back: str
    concepts: list[str]
    kind: Literal["new", "review"]
    due_at: AwareDatetime | None
    interval_days: int = Field(description="Current interval; 0 for a new card")
    reviews: int
    next_interval_days: dict[ReviewGrade, int] = Field(description="Interval each grade would give, for button hints")


class ReviewQueue(ApiModel):
    cards: list[ReviewCard] = Field(description="Due cards first (most overdue first), then new cards")
    due_count: int
    new_count: int = Field(description="New cards available today, after the daily limit")
    unlocked_new: int = Field(description="Unreviewed cards from sections marked done")
    reviewed_today: int
    new_per_day: int
    next_due_at: AwareDatetime | None = Field(description="When the next card falls due, if none is due now")


class ReviewIn(ApiModel):
    grade: ReviewGrade


class ReviewOut(ApiModel):
    card_id: str
    grade: ReviewGrade
    reviewed_at: AwareDatetime
    repetitions: int
    ease: float
    interval_days: int
    due_at: AwareDatetime


# --------------------------------------------------------------------------- export / import


class ExportProgress(ApiModel):
    section_id: str
    status: ProgressStatus
    first_opened_at: AwareDatetime | None
    completed_at: AwareDatetime | None
    last_visited_at: AwareDatetime | None
    updated_at: AwareDatetime


class ExportNote(ApiModel):
    section_id: str
    body_md: str
    created_at: AwareDatetime
    updated_at: AwareDatetime


class ExportAnswer(ApiModel):
    question_id: str
    response: AnswerValue | None
    self_grade: SelfGrade | None
    points: float


class ExportAttempt(ApiModel):
    module_id: str
    started_at: AwareDatetime | None
    submitted_at: AwareDatetime
    score: float
    max_score: float
    answers: list[ExportAnswer]


class ExportCardReview(ApiModel):
    card_id: str
    reviewed_at: AwareDatetime
    grade: ReviewGrade


class ExportFile(ApiModel):
    format: Literal["ddia-study-export"] = "ddia-study-export"
    version: Literal[1, 2] = Field(default=2, description="2 adds card_reviews; version 1 files import with none")
    exported_at: AwareDatetime
    user_id: int
    section_progress: list[ExportProgress]
    notes: list[ExportNote]
    quiz_attempts: list[ExportAttempt]
    card_reviews: list[ExportCardReview] = []


class ImportResult(ApiModel):
    section_progress: int
    notes: int
    quiz_attempts: int
    card_reviews: int = 0
    replaced: bool = Field(description="Existing learner data was replaced")
