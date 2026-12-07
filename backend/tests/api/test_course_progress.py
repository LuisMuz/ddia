from __future__ import annotations

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from tests.api.helpers import answers


def test_course_map(client: TestClient) -> None:
    course = client.get("/api/course").json()
    assert course["title"] == "Test Course"
    assert [p["number"] for p in course["parts"]] == [1, 2]
    ch01 = course["parts"][0]["modules"][0]
    ch02 = course["parts"][1]["modules"][0]
    assert ch01["content_status"] == "complete" and ch02["content_status"] == "stub"
    assert [s["available"] for s in ch01["sections"]] == [True, True]
    assert [s["available"] for s in ch02["sections"]] == [False, False]
    assert ch01["sections"][0]["learner"]["status"] == "not_started"
    assert course["progress"] == {
        "sections_total": 4,
        "sections_available": 2,
        "sections_done": 0,
        "sections_mastered": 0,
        "percent_done": 0.0,
    }


def test_module_detail(client: TestClient) -> None:
    module = client.get("/api/modules/ch01").json()
    assert module["question_count"] == 8 and module["flashcard_count"] == 2
    assert len(module["resources"]) == 3 and module["resources"][0]["url"] == "https://example.org/r1"
    assert module["exercises_md"].startswith("# Exercises")
    assert module["learning_objectives"] == ["Understand the test"]
    assert client.get("/api/modules/ch99").status_code == 404


def test_section_detail_and_navigation(client: TestClient) -> None:
    s1 = client.get("/api/sections/ch01.s01").json()
    assert s1["prev"] is None and s1["next"]["id"] == "ch01.s02"
    assert "## Big idea" in s1["body_md"]
    assert [t["slug"] for t in s1["terms"]] == ["term-1"]
    assert s1["terms"][0]["definition"] == "A short definition."
    s2 = client.get("/api/sections/ch01.s02").json()
    assert s2["next"] == {"id": "ch02.s01", "title": "Section 1", "module_id": "ch02", "module_title": "Stub Chapter"}
    stub = client.get("/api/sections/ch02.s01").json()
    assert stub["body_md"] is None
    missing = client.get("/api/sections/ch01.s09")
    assert missing.status_code == 404 and missing.json()["error"]["code"] == "content_not_found"


def test_set_status_and_persistence(client: TestClient, api_settings: Settings) -> None:
    done = client.put("/api/progress/sections/ch01.s01", json={"status": "done"}).json()
    assert done["status"] == "done" and done["completed_at"] and done["first_opened_at"]
    # A fresh app on the same database (like reloading the page) sees the same state.
    with TestClient(create_app(api_settings)) as fresh:
        state = fresh.get("/api/sections/ch01.s01").json()["learner"]
        assert state["status"] == "done"
    back = client.put("/api/progress/sections/ch01.s01", json={"status": "reading"}).json()
    assert back["status"] == "reading" and back["completed_at"] is None
    assert client.put("/api/progress/sections/ch01.s01", json={"status": "finished"}).status_code == 422
    assert client.put("/api/progress/sections/nope", json={"status": "done"}).status_code == 404


def test_visit(client: TestClient) -> None:
    first = client.post("/api/progress/sections/ch01.s02/visit").json()
    assert first["status"] == "reading" and first["last_visited_at"]
    client.put("/api/progress/sections/ch01.s02", json={"status": "done"})
    again = client.post("/api/progress/sections/ch01.s02/visit").json()
    assert again["status"] == "done"  # visiting never un-does a section


def test_section_and_module_mastery(client: TestClient) -> None:
    client.put("/api/progress/sections/ch01.s01", json={"status": "done"})
    # Section 1 questions all correct; section 2 not answered.
    client.post("/api/quiz/ch01/attempts", json={"answers": answers((1,))})
    course = client.get("/api/course").json()
    sections = course["parts"][0]["modules"][0]["sections"]
    assert sections[0]["learner"]["mastered"] is True
    assert sections[0]["learner"]["quiz_score"] == 1.0
    assert sections[1]["learner"]["mastered"] is False
    assert course["parts"][0]["modules"][0]["progress"]["mastered"] is False

    client.put("/api/progress/sections/ch01.s02", json={"status": "done"})
    client.post("/api/quiz/ch01/attempts", json={"answers": answers((1, 2))})
    module = client.get("/api/modules/ch01").json()
    assert module["progress"]["sections_mastered"] == 2
    assert module["progress"]["latest_quiz_score"] == 1.0
    assert module["progress"]["mastered"] is True

    # A worse latest attempt drops module mastery below the 80% threshold.
    client.post("/api/quiz/ch01/attempts", json={"answers": answers((1, 2), correct=False)})
    module = client.get("/api/modules/ch01").json()
    assert module["progress"]["mastered"] is False
    assert module["sections"][0]["learner"]["mastered"] is False


def test_done_without_quiz_is_not_mastered(client: TestClient) -> None:
    state = client.put("/api/progress/sections/ch01.s01", json={"status": "done"}).json()
    assert state["mastered"] is False and state["quiz_score"] is None


def test_section_terms_follow_reading_order() -> None:
    from app.models import ContentTerm
    from app.services.course import _in_reading_order

    terms = [(ContentTerm(slug=s, term=s.title()), "listed") for s in ("alpha", "beta", "gamma")]
    body = "First [[gamma|g]], then [[alpha]]."
    assert [t.slug for t, _ in _in_reading_order(terms, body)] == ["gamma", "alpha", "beta"]
    assert [t.slug for t, _ in _in_reading_order(terms, None)] == ["alpha", "beta", "gamma"]
