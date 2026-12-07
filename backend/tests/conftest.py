from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings
from app.db import make_engine, make_session_factory
from app.migrations import upgrade_to_head
from tests.factory import build_content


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
