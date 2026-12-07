from __future__ import annotations

import shutil
from pathlib import Path

from app.content.issues import Report
from app.content.validator import validate_dir
from tests.factory import build_content, edit_json

MOD = Path("modules/ch01-test-chapter")


def codes(report: Report, severity: str) -> set[str]:
    return {i.code for i in report.issues if i.severity == severity}


def test_complete_fixture_is_clean(content_dir: Path) -> None:
    _, report = validate_dir(content_dir)
    assert report.issues == []
    assert report.ok(strict=True)


def test_stub_module_is_clean(tmp_path: Path) -> None:
    _, report = validate_dir(build_content(tmp_path / "c", status="stub"))
    assert report.issues == []


def test_unknown_term_link_is_error(content_dir: Path) -> None:
    section = content_dir / MOD / "sections/01-section-1.md"
    section.write_text(section.read_text() + "\nAlso [[no-such-term]].\n")
    _, report = validate_dir(content_dir)
    assert "unknown-term" in codes(report, "error")
    assert not report.ok()


def test_template_headings_enforced(content_dir: Path) -> None:
    section = content_dir / MOD / "sections/02-section-2.md"
    section.write_text(section.read_text().replace("## Interview angle", "## Interviews"))
    _, report = validate_dir(content_dir)
    assert "template" in codes(report, "error")


def test_dod_checks_warn_on_complete_and_inform_on_draft(content_dir: Path) -> None:
    quiz = content_dir / MOD / "quiz.json"
    edit_json(quiz, lambda qs: [q for q in qs if q["section_ref"] != "ch01.s02" or q["id"] == "ch01.q05"])
    _, report = validate_dir(content_dir)
    assert "dod-quiz-count" in codes(report, "warning")
    assert report.ok() and not report.ok(strict=True)

    edit_json(content_dir / MOD / "module.json", lambda m: m.update(content_status="draft"))
    _, report = validate_dir(content_dir)
    assert "dod-quiz-count" in codes(report, "info")
    assert report.ok(strict=True)


def test_draft_with_missing_section_is_info_complete_is_error(content_dir: Path) -> None:
    (content_dir / MOD / "sections/02-section-2.md").unlink()
    _, report = validate_dir(content_dir)
    assert "missing-file" in codes(report, "error")
    edit_json(content_dir / MOD / "module.json", lambda m: m.update(content_status="draft"))
    _, report = validate_dir(content_dir)
    assert "section-pending" in codes(report, "info")
    assert not report.errors


def test_complete_module_needs_all_files(content_dir: Path) -> None:
    (content_dir / MOD / "resources.json").unlink()
    (content_dir / MOD / "exercises.md").unlink()
    _, report = validate_dir(content_dir)
    errors = [i for i in report.errors if i.code == "missing-file"]
    assert {Path(i.path).name for i in errors} == {"resources.json", "exercises.md"}


def test_bad_section_ref_and_id_prefix(content_dir: Path) -> None:
    def mutate(qs: list[dict[str, object]]) -> None:
        qs[0]["section_ref"] = "ch01.s09"
        qs[1]["id"] = "ch02.q99"

    edit_json(content_dir / MOD / "quiz.json", mutate)
    _, report = validate_dir(content_dir)
    assert {"bad-section-ref", "id-prefix"} <= codes(report, "error")


def test_duplicate_question_ids(content_dir: Path) -> None:
    edit_json(content_dir / MOD / "quiz.json", lambda qs: [*qs, qs[0]])
    _, report = validate_dir(content_dir)
    assert "duplicate-id" in codes(report, "error")


def test_glossary_rules(content_dir: Path) -> None:
    term = content_dir / "glossary/term-1.json"
    edit_json(term, lambda t: t.update(definition="word " * 61, related=["missing-term"]))
    _, report = validate_dir(content_dir)
    assert {"definition-length", "unknown-term"} <= codes(report, "error")


def test_glossary_slug_must_match_filename(content_dir: Path) -> None:
    shutil.copy(content_dir / "glossary/term-1.json", content_dir / "glossary/other-name.json")
    _, report = validate_dir(content_dir)
    assert "slug-mismatch" in codes(report, "error")


def test_flashcard_needed_for_each_introduced_term(content_dir: Path) -> None:
    edit_json(content_dir / MOD / "flashcards.json", lambda cs: cs[:1])
    _, report = validate_dir(content_dir)
    assert "dod-flashcard-term" in codes(report, "warning")


def test_course_and_module_consistency(content_dir: Path) -> None:
    edit_json(content_dir / "course.json", lambda c: c["parts"][0]["modules"].append("ch09"))
    edit_json(content_dir / MOD / "module.json", lambda m: m.update(prerequisites=["ch01"]))
    _, report = validate_dir(content_dir)
    assert {"unknown-module", "bad-prerequisite"} <= codes(report, "error")


def test_module_dir_name_must_match(content_dir: Path) -> None:
    (content_dir / MOD).rename(content_dir / "modules/ch01-wrong")
    _, report = validate_dir(content_dir)
    assert "dir-name" in codes(report, "error")


def test_schema_errors_are_reported_not_raised(content_dir: Path) -> None:
    (content_dir / MOD / "quiz.json").write_text("{not json")
    _, report = validate_dir(content_dir)
    assert "schema" in codes(report, "error")


def test_id_migration_targets_must_exist(content_dir: Path) -> None:
    edit_json(
        content_dir / "id-migrations.json",
        lambda d: d["migrations"].append(
            {"kind": "section", "old": "ch01.s01", "new": "ch01.s07", "date": "2026-12-06", "reason": "test"}
        ),
    )
    _, report = validate_dir(content_dir)
    messages = [i.message for i in report.errors if i.code == "bad-id-migration"]
    assert len(messages) == 2  # new id missing, and old id still exists
