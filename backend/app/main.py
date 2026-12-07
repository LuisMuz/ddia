"""FastAPI application factory. Routers are added in P1.2."""

from __future__ import annotations

from fastapi import FastAPI

from app.errors import register_exception_handlers


def create_app() -> FastAPI:
    app = FastAPI(title="DDIA Study API", version="0.1.0")
    register_exception_handlers(app)

    @app.get("/api/health", tags=["meta"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
