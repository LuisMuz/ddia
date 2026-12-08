"""The concept map endpoint: every term, chapter prerequisites, related-term edges and mastery."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_concept_graph_lists_every_term_and_chapter(client: TestClient) -> None:
    graph = client.get("/api/concepts").json()
    assert [c["id"] for c in graph["chapters"]] == ["ch01", "ch02"]
    ch01, ch02 = graph["chapters"]
    assert ch01["number"] == 1 and ch01["part_number"] == 1 and ch01["available"] is True
    assert ch02["available"] is False
    glossary = {t["slug"] for t in client.get("/api/glossary").json()}
    assert {t["slug"] for t in graph["terms"]} == glossary
    term = graph["terms"][0]
    assert term["module_id"] == "ch01" and term["position"] == 0
    assert term["score"] is None and term["observations"] == 0


def test_concept_graph_edges_are_one_per_pair(client: TestClient) -> None:
    edges = client.get("/api/concepts").json()["edges"]
    assert edges == [{"source": "term-1", "target": "term-2"}]


def test_concept_graph_carries_mastery(client: TestClient) -> None:
    quiz = client.get("/api/quiz/ch01").json()
    question = next(q for q in quiz["questions"] if "term-1" in q["concepts"])
    client.post(
        "/api/quiz/ch01/attempts",
        json={"answers": [{"question_id": question["id"], "skipped": True}], "started_at": None},
    )
    node = next(t for t in client.get("/api/concepts").json()["terms"] if t["slug"] == "term-1")
    assert node["observations"] == 1 and node["score"] == 0.0
