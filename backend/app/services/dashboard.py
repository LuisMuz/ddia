"""Dashboard: progress, what to study next, reviews due, quiz results, weak concepts, recent activity.

"Study next" puts retrieval before new reading: due reviews first, then the weakest concept, then new cards, and
only then the next section to read.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.api.schemas import (
    ActivityItem,
    ConceptMastery,
    ContinueReading,
    Dashboard,
    ModuleQuizStat,
    PartProgress,
    ReviewCounts,
    SectionLearnerState,
    StudyNext,
)
from app.config import Settings
from app.models import ContentSection, LearnerQuizAttempt
from app.repositories import content as content_repo
from app.repositories import learner as learner_repo
from app.services import review as review_service
from app.services.mastery import LearnerSnapshot, concept_mastery, stats, weak_concepts
from app.services.practice import TITLES as PRACTICE_TITLES


def _plural(n: int, word: str) -> str:
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


def _study_next(review: ReviewCounts, weak: list[ConceptMastery], reading: ContinueReading | None) -> StudyNext | None:
    if review.due:
        return StudyNext(
            kind="review",
            title=f"Review {_plural(review.due, 'card')}",
            detail="These cards are due. Recalling them now, before they fade, is what makes them stick.",
        )
    if weak:
        c = weak[0]
        return StudyNext(
            kind="weak_concept",
            title=c.term,
            detail=f"Your weakest concept, at {round(c.score * 100)}%. Reread where it is taught, then test yourself.",
            section_id=c.section_id,
            term_slug=c.slug,
        )
    if review.new:
        return StudyNext(
            kind="review",
            title=f"Learn {_plural(review.new, 'new card')}",
            detail="Cards from the sections you have finished, ready for their first review.",
        )
    if reading:
        return StudyNext(
            kind="read",
            title=reading.title,
            detail=f"{reading.module_title}. Nothing to review yet, so keep reading.",
            section_id=reading.id,
        )
    return None


def _continue_reading(ordered: list[ContentSection], states: dict[str, SectionLearnerState]) -> ContinueReading | None:
    def ref(s: ContentSection, reason: str) -> ContinueReading:
        return ContinueReading(
            id=s.id,
            title=s.title,
            module_id=s.module_id,
            module_title=s.module.title,
            status=states[s.id].status,
            reason=reason,
        )

    visited = [s for s in ordered if states[s.id].last_visited_at and states[s.id].status != "done"]
    if visited:
        latest = max(visited, key=lambda s: states[s.id].last_visited_at or datetime.min.replace(tzinfo=UTC))
        return ref(latest, "last_visited")
    for s in ordered:
        if s.body_md is not None and states[s.id].status != "done":
            return ref(s, "next_up")
    return None


def _quiz_stats(attempts: list[LearnerQuizAttempt], titles: dict[str, str]) -> list[ModuleQuizStat]:
    by_module: dict[str, list[float]] = defaultdict(list)
    for a in attempts:  # newest first
        if a.max_score > 0:
            by_module[a.module_id].append(a.score / a.max_score)
    return [
        ModuleQuizStat(
            module_id=mid,
            module_title=titles.get(mid, mid),
            attempts=len(scores),
            latest_score=scores[0],
            best_score=max(scores),
            average_score=sum(scores) / len(scores),
        )
        for mid, scores in sorted(by_module.items())
    ]


def dashboard(session: Session, settings: Settings) -> Dashboard:
    user_id = settings.default_user_id
    snap = LearnerSnapshot.load(session, user_id, settings.mastery)
    ordered = content_repo.sections_in_course_order(session)
    states = {s.id: snap.section_state(s) for s in ordered}
    titles = {s.id: s.title for s in ordered}
    module_of = {s.id: s.module_id for s in ordered}

    parts = []
    for part in content_repo.parts_with_modules(session):
        secs = [s for m in part.modules for s in m.sections]
        parts.append(
            PartProgress(
                number=part.number,
                title=part.title,
                progress=stats([states[s.id] for s in secs], sum(s.body_md is not None for s in secs)),
            )
        )

    attempts = learner_repo.attempts(session, user_id)
    module_titles = {s.module_id: s.module.title for s in ordered} | PRACTICE_TITLES
    weak = weak_concepts(concept_mastery(session, settings), settings.mastery)
    due, new, reviewed_today = review_service.counts(session, settings)
    review = ReviewCounts(due=due, new=new, reviewed_today=reviewed_today)
    reading = _continue_reading(ordered, states)

    activity: list[ActivityItem] = []
    for sid, row in snap.progress.items():
        if row.completed_at and row.status == "done":
            activity.append(
                ActivityItem(
                    kind="section_done",
                    at=row.completed_at,
                    title=titles.get(sid, sid),
                    ref_id=sid,
                    module_id=module_of.get(sid),
                )
            )
        if row.last_visited_at:
            activity.append(
                ActivityItem(
                    kind="section_visited",
                    at=row.last_visited_at,
                    title=titles.get(sid, sid),
                    ref_id=sid,
                    module_id=module_of.get(sid),
                )
            )
    for a in attempts:
        activity.append(
            ActivityItem(
                kind="quiz_attempt",
                at=a.submitted_at,
                title=module_titles.get(a.module_id, a.module_id),
                ref_id=str(a.id),
                module_id=a.module_id,
                detail=f"{a.score:g} / {a.max_score:g}",
            )
        )
    for note in learner_repo.notes(session, user_id):
        activity.append(
            ActivityItem(
                kind="note_saved",
                at=note.updated_at,
                title=titles.get(note.section_id, note.section_id),
                ref_id=note.section_id,
                module_id=module_of.get(note.section_id),
            )
        )
    activity.sort(key=lambda item: item.at, reverse=True)

    return Dashboard(
        overall=stats(list(states.values()), sum(s.body_md is not None for s in ordered)),
        parts=parts,
        continue_reading=reading,
        study_next=_study_next(review, weak, reading),
        review=review,
        quiz=_quiz_stats(attempts, module_titles),
        weak_concepts=weak,
        recent_activity=activity[: settings.limits.recent_activity],
    )
