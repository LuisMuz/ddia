from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.api.schemas import AnswerIn
from app.config import MasteryThresholds
from app.errors import InvalidRequestError
from app.models import ContentQuestion
from app.services.quiz import grade
from tests.api.helpers import answers


def test_get_quiz(client: TestClient) -> None:
    quiz = client.get("/api/quiz/ch01").json()
    assert quiz["module_title"] == "Test Chapter"
    assert len(quiz["questions"]) == 8
    self_graded = {q["id"] for q in quiz["questions"] if q["self_graded"]}
    assert self_graded == {"ch01.q04", "ch01.q08"}
    assert client.get("/api/quiz/ch02").json()["questions"] == []
    assert client.get("/api/quiz/ch55").status_code == 404


def test_submit_all_correct(client: TestClient) -> None:
    response = client.post("/api/quiz/ch01/attempts", json={"answers": answers()})
    assert response.status_code == 201
    attempt = response.json()
    assert attempt["score"] == 8 and attempt["max_score"] == 8 and attempt["percent"] == 1.0
    assert all(a["correct"] for a in attempt["answers"])
    assert [(c["slug"], c["score"]) for c in attempt["concepts"]] == [("term-1", 1.0), ("term-2", 1.0)]


def test_partial_credit_and_wrong_answers(client: TestClient) -> None:
    body = answers((1,), correct=False)
    body[3]["self_grade"] = "partial"
    attempt = client.post("/api/quiz/ch01/attempts", json={"answers": body}).json()
    assert attempt["score"] == 0.5 and attempt["max_score"] == 4
    assert attempt["concepts"] == [{"slug": "term-1", "term": "Term 1", "earned": 0.5, "possible": 4.0, "score": 0.125}]


def test_skipped_response_scores_zero(client: TestClient) -> None:
    attempt = client.post("/api/quiz/ch01/attempts", json={"answers": [{"question_id": "ch01.q01"}]}).json()
    assert attempt["score"] == 0 and attempt["answers"][0]["response"] is None


@pytest.mark.parametrize(
    ("answer", "message"),
    [
        ({"question_id": "ch01.q04", "response": "text"}, "self-graded"),
        ({"question_id": "ch01.q01", "response": 1, "self_grade": "correct"}, "graded automatically"),
        ({"question_id": "ch01.q99", "response": 1}, "not part of"),
        ({"question_id": "ch01.q01", "response": "1"}, "option index"),
        ({"question_id": "ch01.q01", "response": True}, "option index"),
        ({"question_id": "ch01.q03", "response": 1}, "true or false"),
    ],
)
def test_invalid_answers_rejected(client: TestClient, answer: dict[str, Any], message: str) -> None:
    response = client.post("/api/quiz/ch01/attempts", json={"answers": [answer]})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_request"
    assert message in response.json()["error"]["message"]


def test_duplicate_and_empty_submissions_rejected(client: TestClient) -> None:
    dup = [{"question_id": "ch01.q01", "response": 1}] * 2
    assert client.post("/api/quiz/ch01/attempts", json={"answers": dup}).status_code == 422
    assert client.post("/api/quiz/ch01/attempts", json={"answers": []}).status_code == 422
    assert client.post("/api/quiz/ch55/attempts", json={"answers": answers()}).status_code == 404


def test_attempt_history_newest_first(client: TestClient) -> None:
    client.post("/api/quiz/ch01/attempts", json={"answers": answers(correct=False)})
    client.post("/api/quiz/ch01/attempts", json={"answers": answers()})
    history = client.get("/api/quiz/ch01/attempts").json()
    assert [a["percent"] for a in history] == [1.0, 0.0]
    assert client.get("/api/quiz/ch02/attempts").json() == []


def _q(**kw: Any) -> ContentQuestion:
    return ContentQuestion(id="ch01.q01", options=["a", "b", "c"], **kw)


def test_grade_multi_needs_exact_set() -> None:
    q = _q(type="multi", answer=[0, 2])
    th = MasteryThresholds()
    assert grade(q, AnswerIn(question_id=q.id, response=[2, 0]), th) == 1.0
    assert grade(q, AnswerIn(question_id=q.id, response=[0]), th) == 0.0
    assert grade(q, AnswerIn(question_id=q.id, response=[0, 1, 2]), th) == 0.0
    with pytest.raises(InvalidRequestError):
        grade(q, AnswerIn(question_id=q.id, response=1), th)


def test_grade_short_answer_uses_self_grade() -> None:
    q = ContentQuestion(id="ch01.q01", type="short_answer", options=None, answer="model")
    th = MasteryThresholds(partial_credit=0.25)
    assert grade(q, AnswerIn(question_id=q.id, response="x", self_grade="partial"), th) == 0.25


def test_self_grade_without_a_response_scores_zero() -> None:
    q = ContentQuestion(id="ch01.q01", type="short_answer", options=None, answer="model")
    th = MasteryThresholds()
    assert grade(q, AnswerIn(question_id=q.id, response=None, self_grade="correct"), th) == 0.0
    assert grade(q, AnswerIn(question_id=q.id, response="  ", self_grade="partial"), th) == 0.0
