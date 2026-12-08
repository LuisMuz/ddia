"""Practice across chapters: set selection, seeds, the exam's shape, drills and stored attempts."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.services.practice import interview_angle


def test_mixed_set_is_repeatable_by_seed(client: TestClient) -> None:
    first = client.get("/api/practice/mixed", params={"count": 3, "seed": 7}).json()
    again = client.get("/api/practice/mixed", params={"count": 3, "seed": 7}).json()
    assert first["mode"] == "mixed" and first["title"] == "Mixed practice" and first["reveal"] == "each"
    assert first["seed"] == 7 and first["modules"] == ["ch01"]
    assert [q["id"] for q in first["questions"]] == [q["id"] for q in again["questions"]]
    assert len(first["questions"]) == 3
    question = first["questions"][0]
    assert question["module_title"] == "Test Chapter" and question["section_title"] == "Section 1"
    assert question["interview_angle"] is None


def test_exam_reveals_at_the_end_and_uses_auto_graded_questions(client: TestClient) -> None:
    exam = client.get("/api/practice/exam").json()
    assert exam["reveal"] == "end" and exam["minutes"] == 60
    assert exam["questions"], "the test chapter has auto-graded questions"
    assert all(not q["self_graded"] for q in exam["questions"])
    assert len(exam["questions"]) <= 3


def test_drill_uses_open_questions_only(client: TestClient) -> None:
    drill = client.get("/api/practice/drill").json()
    assert drill["questions"] and all(q["self_graded"] for q in drill["questions"])
    assert drill["minutes"] == 4 * len(drill["questions"])


def test_practice_rejects_unknown_modes_chapters_and_counts(client: TestClient) -> None:
    assert client.get("/api/practice/sprint").status_code == 422
    assert client.get("/api/practice/mixed", params={"modules": "ch77"}).status_code == 404
    assert client.get("/api/practice/mixed", params={"count": 0}).status_code == 422


def test_practice_attempts_are_stored_by_mode(client: TestClient) -> None:
    questions = client.get("/api/practice/mixed", params={"count": 2, "seed": 1}).json()["questions"]
    answers = [
        {"question_id": q["id"], "response": None, "self_grade": "correct" if q["self_graded"] else None}
        for q in questions
    ]
    r = client.post("/api/practice/mixed/attempts", json={"answers": answers})
    assert r.status_code == 201
    attempt = r.json()
    assert attempt["module_id"] == "mixed" and attempt["max_score"] == 2 and attempt["concepts"]
    assert [a["id"] for a in client.get("/api/practice/mixed/attempts").json()] == [attempt["id"]]
    assert client.get("/api/practice/exam/attempts").json() == []
    bad = client.post("/api/practice/mixed/attempts", json={"answers": [{"question_id": "nope"}]})
    assert bad.status_code == 422
    quiz = next(q for q in client.get("/api/dashboard").json()["quiz"] if q["module_id"] == "mixed")
    assert quiz["module_title"] == "Mixed practice"


def test_interview_angle_is_read_from_the_section() -> None:
    body = "## Pitfalls\n\nx\n\n## Interview angle\n\nExplain quorums.\n\n## Check yourself\n\ny"
    assert interview_angle(body) == "Explain quorums."
    assert interview_angle("## Interview angle\n\nLast section.") == "Last section."
    assert interview_angle("no heading") is None and interview_angle(None) is None
