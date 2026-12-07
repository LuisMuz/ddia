from __future__ import annotations

import json
from typing import Any

import pytest
from pydantic import ValidationError

from app.content.schemas import GlossaryTerm, Module, Question, ResourcesFile
from tests.factory import module_json

BASE_Q: dict[str, Any] = {
    "id": "ch01.q01",
    "type": "single",
    "prompt": "Which?",
    "options": ["a", "b"],
    "answer": 1,
    "explanation": "Because.",
    "section_ref": "ch01.s01",
    "concepts": ["term-1"],
    "difficulty": 2,
}


def q(**overrides: Any) -> Question:
    return Question.model_validate_json(json.dumps({**BASE_Q, **overrides}))


@pytest.mark.parametrize(
    "overrides",
    [
        {},
        {"type": "multi", "options": ["a", "b", "c"], "answer": [0, 2]},
        {"type": "true_false", "options": None, "answer": False},
        {"type": "short_answer", "options": None, "answer": "Model answer."},
        {"type": "scenario", "answer": 0},
        {"type": "scenario", "options": None, "answer": "Open model answer."},
    ],
)
def test_valid_question_shapes(overrides: dict[str, Any]) -> None:
    q(**overrides)


@pytest.mark.parametrize(
    "overrides",
    [
        {"answer": True},  # bool is not an option index
        {"answer": 2},  # out of range
        {"answer": "1"},  # strict: no string coercion
        {"options": ["only one"]},
        {"type": "multi", "answer": [0, 0]},
        {"type": "multi", "answer": []},
        {"type": "true_false"},  # options not allowed, answer must be bool
        {"type": "short_answer", "options": None, "answer": ""},
        {"type": "scenario", "options": None, "answer": 1},
        {"difficulty": 4},
        {"concepts": []},
        {"id": "ch1.q1"},
        {"section_ref": "ch01.x01"},
        {"unexpected": "key"},
    ],
)
def test_invalid_questions_rejected(overrides: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        q(**overrides)


def test_self_graded_flag() -> None:
    assert q(type="short_answer", options=None, answer="x").self_graded
    assert q(type="scenario", options=None, answer="x").self_graded
    assert not q(type="scenario", answer=0).self_graded
    assert not q().self_graded


def test_module_sections_must_be_sequential() -> None:
    data = module_json()
    data["sections"][1]["id"] = "ch01.s03"
    with pytest.raises(ValidationError, match=r"expected 'ch01\.s02'"):
        Module.model_validate_json(json.dumps(data))


def test_module_section_file_must_match_position() -> None:
    data = module_json()
    data["sections"][0]["file"] = "sections/02-wrong.md"
    with pytest.raises(ValidationError, match=r"must start with 'sections/01-'"):
        Module.model_validate_json(json.dumps(data))


def test_non_stub_module_needs_summary() -> None:
    data = module_json("draft")
    data["summary"] = "  "
    with pytest.raises(ValidationError, match="summary is required"):
        Module.model_validate_json(json.dumps(data))


def test_page_range_must_be_ordered() -> None:
    data = module_json()
    data["book_pages"] = [20, 1]
    with pytest.raises(ValidationError, match="invalid page range"):
        Module.model_validate_json(json.dumps(data))


def test_term_slug_must_be_kebab_case() -> None:
    with pytest.raises(ValidationError):
        GlossaryTerm.model_validate_json(
            json.dumps({"slug": "Bad_Slug", "term": "x", "definition": "d", "first_section": "ch01.s01"})
        )


def test_resource_requires_verified_url_and_date() -> None:
    good = {"title": "t", "url": "https://example.org", "kind": "paper", "why": "w", "verified_on": "2026-12-06"}
    ResourcesFile.model_validate_json(json.dumps({"resources": [good]}))
    for bad in ({**good, "url": "not a url"}, {k: v for k, v in good.items() if k != "verified_on"}):
        with pytest.raises(ValidationError):
            ResourcesFile.model_validate_json(json.dumps({"resources": [bad]}))
