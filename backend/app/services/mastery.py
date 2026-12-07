"""Learner state derived from progress rows and quiz answers (spec §5, "Mastery rules").

- A section is *done* when the learner marks it done.
- A section is *mastered* when it is done and the learner scores at least `section_quiz_score` on the quiz
  questions that cover it: questions whose section_ref is the section, or whose concepts include a term the
  section lists. The latest answer to each question counts; unanswered covering questions count as 0.
- A module is *mastered* when all its sections are mastered and its latest quiz attempt scores at least
  `module_quiz_score`.
Thresholds live in app.config.MasteryThresholds.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from app.api.schemas import ConceptScore, ModuleProgress, ProgressStats, SectionLearnerState
from app.config import MasteryThresholds
from app.models import ContentModule, ContentQuestion, ContentSection, LearnerSectionProgress
from app.repositories import content as content_repo
from app.repositories import learner as learner_repo


def stats(states: list[SectionLearnerState], available: int) -> ProgressStats:
    total = len(states)
    done = sum(s.status == "done" for s in states)
    return ProgressStats(
        sections_total=total,
        sections_available=available,
        sections_done=done,
        sections_mastered=sum(s.mastered for s in states),
        percent_done=done / total if total else 0.0,
    )


def concept_scores(
    points: dict[str, float], questions: list[ContentQuestion], term_names: dict[str, str]
) -> list[ConceptScore]:
    """Per-concept score over the given answered questions (question id -> points)."""
    earned: dict[str, float] = defaultdict(float)
    possible: dict[str, float] = defaultdict(float)
    for q in questions:
        if q.id not in points:
            continue
        for slug in q.concepts:
            earned[slug] += points[q.id]
            possible[slug] += 1
    return [
        ConceptScore(
            slug=slug,
            term=term_names.get(slug, slug),
            earned=earned[slug],
            possible=possible[slug],
            score=earned[slug] / possible[slug],
        )
        for slug in sorted(possible)
    ]


@dataclass
class LearnerSnapshot:
    """Everything needed to compute learner state for the whole course, loaded once per request."""

    thresholds: MasteryThresholds
    progress: dict[str, LearnerSectionProgress]
    latest_points: dict[str, float]
    questions: list[ContentQuestion]
    listed_terms: dict[str, set[str]]
    notes: set[str]
    latest_module_score: dict[str, float] = field(default_factory=dict)

    @classmethod
    def load(cls, session: Session, user_id: int, thresholds: MasteryThresholds) -> LearnerSnapshot:
        snap = cls(
            thresholds=thresholds,
            progress=learner_repo.progress_map(session, user_id),
            latest_points=learner_repo.latest_points_by_question(session, user_id),
            questions=content_repo.questions(session),
            listed_terms=content_repo.listed_terms_by_section(session),
            notes=learner_repo.note_section_ids(session, user_id),
        )
        for attempt in learner_repo.attempts(session, user_id):  # newest first
            if attempt.max_score > 0:
                snap.latest_module_score.setdefault(attempt.module_id, attempt.score / attempt.max_score)
        return snap

    def covering_questions(self, section: ContentSection) -> list[ContentQuestion]:
        terms = self.listed_terms.get(section.id, set())
        return [q for q in self.questions if q.section_ref == section.id or terms.intersection(q.concepts)]

    def section_quiz_score(self, section: ContentSection) -> float | None:
        covering = self.covering_questions(section)
        if not covering or not any(q.id in self.latest_points for q in covering):
            return None
        return sum(self.latest_points.get(q.id, 0.0) for q in covering) / len(covering)

    def section_state(self, section: ContentSection) -> SectionLearnerState:
        row = self.progress.get(section.id)
        status = row.status if row else "not_started"
        score = self.section_quiz_score(section)
        mastered = status == "done" and score is not None and score >= self.thresholds.section_quiz_score
        return SectionLearnerState(
            status=status,
            mastered=mastered,
            quiz_score=score,
            first_opened_at=row.first_opened_at if row else None,
            last_visited_at=row.last_visited_at if row else None,
            completed_at=row.completed_at if row else None,
            has_note=section.id in self.notes,
        )

    def module_progress(self, module: ContentModule, states: list[SectionLearnerState]) -> ModuleProgress:
        base = stats(states, sum(s.body_md is not None for s in module.sections))
        latest = self.latest_module_score.get(module.id)
        mastered = (
            bool(states)
            and all(s.mastered for s in states)
            and latest is not None
            and latest >= self.thresholds.module_quiz_score
        )
        return ModuleProgress(**base.model_dump(), mastered=mastered, latest_quiz_score=latest)
