"""FastAPI application factory."""

from __future__ import annotations

from fastapi import FastAPI

from app.api.routers import backup, concepts, course, dashboard, glossary, notes, practice, quiz, review, search
from app.config import Settings, get_settings
from app.db import make_engine, make_session_factory
from app.errors import register_exception_handlers
from app.migrations import upgrade_to_head


def create_app(settings: Settings | None = None, migrate: bool = True) -> FastAPI:
    """Build the app. With `migrate`, the database is brought to the latest schema at startup
    (content itself is loaded separately with `make content-sync`)."""
    settings = settings or get_settings()
    engine = make_engine(settings)
    if migrate:
        upgrade_to_head(engine)
    app = FastAPI(title="DDIA Study API", version="0.1.0")
    app.state.settings = settings
    app.state.engine = engine
    app.state.session_factory = make_session_factory(engine)
    register_exception_handlers(app)

    @app.get("/api/health", tags=["meta"], operation_id="health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    for module in (course, glossary, concepts, search, quiz, practice, review, notes, dashboard, backup):
        app.include_router(module.router)
    return app
