from __future__ import annotations

from app.content import markdown as md


def test_h2_sections_ignore_headings_in_code_fences() -> None:
    text = "intro\n## A\none\n```\n## not a heading\n```\n## B\ntwo"
    assert [h for h, _ in md.h2_sections(text)] == ["", "A", "B"]


def test_h2_sections_without_preamble() -> None:
    assert [h for h, _ in md.h2_sections("## A\nx\n## B\ny")] == ["A", "B"]


def test_term_links_with_and_without_label() -> None:
    text = "See [[leader-based-replication]] and [[quorum|a quorum]].\n```\n[[in-code]]\n```"
    assert md.term_links(text) == ["leader-based-replication", "quorum"]


def test_has_table() -> None:
    assert md.has_table("| a | b |\n| --- | --- |\n| 1 | 2 |")
    assert md.has_table("a | b\n:--- | ---:\n1 | 2")
    assert not md.has_table("no table here\n---")


def test_counts() -> None:
    text = "```mermaid\ngraph LR\n```\n<details><summary>q</summary>a</details>\n<DETAILS>"
    assert md.count_mermaid(text) == 1
    assert md.count_details(text) == 2


def test_exercises() -> None:
    text = "# Exercises\n## Exercise 1: X\nbody\n## Notes\nn\n## Exercise 2: Y\nbody"
    assert [t for t, _ in md.exercises(text)] == ["Exercise 1: X", "Exercise 2: Y"]
