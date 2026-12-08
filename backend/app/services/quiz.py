"""Module quizzes: serve questions, grade and store attempts, report per-concept scores."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.api.schemas import AnswerIn, AnswerOut, AttemptIn, AttemptOut, QuestionOut, QuizOut
from app.config import MasteryThresholds, Settings
from app.errors import ContentNotFoundError, InvalidRequestError
from app.models import ContentModule, ContentQuestion, LearnerQuizAnswer, LearnerQuizAttempt, utcnow
from app.repositories import content as content_repo
from app.repositories import learner as learner_repo
from app.services.mastery import concept_scores


def is_self_graded(q: ContentQuestion) -> bool:
    return q.type == "short_answer" or (q.type == "scenario" and q.options is None)


def _is_index(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def grade(q: ContentQuestion, answer: AnswerIn, thresholds: MasteryThresholds) -> float:
    """Points (0-1) for one answer. Objective questions are graded here; self-graded ones use the learner's
    own grade. A missing response scores 0. Multi-select needs the exact set of correct options."""
    if is_self_graded(q):
        if answer.self_grade is None:
            raise InvalidRequestError(f"{q.id} is self-graded: send self_grade (correct, partial or wrong)")
        if answer.response is None or (isinstance(answer.response, str) and not answer.response.strip()):
            return 0.0  # nothing was answered, so there is nothing to self-grade
        return {"correct": 1.0, "partial": thresholds.partial_credit, "wrong": 0.0}[answer.self_grade]
    if answer.self_grade is not None:
        raise InvalidRequestError(f"{q.id} is graded automatically: do not send self_grade")
    r = answer.response
    if r is None:
        return 0.0
    if q.type in ("single", "scenario"):
        if not _is_index(r):
            raise InvalidRequestError(f"{q.id}: response must be an option index")
        return 1.0 if r == q.answer else 0.0
    if q.type == "multi":
        if not (isinstance(r, list) and all(_is_index(i) for i in r)):
            raise InvalidRequestError(f"{q.id}: response must be a list of option indexes")
        return 1.0 if sorted(set(r)) == sorted(q.answer) else 0.0
    if q.type == "true_false":
        if not isinstance(r, bool):
            raise InvalidRequestError(f"{q.id}: response must be true or false")
        return 1.0 if r is q.answer else 0.0
    raise InvalidRequestError(f"{q.id}: unsupported question type {q.type!r}")


def _require_module(session: Session, module_id: str) -> ContentModule:
    module = content_repo.get_module(session, module_id)
    if module is None:
        raise ContentNotFoundError("module", module_id)
    return module


def get_quiz(session: Session, module_id: str) -> QuizOut:
    module = _require_module(session, module_id)
    questions = [
        QuestionOut(
            id=q.id,
            type=q.type,
            prompt=q.prompt,
            options=q.options,
            answer=q.answer,
            explanation=q.explanation,
            section_ref=q.section_ref,
            concepts=list(q.concepts),
            difficulty=q.difficulty,
            self_graded=is_self_graded(q),
        )
        for q in content_repo.questions(session, module_id)
    ]
    return QuizOut(module_id=module.id, module_title=module.title, questions=questions)


def attempt_out(session: Session, attempt: LearnerQuizAttempt) -> AttemptOut:
    points = {a.question_id: a.points for a in attempt.answers}
    # Practice attempts span modules, so look questions up by the IDs answered rather than by module.
    questions = [q for q in content_repo.questions(session) if q.id in points]
    names = {t.slug: t.term for t in content_repo.all_terms(session)}
    return AttemptOut(
        id=attempt.id,
        module_id=attempt.module_id,
        started_at=attempt.started_at,
        submitted_at=attempt.submitted_at,
        score=attempt.score,
        max_score=attempt.max_score,
        percent=attempt.score / attempt.max_score if attempt.max_score else 0.0,
        answers=[
            AnswerOut(
                question_id=a.question_id,
                response=a.response,
                self_grade=a.self_grade,
                points=a.points,
                correct=a.points >= 1.0,
            )
            for a in attempt.answers
        ],
        concepts=concept_scores(points, questions, names),
    )


def submit_attempt(session: Session, settings: Settings, module_id: str, body: AttemptIn) -> AttemptOut:
    _require_module(session, module_id)
    by_id = {q.id: q for q in content_repo.questions(session, module_id)}
    return store_attempt(session, settings, module_id, by_id, body, f"the {module_id} quiz")


def store_attempt(
    session: Session,
    settings: Settings,
    key: str,
    by_id: dict[str, ContentQuestion],
    body: AttemptIn,
    scope: str,
) -> AttemptOut:
    """Grade the answers against `by_id` (the questions allowed) and store them as one attempt under `key`."""
    seen: set[str] = set()
    answers: list[LearnerQuizAnswer] = []
    for a in body.answers:
        q = by_id.get(a.question_id)
        if q is None:
            raise InvalidRequestError(f"question {a.question_id!r} is not part of {scope}")
        if a.question_id in seen:
            raise InvalidRequestError(f"question {a.question_id!r} answered twice")
        seen.add(a.question_id)
        answers.append(
            LearnerQuizAnswer(
                question_id=q.id,
                response=a.response,
                self_grade=a.self_grade,
                points=grade(q, a, settings.mastery),
            )
        )
    attempt = LearnerQuizAttempt(
        user_id=settings.default_user_id,
        module_id=key,
        started_at=body.started_at,
        submitted_at=utcnow(),
        score=sum(a.points for a in answers),
        max_score=float(len(answers)),
        answers=answers,
    )
    session.add(attempt)
    session.commit()
    return attempt_out(session, attempt)


def list_attempts(session: Session, settings: Settings, module_id: str) -> list[AttemptOut]:
    _require_module(session, module_id)
    return [attempt_out(session, a) for a in learner_repo.attempts(session, settings.default_user_id, module_id)]
