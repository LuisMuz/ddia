"""Practice across chapters: interleaved mixed practice, a final exam and an interview drill.

Sets are drawn with a seeded RNG, so the same seed gives the same set. Attempts are stored like module quiz
attempts, keyed by the mode ("mixed", "exam" or "drill") instead of a module ID, so they feed section mastery
and the concept mastery model the same way.
"""

from __future__ import annotations

import random
import re
from collections.abc import Callable

from sqlalchemy.orm import Session

from app.api.schemas import AttemptIn, AttemptOut, PracticeMode, PracticeQuestion, PracticeSet
from app.config import Settings
from app.errors import ContentNotFoundError
from app.models import ContentQuestion
from app.repositories import content as content_repo
from app.repositories import learner as learner_repo
from app.services import quiz as quiz_service
from app.services.mastery import concept_mastery

TITLES: dict[str, str] = {"mixed": "Mixed practice", "exam": "Final exam", "drill": "Interview drill"}
_ANGLE = re.compile(r"^## Interview angle[ \t]*\n(.*?)(?=^## |\Z)", re.MULTILINE | re.DOTALL)


def interview_angle(body_md: str | None) -> str | None:
    match = _ANGLE.search(body_md or "")
    return match.group(1).strip() or None if match else None


def _priority(settings: Settings, session: Session) -> Callable[[ContentQuestion], int]:
    """Weak concepts first, then concepts never practised, then practised ones, strong ones last."""
    th = settings.mastery
    scores = {m.slug: m.score for m in concept_mastery(session, settings)}

    def rank(q: ContentQuestion) -> int:
        ranks = [
            1
            if slug not in scores
            else 0
            if scores[slug] < th.weak_concept_score
            else 2
            if scores[slug] < th.module_quiz_score
            else 3
            for slug in q.concepts
        ]
        return min(ranks, default=1)

    return rank


def _interleave(by_module: dict[str, list[ContentQuestion]], count: int) -> list[ContentQuestion]:
    """Take one question from each chapter in turn, so no chapter dominates a short set."""
    picked: list[ContentQuestion] = []
    queues = [list(qs) for qs in by_module.values() if qs]
    while queues and len(picked) < count:
        for queue in list(queues):
            if len(picked) == count:
                break
            picked.append(queue.pop(0))
            if not queue:
                queues.remove(queue)
    return picked


def _exam_picks(questions: list[ContentQuestion], per_chapter: int, rng: random.Random) -> list[ContentQuestion]:
    """One question per difficulty level where possible, then any others, auto-graded only."""
    pool = [q for q in questions if not quiz_service.is_self_graded(q)]
    rng.shuffle(pool)
    picked: list[ContentQuestion] = []
    for level in (1, 2, 3):
        match = next((q for q in pool if q.difficulty == level and q not in picked), None)
        if match is not None and len(picked) < per_chapter:
            picked.append(match)
    picked += [q for q in pool if q not in picked][: per_chapter - len(picked)]
    return picked


def practice_set(
    session: Session,
    settings: Settings,
    mode: PracticeMode,
    modules: list[str] | None = None,
    count: int | None = None,
    seed: int | None = None,
) -> PracticeSet:
    cfg = settings.practice
    seed = seed if seed is not None else random.SystemRandom().randrange(1, 2**31)
    rng = random.Random(seed)

    all_questions = content_repo.questions(session)
    with_questions = sorted({q.module_id for q in all_questions})
    for module_id in modules or []:
        if module_id not in with_questions:
            raise ContentNotFoundError("module", module_id)
    if mode == "exam" or modules:
        chosen = modules if modules and mode != "exam" else with_questions
    else:
        progress = learner_repo.progress_map(session, settings.default_user_id)
        studied = sorted({sid.split(".", 1)[0] for sid, p in progress.items() if p.status == "done"})
        chosen = [m for m in studied if m in with_questions] or with_questions

    rank = _priority(settings, session)
    by_module: dict[str, list[ContentQuestion]] = {m: [] for m in chosen}
    for q in all_questions:
        if q.module_id in by_module and (mode != "drill" or quiz_service.is_self_graded(q)):
            by_module[q.module_id].append(q)
    for qs in by_module.values():
        tie = {q.id: rng.random() for q in qs}
        qs.sort(key=lambda q: (rank(q), q.type != "scenario" if mode == "drill" else 0, tie[q.id]))

    if mode == "exam":
        picked = [q for m in chosen for q in _exam_picks(by_module[m], cfg.exam_per_chapter, rng)]
        minutes: int | None = cfg.exam_minutes
    else:
        default = cfg.drill_count if mode == "drill" else cfg.mixed_count
        picked = _interleave(by_module, min(count or default, cfg.max_count))
        minutes = cfg.drill_minutes_per_question * len(picked) if mode == "drill" else None
    rng.shuffle(picked)

    sections = {s.id: s for s in content_repo.sections_in_course_order(session)}
    out: list[PracticeQuestion] = []
    for q in picked:
        section = sections.get(q.section_ref)
        out.append(
            PracticeQuestion(
                id=q.id,
                type=q.type,
                prompt=q.prompt,
                options=q.options,
                answer=q.answer,
                explanation=q.explanation,
                section_ref=q.section_ref,
                concepts=list(q.concepts),
                difficulty=q.difficulty,
                self_graded=quiz_service.is_self_graded(q),
                module_id=q.module_id,
                module_title=section.module.title if section else q.module_id,
                section_title=section.title if section else q.section_ref,
                interview_angle=interview_angle(section.body_md if section else None) if mode == "drill" else None,
            )
        )
    return PracticeSet(
        mode=mode,
        title=TITLES[mode],
        seed=seed,
        reveal="end" if mode == "exam" else "each",
        minutes=minutes,
        modules=list(chosen),
        questions=out,
    )


def submit(session: Session, settings: Settings, mode: PracticeMode, body: AttemptIn) -> AttemptOut:
    by_id = {q.id: q for q in content_repo.questions(session)}
    return quiz_service.store_attempt(session, settings, mode, by_id, body, TITLES[mode].lower())


def attempts(session: Session, settings: Settings, mode: PracticeMode) -> list[AttemptOut]:
    return [
        quiz_service.attempt_out(session, a) for a in learner_repo.attempts(session, settings.default_user_id, mode)
    ]
