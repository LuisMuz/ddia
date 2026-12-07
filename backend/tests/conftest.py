from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings
from app.content.sync import sync_content
from app.content.validator import validate_dir
from app.db import make_engine, make_session_factory, session_scope
from app.main import create_app
from app.migrations import upgrade_to_head
from tests.factory import add_stub_module, build_content


@pytest.fixture
def content_dir(tmp_path: Path) -> Path:
    return build_content(tmp_path / "content")


@pytest.fixture
def settings(tmp_path: Path, content_dir: Path) -> Settings:
    return Settings(content_dir=content_dir, db_path=tmp_path / "data" / "test.db")


@pytest.fixture
def engine(settings: Settings) -> Iterator[Engine]:
    engine = make_engine(settings)
    upgrade_to_head(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def session_factory(engine: Engine) -> sessionmaker[Session]:
    return make_session_factory(engine)


@pytest.fixture
def api_settings(settings: Settings) -> Settings:
    """Settings whose content has a complete module (ch01, part 1) and a stub module (ch02, part 2)."""
    add_stub_module(settings.content_dir)
    return settings


@pytest.fixture
def client(api_settings: Settings) -> Iterator[TestClient]:
    app = create_app(api_settings)
    bundle, report = validate_dir(api_settings.content_dir)
    assert report.ok(strict=True), report.issues
    with session_scope(app.state.session_factory) as session:
        sync_content(session, bundle, report)
    with TestClient(app) as test_client:
        yield test_client
    app.state.engine.dispose()
