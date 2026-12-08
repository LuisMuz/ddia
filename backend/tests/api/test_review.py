"""Spaced repetition (SM-2 over the review log) and the concept mastery model."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from app.config import ReviewSettings, Settings
from app.db import session_scope
from app.services import review as review_service
from app.services.review import apply_review, new_state
from tests.api.helpers import answers

CFG = ReviewSettings()
T0 = datetime(2026, 1, 1, 12, tzinfo=UTC)


def _run(grades: list[str]) -> review_service.CardState:
    state = new_state("c", CFG)
    at = T0
    for g in grades:
        state = apply_review(state, g, at, CFG)  # type: ignore[arg-type]
        at = state.due_at or at
    return state


def test_sm2_intervals_grow_by_the_ease() -> None:
    assert [_run(["good"] * n).interval_days for n in (1, 2, 3, 4)] == [1, 6, 15, 38]
    assert _run(["good"] * 3).ease == 2.5  # quality 4 leaves the ease unchanged


def test_sm2_grades_change_the_ease() -> None:
    assert _run(["easy"]).ease == 2.6
    assert _run(["hard"]).ease == 2.36
    assert _run(["hard"] * 20).ease == CFG.min_ease  # never below the floor


def test_sm2_lapse_restarts_the_card_but_keeps_the_ease() -> None:
    before = _run(["easy", "easy", "easy"])
    after = apply_review(before, "again", T0, CFG)
    assert (after.repetitions, after.interval_days, after.lapses) == (0, 1, 1)
    assert after.ease == before.ease
    assert after.due_at == T0 + timedelta(days=1)


def test_queue_unlocks_cards_from_done_sections(client: TestClient) -> None:
    q = client.get("/api/review/due").json()
    assert q["cards"] == [] and q["unlocked_new"] == 0
    client.put("/api/progress/sections/ch01.s01", json={"status": "done"})
    q = client.get("/api/review/due").json()
    assert [(c["id"], c["kind"]) for c in q["cards"]] == [("ch01.f01", "new")]
    assert q["cards"][0]["next_interval_days"] == {"again": 1, "hard": 1, "good": 1, "easy": 1}

    out = client.post("/api/review/ch01.f01", json={"grade": "good"})
    assert out.status_code == 201
    assert out.json()["interval_days"] == 1 and out.json()["repetitions"] == 1
    q = client.get("/api/review/due").json()
    assert q["cards"] == [] and q["reviewed_today"] == 1
    assert q["next_due_at"] == out.json()["due_at"]


def test_cards_fall_due_and_come_back_first(client: TestClient, api_settings: Settings) -> None:
    for sid in ("ch01.s01", "ch01.s02"):
        client.put(f"/api/progress/sections/{sid}", json={"status": "done"})
    client.post("/api/review/ch01.f01", json={"grade": "good"})
    later = datetime.now(UTC) + timedelta(days=1, minutes=1)
    with session_scope(client.app.state.session_factory) as session:  # type: ignore[attr-defined]
        q = review_service.queue(session, api_settings, now=later)
    assert [(c.id, c.kind) for c in q.cards] == [("ch01.f01", "review"), ("ch01.f02", "new")]
    assert q.cards[0].next_interval_days["good"] == 6


def test_new_cards_respect_the_daily_limit(client: TestClient, api_settings: Settings) -> None:
    for sid in ("ch01.s01", "ch01.s02"):
        client.put(f"/api/progress/sections/{sid}", json={"status": "done"})
    one_a_day = replace(api_settings, review=replace(api_settings.review, new_cards_per_day=1))
    with session_scope(client.app.state.session_factory) as session:  # type: ignore[attr-defined]
        assert review_service.queue(session, one_a_day).new_count == 1
        review_service.record(session, one_a_day, "ch01.f01", "good")
        q = review_service.queue(session, one_a_day)
    assert (q.new_count, q.unlocked_new) == (0, 1)


def test_review_errors(client: TestClient) -> None:
    assert client.post("/api/review/ch99.f01", json={"grade": "good"}).status_code == 404
    assert client.post("/api/review/ch01.f01", json={"grade": "perfect"}).status_code == 422


def test_card_reviews_move_concept_mastery(client: TestClient) -> None:
    # Section 2's questions all wrong: term-2 starts at 0 and is weak.
    client.post("/api/quiz/ch01/attempts", json={"answers": answers((1,)) + answers((2,), correct=False)})
    dash = client.get("/api/dashboard").json()
    assert [c["slug"] for c in dash["weak_concepts"]] == ["term-2"]
    assert dash["weak_concepts"][0]["section_id"] == "ch01.s02"
    assert dash["study_next"]["kind"] == "weak_concept" and dash["study_next"]["term_slug"] == "term-2"
    # EMA with alpha 0.3 over "easy" (1.0) reviews: 0.3, 0.51, 0.657 -> above the 0.6 threshold after three.
    for expected_weak in (True, True, False):
        client.post("/api/review/ch01.f02", json={"grade": "easy"})
        weak = [c["slug"] for c in client.get("/api/dashboard").json()["weak_concepts"]]
        assert ("term-2" in weak) is expected_weak


def test_study_next_puts_reviews_before_reading(client: TestClient) -> None:
    dash = client.get("/api/dashboard").json()
    assert dash["study_next"]["kind"] == "read" and dash["review"] == {"due": 0, "new": 0, "reviewed_today": 0}
    client.put("/api/progress/sections/ch01.s01", json={"status": "done"})
    dash = client.get("/api/dashboard").json()
    assert dash["review"]["new"] == 1
    assert dash["study_next"] == {
        "kind": "review",
        "title": "Learn 1 new card",
        "detail": "Cards from the sections you have finished, ready for their first review.",
        "section_id": None,
        "term_slug": None,
    }
