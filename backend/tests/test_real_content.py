"""The repository's own content/ must always validate cleanly (spec §10: validation test over every module)."""

from __future__ import annotations

from app.config import REPO_ROOT
from app.content.validator import validate_dir


def test_repo_content_is_valid() -> None:
    bundle, report = validate_dir(REPO_ROOT / "content")
    assert bundle.course is not None
    assert len(bundle.modules) == sum(len(p.modules) for p in bundle.course.parts)
    assert report.errors == [], "\n".join(map(str, report.errors))
    assert report.warnings == [], "\n".join(map(str, report.warnings))
