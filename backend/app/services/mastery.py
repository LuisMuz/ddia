"""Learner state derived from progress rows and quiz answers (spec §5, "Mastery rules").

- A section is *done* when the learner marks it done.
- A section is *mastered* when it is done and the learner scores at least `section_quiz_score` on the quiz
  questions that cover it: questions whose section_ref is the section, or whose concepts include a term the
  section lists. The latest answer to each question counts; unanswered covering questions count as 0.
- A module is *mastered* when all its sections are mastered and its latest quiz attempt scores at least
  `module_quiz_score`.
Thresholds live in app.config.MasteryThresholds.

Concept mastery (`concept_mastery`) is a separate, time-aware signal: an exponential moving average per concept over
every quiz answer (its points, 0-1) and every flashcard review (grade mapped to 0-1 by ReviewSettings.grade_score),
oldest first. Recent evidence counts most, so a concept recovers as you relearn it. It drives the weak-areas list.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime

from sqlalchemy.orm import Session

from app.api.schemas import ConceptMastery, ConceptScore, ModuleProgress, ProgressStats, SectionLearnerState
from app.config import MasteryThresholds, Settings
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


def concept_mastery(session: Session, settings: Settings) -> list[ConceptMastery]:
    """Exponential moving average per concept over quiz answers and card reviews, oldest first."""
    cfg, user_id = settings.review, settings.default_user_id
    questions = {q.id: q for q in content_repo.questions(session)}
    cards = {c.id: c for c in content_repo.flashcards(session)}
    terms = {t.slug: t for t in content_repo.all_terms(session)}

    # (time, tie-break, concepts, value in 0-1)
    events: list[tuple[datetime, int, list[str], float]] = []
    for attempt in learner_repo.attempts(session, user_id):
        for answer in attempt.answers:
            question = questions.get(answer.question_id)
            if question is not None:
                events.append((attempt.submitted_at, answer.id, question.concepts, min(1.0, answer.points)))
    for review in learner_repo.card_reviews(session, user_id):
        card = cards.get(review.card_id)
        if card is not None:
            events.append((review.reviewed_at, review.id, card.concepts, cfg.grade_score[review.grade]))
    events.sort(key=lambda e: (e[0], e[1]))

    score: dict[str, float] = {}
    seen: Counter[str] = Counter()
    last: dict[str, datetime] = {}
    for at, _, concepts, value in events:
        for slug in concepts:
            score[slug] = value if slug not in score else cfg.ema_alpha * value + (1 - cfg.ema_alpha) * score[slug]
            seen[slug] += 1
            last[slug] = at
    return [
        ConceptMastery(
            slug=slug,
            term=terms[slug].term if slug in terms else slug,
            score=round(score[slug], 4),
            observations=seen[slug],
            last_seen_at=last[slug],
            section_id=terms[slug].first_section if slug in terms else None,
        )
        for slug in sorted(score)
    ]


def weak_concepts(mastery: list[ConceptMastery], th: MasteryThresholds) -> list[ConceptMastery]:
    """Concepts with enough evidence and a mastery score under the threshold, weakest first."""
    weak = [c for c in mastery if c.observations >= th.weak_concept_min_answers and c.score < th.weak_concept_score]
    weak.sort(key=lambda c: (c.score, -c.observations, c.slug))
    return weak[: th.weak_concept_limit]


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
