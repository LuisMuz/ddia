"""Cross-file validation of content/ (spec §10: "the validator checks references between files").

Errors are broken data or references. Definition-of-done checks (spec §9) are warnings on `complete` modules
and info on `draft` modules, so a half-written chapter does not fail between commits.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from pathlib import Path

from app.config import ContentRules
from app.content import markdown as md
from app.content.issues import Issue, Report, Severity
from app.content.loader import ContentBundle, LoadedModule, load_content


class _Checker:
    def __init__(self, bundle: ContentBundle, rules: ContentRules) -> None:
        self.b = bundle
        self.rules = rules
        self.issues: list[Issue] = list(bundle.issues)
        self.section_ids = bundle.section_ids()
        self.section_module = {s.id: lm.module.id for lm in bundle.modules.values() for s in lm.module.sections}

    # ------------------------------------------------------------------ helpers

    def add(self, severity: Severity, code: str, path: Path | str, message: str) -> None:
        rel = self.b.rel(path) if isinstance(path, Path) else path
        self.issues.append(Issue(severity, code, rel, message))

    def dod(self, lm: LoadedModule, code: str, path: Path, message: str) -> None:
        """A definition-of-done check: warning when complete, info when draft, silent for stubs."""
        status = lm.module.content_status
        if status == "complete":
            self.add("warning", code, path, message)
        elif status == "draft":
            self.add("info", code, path, message)

    def check_terms(self, slugs: list[str], path: Path, where: str) -> None:
        for slug in dict.fromkeys(slugs):
            if slug not in self.b.terms:
                self.add("error", "unknown-term", path, f"{where}: unknown glossary term {slug!r}")

    def check_section_ref(self, ref: str, lm: LoadedModule, path: Path, where: str) -> None:
        if self.section_module.get(ref) != lm.module.id:
            self.add(
                "error", "bad-section-ref", path, f"{where}: section_ref {ref!r} is not a section of {lm.module.id}"
            )

    # ------------------------------------------------------------------ course

    def course(self) -> None:
        course = self.b.course
        if course is None:
            return
        listed: list[str] = []
        for part in course.parts:
            for mid in part.modules:
                listed.append(mid)
                lm = self.b.modules.get(mid)
                if lm is None:
                    self.add("error", "unknown-module", "course.json", f"part {part.number} lists unknown module {mid}")
                elif lm.module.part != part.number:
                    self.add(
                        "error",
                        "part-mismatch",
                        lm.dir / "module.json",
                        f"module says part {lm.module.part} but course.json lists it in part {part.number}",
                    )
        for mid, n in Counter(listed).items():
            if n > 1:
                self.add("error", "duplicate-id", "course.json", f"module {mid} listed {n} times")
        for mid, lm in self.b.modules.items():
            if mid not in listed:
                self.add("error", "unlisted-module", lm.dir / "module.json", f"module {mid} is not in course.json")
        for order, n in Counter(lm.module.order for lm in self.b.modules.values()).items():
            if n > 1:
                self.add("error", "duplicate-order", "modules", f"{n} modules share order {order}")

    # ------------------------------------------------------------------ modules

    def module(self, lm: LoadedModule) -> None:
        m, mpath = lm.module, lm.dir / "module.json"
        if lm.dir.name != f"{m.id}-{m.slug}":
            self.add("error", "dir-name", mpath, f"directory must be named {m.id}-{m.slug}")
        for pre in m.prerequisites:
            if pre == m.id or pre not in self.b.modules:
                self.add("error", "bad-prerequisite", mpath, f"prerequisite {pre!r} is not another module")
        lo, hi = m.book_pages
        for s in m.sections:
            if s.book_pages[0] < lo or s.book_pages[1] > hi:
                self.add("error", "pages-out-of-range", mpath, f"{s.id} pages {s.book_pages} outside module {lo}-{hi}")
            self.check_terms(list(s.terms), mpath, f"{s.id}.terms")
            if m.content_status == "complete" and not s.key_takeaways:
                self.add("warning", "dod-takeaways", mpath, f"{s.id} has no key_takeaways")
        if m.content_status == "complete" and not m.learning_objectives:
            self.add("warning", "dod-objectives", mpath, "complete module has no learning_objectives")
        self.sections(lm)
        self.quiz(lm)
        self.flashcards(lm)
        self.exercises(lm)
        self.resources(lm)

    def sections(self, lm: LoadedModule) -> None:
        for s in lm.module.sections:
            path = lm.dir / s.file
            body = lm.section_bodies.get(s.id)
            if body is None:
                if lm.module.content_status == "complete":
                    self.add("error", "missing-file", path, f"section file for {s.id} is missing")
                elif lm.module.content_status == "draft":
                    self.add("info", "section-pending", path, f"{s.id} not written yet")
                continue
            parts = md.h2_sections(body)
            headings = [h for h, _ in parts if h]
            if tuple(headings) != md.SECTION_HEADINGS:
                self.add(
                    "error",
                    "template",
                    path,
                    f"headings must be exactly {list(md.SECTION_HEADINGS)} in order; found {headings}",
                )
            self.check_terms(md.term_links(body), path, "[[link]]")
            by_heading = dict(parts)
            if md.count_mermaid(by_heading.get("Diagram", "")) < 1:
                self.dod(lm, "dod-diagram", path, "Diagram section has no ```mermaid block")
            if not md.has_table(by_heading.get("Trade-offs", "")):
                self.dod(lm, "dod-tradeoffs", path, "Trade-offs section has no table")
            for heading in (
                "Big idea",
                "Explanation",
                "In real systems",
                "Pitfalls and misconceptions",
                "Interview angle",
            ):
                if not by_heading.get(heading, "").strip():
                    self.dod(lm, "dod-empty", path, f"{heading} section is empty")
            n = md.count_details(by_heading.get("Check yourself", ""))
            if not self.rules.min_check_yourself <= n <= self.rules.max_check_yourself:
                self.dod(
                    lm,
                    "dod-check-yourself",
                    path,
                    f"Check yourself has {n} folded <details> items; expected "
                    f"{self.rules.min_check_yourself}-{self.rules.max_check_yourself}",
                )
            if "pp." not in by_heading.get("Read in the book", ""):
                self.dod(lm, "dod-read", path, "Read in the book must give the page range (pp. X–Y)")

    def quiz(self, lm: LoadedModule) -> None:
        path, m = lm.dir / "quiz.json", lm.module
        if lm.quiz is None:
            if m.content_status == "complete":
                self.add("error", "missing-file", path, "complete module needs quiz.json")
            return
        for q in lm.quiz:
            if not q.id.startswith(f"{m.id}.q"):
                self.add("error", "id-prefix", path, f"question {q.id} must start with {m.id}.q")
            self.check_section_ref(q.section_ref, lm, path, q.id)
            self.check_terms(list(q.concepts), path, f"{q.id}.concepts")
        for qid, n in Counter(q.id for q in lm.quiz).items():
            if n > 1:
                self.add("error", "duplicate-id", path, f"question {qid} appears {n} times")
        # Definition of done (spec §9, item 4).
        per_section = Counter(q.section_ref for q in lm.quiz)
        for s in m.sections:
            if s.id in lm.section_bodies and per_section[s.id] < self.rules.min_questions_per_section:
                self.dod(
                    lm,
                    "dod-quiz-count",
                    path,
                    f"{s.id} has {per_section[s.id]} questions; need {self.rules.min_questions_per_section}",
                )
        if lm.quiz:
            share = sum(q.type == "scenario" for q in lm.quiz) / len(lm.quiz)
            if share < self.rules.min_scenario_share:
                self.dod(
                    lm, "dod-quiz-scenario", path, f"scenario share {share:.0%} < {self.rules.min_scenario_share:.0%}"
                )
            missing = self.rules.required_difficulties - {q.difficulty for q in lm.quiz}
            if missing:
                self.dod(lm, "dod-quiz-difficulty", path, f"no questions of difficulty {sorted(missing)}")
            if len({q.type for q in lm.quiz}) < 3:
                self.dod(lm, "dod-quiz-types", path, "quiz should mix at least 3 question types")

    def flashcards(self, lm: LoadedModule) -> None:
        path, m = lm.dir / "flashcards.json", lm.module
        if lm.flashcards is None:
            if m.content_status == "complete":
                self.add("error", "missing-file", path, "complete module needs flashcards.json")
            return
        for c in lm.flashcards:
            if not c.id.startswith(f"{m.id}.f"):
                self.add("error", "id-prefix", path, f"flashcard {c.id} must start with {m.id}.f")
            self.check_section_ref(c.section_ref, lm, path, c.id)
            self.check_terms(list(c.concepts), path, f"{c.id}.concepts")
        for cid, n in Counter(c.id for c in lm.flashcards).items():
            if n > 1:
                self.add("error", "duplicate-id", path, f"flashcard {cid} appears {n} times")
        carded = {slug for c in lm.flashcards for slug in c.concepts}
        own_terms = {t.slug for t in self.b.terms.values() if self.section_module.get(t.first_section) == m.id}
        for slug in sorted(own_terms - carded):
            self.dod(lm, "dod-flashcard-term", path, f"term {slug!r} (introduced here) has no flashcard")

    def exercises(self, lm: LoadedModule) -> None:
        path = lm.dir / "exercises.md"
        if lm.exercises_md is None:
            if lm.module.content_status == "complete":
                self.add("error", "missing-file", path, "complete module needs exercises.md")
            return
        self.check_terms(md.term_links(lm.exercises_md), path, "[[link]]")
        items = md.exercises(lm.exercises_md)
        if not self.rules.min_exercises <= len(items) <= self.rules.max_exercises:
            self.dod(
                lm,
                "dod-exercise-count",
                path,
                f"{len(items)} exercises; expected "
                f"{self.rules.min_exercises}-{self.rules.max_exercises} ('## Exercise ...' headings)",
            )
        for title, body in items:
            if "hint" not in body.lower():
                self.dod(lm, "dod-exercise-hints", path, f"{title!r} has no hints")
            if md.count_details(body) < 1:
                self.dod(lm, "dod-exercise-solution", path, f"{title!r} has no folded solution outline")

    def resources(self, lm: LoadedModule) -> None:
        path = lm.dir / "resources.json"
        if lm.resources is None:
            if lm.module.content_status == "complete":
                self.add("error", "missing-file", path, "complete module needs resources.json")
            return
        for r in lm.resources.resources:
            for ref in r.section_refs:
                self.check_section_ref(ref, lm, path, r.title)
        for url, n in Counter(str(r.url) for r in lm.resources.resources).items():
            if n > 1:
                self.add("warning", "duplicate-url", path, f"{url} listed {n} times")
        n = len(lm.resources.resources)
        if not self.rules.min_resources <= n <= self.rules.max_resources:
            self.dod(
                lm,
                "dod-resource-count",
                path,
                f"{n} verified resources; expected {self.rules.min_resources}-{self.rules.max_resources}",
            )

    # ------------------------------------------------------------------ glossary

    def glossary(self) -> None:
        listed_in = defaultdict(set)
        for lm in self.b.modules.values():
            for s in lm.module.sections:
                for slug in s.terms:
                    listed_in[slug].add(s.id)
        alias_owner: dict[str, str] = {}
        for t in self.b.terms.values():
            path = self.b.root / "glossary" / f"{t.slug}.json"
            words = len(t.definition.split())
            if words > self.rules.max_definition_words:
                self.add(
                    "error",
                    "definition-length",
                    path,
                    f"definition has {words} words; max {self.rules.max_definition_words}",
                )
            for rel in t.related:
                if rel == t.slug or rel not in self.b.terms:
                    self.add("error", "unknown-term", path, f"related term {rel!r} does not exist")
            if t.first_section not in self.section_ids:
                self.add("error", "bad-section-ref", path, f"first_section {t.first_section!r} does not exist")
            elif t.first_section not in listed_in[t.slug]:
                self.add(
                    "warning",
                    "term-not-listed",
                    path,
                    f"term is not in the `terms` list of its first_section {t.first_section}",
                )
            if t.long_explanation_md:
                self.check_terms(md.term_links(t.long_explanation_md), path, "long_explanation_md")
            for name in [t.term, *t.aliases]:
                key = name.casefold()
                if key in alias_owner and alias_owner[key] != t.slug:
                    self.add("warning", "duplicate-alias", path, f"{name!r} is also used by {alias_owner[key]!r}")
                alias_owner.setdefault(key, t.slug)

    # ------------------------------------------------------------------ id migrations

    def id_migrations(self) -> None:
        existing = {
            "module": set(self.b.modules),
            "section": self.section_ids,
            "question": {q.id for lm in self.b.modules.values() for q in (lm.quiz or [])},
            "flashcard": {c.id for lm in self.b.modules.values() for c in (lm.flashcards or [])},
            "term": set(self.b.terms),
        }
        for mig in self.b.id_migrations:
            if mig.new not in existing[mig.kind]:
                self.add("error", "bad-id-migration", "id-migrations.json", f"{mig.kind} {mig.new!r} does not exist")
            if mig.old in existing[mig.kind]:
                self.add("error", "bad-id-migration", "id-migrations.json", f"{mig.kind} {mig.old!r} still exists")

    def run(self) -> Report:
        self.course()
        for lm in self.b.modules.values():
            self.module(lm)
        self.glossary()
        self.id_migrations()
        return Report(self.issues)


def validate_bundle(bundle: ContentBundle, rules: ContentRules | None = None) -> Report:
    return _Checker(bundle, rules or ContentRules()).run()


def validate_dir(root: Path, rules: ContentRules | None = None) -> tuple[ContentBundle, Report]:
    bundle = load_content(root)
    return bundle, validate_bundle(bundle, rules)
