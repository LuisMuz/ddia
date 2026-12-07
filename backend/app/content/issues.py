"""Validation issues reported by the loader and validator."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

Severity = Literal["error", "warning", "info"]


@dataclass(frozen=True)
class Issue:
    """One problem found in content/.

    - error: broken data or references; content sync refuses to run.
    - warning: a definition-of-done check failed on a `complete` module; fails `make validate` (strict).
    - info: the same checks on a `draft` module, or expected gaps; never fails anything.
    """

    severity: Severity
    code: str
    path: str
    message: str

    def __str__(self) -> str:
        return f"{self.severity.upper():7} {self.code:24} {self.path}: {self.message}"


@dataclass
class Report:
    issues: list[Issue]

    def by_severity(self, severity: Severity) -> list[Issue]:
        return [i for i in self.issues if i.severity == severity]

    @property
    def errors(self) -> list[Issue]:
        return self.by_severity("error")

    @property
    def warnings(self) -> list[Issue]:
        return self.by_severity("warning")

    @property
    def infos(self) -> list[Issue]:
        return self.by_severity("info")

    def ok(self, strict: bool = False) -> bool:
        return not self.errors and not (strict and self.warnings)

    def summary(self) -> str:
        return f"{len(self.errors)} error(s), {len(self.warnings)} warning(s), {len(self.infos)} info"
