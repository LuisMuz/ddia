from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.services.search import fts_query


def test_glossary_list_and_filters(client: TestClient) -> None:
    terms = client.get("/api/glossary").json()
    assert [t["slug"] for t in terms] == ["term-1", "term-2"]
    assert terms[0]["module_id"] == "ch01" and terms[0]["first_section"] == "ch01.s01"
    assert len(client.get("/api/glossary", params={"module": "ch01"}).json()) == 2
    assert client.get("/api/glossary", params={"module": "ch02"}).json() == []
    assert [t["slug"] for t in client.get("/api/glossary", params={"q": "t2"}).json()] == ["term-2"]
    assert client.get("/api/glossary", params={"module": "ch77"}).status_code == 404


def test_term_detail_with_backlinks(client: TestClient) -> None:
    term = client.get("/api/terms/term-1").json()
    assert term["term"] == "Term 1" and term["aliases"] == ["T1"]
    assert [r["slug"] for r in term["related"]] == ["term-2"]
    assert term["appears_in"] == [
        {
            "id": "ch01.s01",
            "title": "Section 1",
            "module_id": "ch01",
            "module_title": "Test Chapter",
            "relation": "listed",
        }
    ]
    assert term["question_count"] == 4
    missing = client.get("/api/terms/nope")
    assert missing.status_code == 404 and missing.json()["error"]["code"] == "unknown_term"


def test_search_sections_terms_questions(client: TestClient) -> None:
    results = client.get("/api/search", params={"q": "takeaway"}).json()["results"]
    assert {r["kind"] for r in results} == {"section"}
    assert "<mark>" in results[0]["snippet_html"]
    term_hits = client.get("/api/search", params={"q": "Term 2", "type": "term"}).json()["results"]
    assert [h["id"] for h in term_hits] == ["term-2"]
    assert client.get("/api/search", params={"q": "T1"}).json()["results"][0]["title"] == "Term 1 (T1)"
    q_hits = client.get("/api/search", params={"q": "Question 5", "type": "question"}).json()["results"]
    assert q_hits[0]["id"] == "ch01.q05" and q_hits[0]["section_id"] == "ch01.s02"
    prefix = client.get("/api/search", params={"q": "defin"}).json()["results"]
    assert any(h["kind"] == "term" for h in prefix)


@pytest.mark.parametrize("query", ['"', "AND OR NOT", "(near", "*", "col:umn", "-x ^y"])
def test_search_never_errors_on_operator_input(client: TestClient, query: str) -> None:
    response = client.get("/api/search", params={"q": query})
    assert response.status_code == 200


def test_fts_query_quotes_tokens() -> None:
    assert fts_query('leader "based" OR') == '"leader" "based" "or"*'
    assert fts_query("  ?! ") is None


def test_search_rejects_empty_and_bad_type(client: TestClient) -> None:
    assert client.get("/api/search", params={"q": ""}).status_code == 422
    assert client.get("/api/search", params={"q": "x", "type": "video"}).status_code == 422


def test_notes_crud_and_search(client: TestClient) -> None:
    empty = client.get("/api/notes/ch01.s01").json()
    assert empty == {"section_id": "ch01.s01", "body_md": "", "created_at": None, "updated_at": None}
    saved = client.put("/api/notes/ch01.s01", json={"body_md": "Quorums need <b>overlap</b> zebra"}).json()
    assert saved["body_md"].startswith("Quorums") and saved["created_at"]
    assert client.get("/api/sections/ch01.s01").json()["learner"]["has_note"] is True

    hits = client.get("/api/search", params={"q": "zebra"}).json()["results"]
    assert [(h["kind"], h["id"]) for h in hits] == [("note", "ch01.s01")]
    assert "&lt;b&gt;" in hits[0]["snippet_html"]  # learner text is escaped
    assert hits[0]["title"] == "Your note on Section 1"

    client.put("/api/notes/ch01.s01", json={"body_md": "replaced text"})
    assert client.get("/api/search", params={"q": "zebra"}).json()["results"] == []

    cleared = client.put("/api/notes/ch01.s01", json={"body_md": "   "}).json()
    assert cleared["body_md"] == "" and cleared["created_at"] is None
    assert client.get("/api/sections/ch01.s01").json()["learner"]["has_note"] is False
    assert client.get("/api/search", params={"q": "replaced", "type": "note"}).json()["results"] == []
    assert client.get("/api/notes/ch09.s01").status_code == 404
