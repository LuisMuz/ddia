"""Typed domain exceptions and their single mapping to HTTP responses.

Services raise these; routers never build error responses by hand. Every error body has the shape
{"error": {"code": str, "message": str, "details": [...]}}.
"""

from __future__ import annotations

from typing import Any, ClassVar

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse


class DomainError(Exception):
    """Base class. Subclasses set an HTTP status and a stable machine-readable code."""

    status_code: ClassVar[int] = 400
    code: ClassVar[str] = "domain_error"

    def __init__(self, message: str, details: list[Any] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or []


class ContentNotFoundError(DomainError):
    """A module, section, question or other content ID does not exist."""

    status_code = 404
    code = "content_not_found"

    def __init__(self, kind: str, content_id: str) -> None:
        super().__init__(f"No {kind} with id {content_id!r}.")
        self.kind = kind
        self.content_id = content_id


class UnknownTermError(DomainError):
    """A glossary term slug does not exist."""

    status_code = 404
    code = "unknown_term"

    def __init__(self, slug: str) -> None:
        super().__init__(f"No glossary term with slug {slug!r}.")
        self.slug = slug


class ContentValidationError(DomainError):
    """Content files failed validation; content sync refuses to run."""

    status_code = 500
    code = "content_invalid"


class ProgressConflictError(DomainError):
    """A learner-state write conflicts with the current state (e.g. importing over newer data)."""

    status_code = 409
    code = "progress_conflict"


class InvalidRequestError(DomainError):
    """A request is well-formed JSON but makes no sense for the domain (e.g. answers to unknown questions)."""

    status_code = 422
    code = "invalid_request"


def error_body(code: str, message: str, details: list[Any] | None = None) -> dict[str, Any]:
    return {"error": {"code": code, "message": message, "details": details or []}}


async def _domain_error_handler(_request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, DomainError)
    return JSONResponse(status_code=exc.status_code, content=error_body(exc.code, exc.message, exc.details))


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(DomainError, _domain_error_handler)
