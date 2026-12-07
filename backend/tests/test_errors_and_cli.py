from __future__ import annotations

from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.content import cli
from app.errors import (
    ContentNotFoundError,
    ContentValidationError,
    DomainError,
    InvalidRequestError,
    ProgressConflictError,
    UnknownTermError,
    register_exception_handlers,
)
from app.main import create_app

CASES: list[tuple[DomainError, int, str]] = [
    (ContentNotFoundError("section", "ch99.s01"), 404, "content_not_found"),
    (UnknownTermError("no-such-term"), 404, "unknown_term"),
    (ContentValidationError("bad", details=["x"]), 500, "content_invalid"),
    (ProgressConflictError("newer data exists"), 409, "progress_conflict"),
    (InvalidRequestError("unknown question"), 422, "invalid_request"),
]


@pytest.mark.parametrize(("exc", "status", "code"), CASES)
def test_domain_errors_map_to_http(exc: DomainError, status: int, code: str) -> None:
    app = FastAPI()
    register_exception_handlers(app)

    @app.get("/boom")
    def boom() -> None:
        raise exc

    response = TestClient(app).get("/boom")
    assert response.status_code == status
    body = response.json()
    assert body["error"]["code"] == code
    assert body["error"]["message"] == exc.message
    assert body["error"]["details"] == exc.details


def test_health(settings: Settings) -> None:
    assert TestClient(create_app(settings)).get("/api/health").json() == {"status": "ok"}


@pytest.fixture
def cli_env(monkeypatch: pytest.MonkeyPatch, settings: Settings) -> Settings:
    monkeypatch.setenv("DDIA_CONTENT_DIR", str(settings.content_dir))
    monkeypatch.setenv("DDIA_DB_PATH", str(settings.db_path))
    assert get_settings().db_path == settings.db_path
    return settings


def test_cli_validate_and_sync(cli_env: Settings, capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["validate", "--strict"]) == 0
    assert cli.main(["sync"]) == 0
    assert cli_env.db_path.exists()
    assert "content_sections: +2" in capsys.readouterr().out


def test_cli_fails_on_errors(cli_env: Settings) -> None:
    section = Path(cli_env.content_dir) / "modules/ch01-test-chapter/sections/01-section-1.md"
    section.write_text("no template at all")
    assert cli.main(["validate"]) == 1
    assert cli.main(["sync"]) == 1
    assert not cli_env.db_path.exists()
