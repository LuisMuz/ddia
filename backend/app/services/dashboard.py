"""Dashboard: progress overall and per part, what to read next, quiz results, weak concepts, recent activity."""

from __future__ import annotations

from collections import defaultdict
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.api.schemas import (
    ActivityItem,
    ContinueReading,
    Dashboard,
    ModuleQuizStat,
    PartProgress,
    SectionLearnerState,
)
from app.config import Settings
from app.models import ContentSection, LearnerQuizAttempt
from app.repositories import content as content_repo
from app.repositories import learner as learner_repo
from app.services.mastery import LearnerSnapshot, concept_scores, stats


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
    module_titles = {s.module_id: s.module.title for s in ordered}
    names = {t.slug: t.term for t in content_repo.all_terms(session)}
    th = settings.mastery
    weak = [
        c
        for c in concept_scores(snap.latest_points, snap.questions, names)
        if c.possible >= th.weak_concept_min_answers and c.score < th.weak_concept_score
    ]
    weak.sort(key=lambda c: (c.score, -c.possible))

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
        continue_reading=_continue_reading(ordered, states),
        quiz=_quiz_stats(attempts, module_titles),
        weak_concepts=weak[: th.weak_concept_limit],
        recent_activity=activity[: settings.limits.recent_activity],
    )
