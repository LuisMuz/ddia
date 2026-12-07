"""Builds small, valid content/ trees for tests. A 'complete' module passes every definition-of-done check."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

SECTION_TEMPLATE = """## Big idea

A short framing of [[{term}]] in two sentences.

## Explanation

Explanation in our own words, mentioning [[{term}|the concept]].

```text
## Not a heading: inside a code fence
```

## Diagram

```mermaid
flowchart LR
  A --> B
```

## Trade-offs

| Option | Pro | Con |
| --- | --- | --- |
| A | fast | fragile |

## In real systems

PostgreSQL does this.

## Pitfalls and misconceptions

A common mistake.

## Interview angle

Sample question: how would you design it?

## Check yourself

<details><summary>Question one?</summary>Answer one.</details>

<details><summary>Question two?</summary>Answer two.</details>

## Read in the book

pp. {start}–{end}
"""

EXERCISES = """# Exercises

## Exercise 1: Build a tiny thing

Goal: build it. Steps: do it. Hints: think about it.

<details><summary>Solution outline</summary>Outline.</details>

## Exercise 2: Simulate a thing

Goal: simulate it. Hints: use two processes.

<details><summary>Solution outline</summary>Outline.</details>
"""


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def module_json(status: str = "complete", n_sections: int = 2) -> dict[str, Any]:
    sections = []
    for i in range(1, n_sections + 1):
        start = 2 + (i - 1) * 4
        sections.append(
            {
                "id": f"ch01.s{i:02d}",
                "title": f"Section {i}",
                "book_pages": [start, start + 4],
                "file": f"sections/{i:02d}-section-{i}.md",
                "estimated_minutes": 15,
                "covers": [f"Section {i}"],
                "terms": [] if status == "stub" else [f"term-{i}"],
                "key_takeaways": [] if status == "stub" else [f"Takeaway {i}"],
            }
        )
    return {
        "id": "ch01",
        "part": 1,
        "order": 1,
        "title": "Test Chapter",
        "slug": "test-chapter",
        "book_pages": [1, 20],
        "content_status": status,
        "summary": "" if status == "stub" else "A summary in our own words.",
        "learning_objectives": [] if status == "stub" else ["Understand the test"],
        "prerequisites": [],
        "sections": sections,
    }


def questions(n_sections: int = 2) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    kinds: list[dict[str, Any]] = [
        {"type": "single", "options": ["a", "b", "c"], "answer": 1, "difficulty": 1},
        {"type": "scenario", "options": ["x", "y"], "answer": 0, "difficulty": 2},
        {"type": "true_false", "answer": True, "difficulty": 3},
        {"type": "scenario", "answer": "A model answer.", "difficulty": 3},
    ]
    n = 0
    for i in range(1, n_sections + 1):
        for kind in kinds:
            n += 1
            out.append(
                {
                    "id": f"ch01.q{n:02d}",
                    "prompt": f"Question {n}?",
                    "explanation": "Because.",
                    "section_ref": f"ch01.s{i:02d}",
                    "concepts": [f"term-{i}"],
                    **kind,
                }
            )
    return out


def build_content(root: Path, status: str = "complete", n_sections: int = 2) -> Path:
    """Write a content/ tree with one part and one module (ch01). Returns root."""
    write_json(
        root / "course.json",
        {
            "id": "ddia",
            "title": "Test Course",
            "author": "Tester",
            "edition": "test",
            "page_numbers": "test pages",
            "parts": [{"number": 1, "title": "Part One", "intro_pages": [1, 1], "modules": ["ch01"]}],
        },
    )
    mdir = root / "modules" / "ch01-test-chapter"
    module = module_json(status, n_sections)
    write_json(mdir / "module.json", module)
    write_json(root / "id-migrations.json", {"migrations": []})
    if status == "stub":
        return root
    for i, s in enumerate(module["sections"], start=1):
        path = mdir / s["file"]
        path.parent.mkdir(parents=True, exist_ok=True)
        start, end = s["book_pages"]
        path.write_text(SECTION_TEMPLATE.format(term=f"term-{i}", start=start, end=end), encoding="utf-8")
        write_json(
            root / "glossary" / f"term-{i}.json",
            {
                "slug": f"term-{i}",
                "term": f"Term {i}",
                "aliases": [f"T{i}"],
                "definition": "A short definition.",
                "related": [f"term-{j}" for j in range(1, n_sections + 1) if j != i],
                "first_section": s["id"],
            },
        )
    write_json(mdir / "quiz.json", questions(n_sections))
    write_json(
        mdir / "flashcards.json",
        [
            {
                "id": f"ch01.f{i:02d}",
                "front": f"What is term {i}?",
                "back": "It is a term.",
                "concepts": [f"term-{i}"],
                "section_ref": f"ch01.s{i:02d}",
            }
            for i in range(1, n_sections + 1)
        ],
    )
    (mdir / "exercises.md").write_text(EXERCISES, encoding="utf-8")
    write_json(
        mdir / "resources.json",
        {
            "resources": [
                {
                    "title": f"Resource {i}",
                    "url": f"https://example.org/r{i}",
                    "kind": "article",
                    "why": "Useful.",
                    "section_refs": ["ch01.s01"],
                    "verified_on": "2026-12-06",
                }
                for i in range(1, 4)
            ],
            "resources_todo": [{"title": "A paper to find", "kind": "paper", "author": "Someone"}],
        },
    )
    return root


def edit_json(path: Path, fn: Any) -> None:
    data = json.loads(path.read_text(encoding="utf-8"))
    result = fn(data)
    write_json(path, data if result is None else result)


def add_stub_module(root: Path, module_id: str = "ch02", part: int = 2) -> None:
    """Add a stub-only module in a new part (for course-map, navigation and per-part progress tests)."""
    order = int(module_id[2:])
    data = module_json("stub", 2)
    data.update(id=module_id, part=part, order=order, title="Stub Chapter", slug="stub-chapter", book_pages=[30, 50])
    for i, s in enumerate(data["sections"], start=1):
        s["id"] = f"{module_id}.s{i:02d}"
        s["book_pages"] = [30 + i, 34 + i]
    write_json(root / "modules" / f"{module_id}-stub-chapter" / "module.json", data)
    edit_json(
        root / "course.json",
        lambda c: c["parts"].append({"number": part, "title": "Part Two", "intro_pages": None, "modules": [module_id]}),
    )
