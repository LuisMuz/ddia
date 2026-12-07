"""Load content/ into typed objects. Parse and schema problems become Issues instead of exceptions,
so one run reports every problem at once.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from pydantic import BaseModel, TypeAdapter, ValidationError

from app.content.issues import Issue
from app.content.schemas import (
    Course,
    Flashcard,
    GlossaryTerm,
    IdMigration,
    IdMigrationsFile,
    Module,
    Question,
    ResourcesFile,
)

QUIZ_ADAPTER: TypeAdapter[list[Question]] = TypeAdapter(list[Question])
FLASHCARDS_ADAPTER: TypeAdapter[list[Flashcard]] = TypeAdapter(list[Flashcard])


@dataclass
class LoadedModule:
    module: Module
    dir: Path
    # Section id -> markdown text, only for section files that exist.
    section_bodies: dict[str, str] = field(default_factory=dict)
    quiz: list[Question] | None = None
    flashcards: list[Flashcard] | None = None
    exercises_md: str | None = None
    resources: ResourcesFile | None = None


@dataclass
class ContentBundle:
    root: Path
    course: Course | None = None
    modules: dict[str, LoadedModule] = field(default_factory=dict)
    terms: dict[str, GlossaryTerm] = field(default_factory=dict)
    id_migrations: list[IdMigration] = field(default_factory=list)
    issues: list[Issue] = field(default_factory=list)

    def rel(self, path: Path) -> str:
        try:
            return str(path.relative_to(self.root))
        except ValueError:
            return str(path)

    def section_module(self, section_id: str) -> str | None:
        for lm in self.modules.values():
            if any(s.id == section_id for s in lm.module.sections):
                return lm.module.id
        return None

    def section_ids(self) -> set[str]:
        return {s.id for lm in self.modules.values() for s in lm.module.sections}


def _schema_issues(bundle: ContentBundle, path: Path, exc: ValidationError) -> None:
    for err in exc.errors():
        loc = ".".join(str(p) for p in err["loc"]) or "(root)"
        bundle.issues.append(Issue("error", "schema", bundle.rel(path), f"{loc}: {err['msg']}"))


def _load_model[M: BaseModel](bundle: ContentBundle, path: Path, model: type[M]) -> M | None:
    try:
        return model.model_validate_json(path.read_text(encoding="utf-8"))
    except ValidationError as exc:
        _schema_issues(bundle, path, exc)
    except OSError as exc:
        bundle.issues.append(Issue("error", "unreadable", bundle.rel(path), str(exc)))
    return None


def _load_list[T](bundle: ContentBundle, path: Path, adapter: TypeAdapter[T]) -> T | None:
    try:
        return adapter.validate_json(path.read_text(encoding="utf-8"))
    except ValidationError as exc:
        _schema_issues(bundle, path, exc)
    except OSError as exc:
        bundle.issues.append(Issue("error", "unreadable", bundle.rel(path), str(exc)))
    return None


def _load_module(bundle: ContentBundle, mdir: Path) -> None:
    mfile = mdir / "module.json"
    if not mfile.is_file():
        bundle.issues.append(Issue("error", "missing-file", bundle.rel(mdir), "module directory has no module.json"))
        return
    module = _load_model(bundle, mfile, Module)
    if module is None:
        return
    if module.id in bundle.modules:
        other = bundle.rel(bundle.modules[module.id].dir)
        bundle.issues.append(Issue("error", "duplicate-id", bundle.rel(mfile), f"module {module.id} also in {other}"))
        return
    lm = LoadedModule(module=module, dir=mdir)
    for section in module.sections:
        spath = mdir / section.file
        if spath.is_file():
            lm.section_bodies[section.id] = spath.read_text(encoding="utf-8")
    if (p := mdir / "quiz.json").is_file():
        lm.quiz = _load_list(bundle, p, QUIZ_ADAPTER)
    if (p := mdir / "flashcards.json").is_file():
        lm.flashcards = _load_list(bundle, p, FLASHCARDS_ADAPTER)
    if (p := mdir / "exercises.md").is_file():
        lm.exercises_md = p.read_text(encoding="utf-8")
    if (p := mdir / "resources.json").is_file():
        lm.resources = _load_model(bundle, p, ResourcesFile)
    bundle.modules[module.id] = lm


def load_content(root: Path) -> ContentBundle:
    """Read every content file under `root` (the content/ directory)."""
    bundle = ContentBundle(root=root)
    course_path = root / "course.json"
    if course_path.is_file():
        bundle.course = _load_model(bundle, course_path, Course)
    else:
        bundle.issues.append(Issue("error", "missing-file", "course.json", "content/course.json is required"))

    modules_dir = root / "modules"
    if modules_dir.is_dir():
        for mdir in sorted(p for p in modules_dir.iterdir() if p.is_dir()):
            _load_module(bundle, mdir)

    glossary_dir = root / "glossary"
    if glossary_dir.is_dir():
        for tpath in sorted(glossary_dir.glob("*.json")):
            term = _load_model(bundle, tpath, GlossaryTerm)
            if term is None:
                continue
            if term.slug != tpath.stem:
                bundle.issues.append(
                    Issue("error", "slug-mismatch", bundle.rel(tpath), f"slug {term.slug!r} must match file name")
                )
                continue
            bundle.terms[term.slug] = term

    mig_path = root / "id-migrations.json"
    if mig_path.is_file():
        migrations = _load_model(bundle, mig_path, IdMigrationsFile)
        if migrations is not None:
            bundle.id_migrations = list(migrations.migrations)
    return bundle
