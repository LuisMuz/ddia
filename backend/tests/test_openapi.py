"""The committed OpenAPI schema (source of the frontend's generated types) must match the live API."""

from __future__ import annotations

from app.config import REPO_ROOT
from app.openapi_dump import openapi_schema, render

COMMITTED = REPO_ROOT / "frontend" / "src" / "api" / "openapi.json"


def test_committed_openapi_is_current() -> None:
    assert COMMITTED.read_text(encoding="utf-8") == render(), "API changed: run `make types` and commit the result"


def test_every_operation_has_a_stable_operation_id() -> None:
    ids = [op["operationId"] for path in openapi_schema()["paths"].values() for op in path.values()]
    assert len(ids) == len(set(ids))
    assert all("_" not in i for i in ids), ids  # camelCase ids set explicitly, not FastAPI's generated ones


def test_phase1_endpoints_present() -> None:
    paths = openapi_schema()["paths"]
    expected = {
        ("get", "/api/course"),
        ("get", "/api/modules/{module_id}"),
        ("get", "/api/sections/{section_id}"),
        ("put", "/api/progress/sections/{section_id}"),
        ("get", "/api/glossary"),
        ("get", "/api/terms/{slug}"),
        ("get", "/api/search"),
        ("post", "/api/quiz/{module_id}/attempts"),
        ("get", "/api/quiz/{module_id}/attempts"),
        ("get", "/api/notes/{section_id}"),
        ("put", "/api/notes/{section_id}"),
        ("get", "/api/dashboard"),
        ("get", "/api/export"),
        ("post", "/api/import"),
    }
    present = {(method, path) for path, ops in paths.items() for method in ops}
    assert expected <= present
