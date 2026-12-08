"""Application settings and learning thresholds.

All tunable numbers live here (spec §5: thresholds belong in one config module).
Paths can be overridden with environment variables, which the tests use to point at temporary locations.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class PracticeSettings:
    """Sizes and suggested times for mixed practice, the final exam and the interview drill."""

    mixed_count: int = 12
    max_count: int = 40
    exam_per_chapter: int = 3
    exam_minutes: int = 60
    drill_count: int = 5
    drill_minutes_per_question: int = 4


@dataclass(frozen=True)
class MasteryThresholds:
    """When learner progress counts as mastery (spec §5, "Mastery rules")."""

    # A done section is mastered at this score on the quiz questions covering its concepts.
    section_quiz_score: float = 0.8
    # A module is mastered when all sections are mastered and the latest module quiz is at least this.
    module_quiz_score: float = 0.8
    # Self-graded short answers marked "partial" count for this much of a point.
    partial_credit: float = 0.5
    # Dashboard "weak concepts": at least this many quiz answers or card reviews, and a mastery score below this.
    weak_concept_score: float = 0.6
    weak_concept_min_answers: int = 1
    weak_concept_limit: int = 8


@dataclass(frozen=True)
class ReviewSettings:
    """Spaced repetition (SM-2) and the concept mastery model (spec §5, Phase 3)."""

    # SM-2 ease factor: starting value and floor.
    initial_ease: float = 2.5
    min_ease: float = 1.3
    # First two successful intervals, in days; later intervals multiply by the ease.
    first_interval_days: int = 1
    second_interval_days: int = 6
    # SM-2 quality (0-5) for each button. Below 3 counts as a lapse and restarts the card.
    quality: dict[str, int] = field(default_factory=lambda: {"again": 1, "hard": 3, "good": 4, "easy": 5})
    # New cards (from sections marked done) introduced per day, and the cap on cards returned per queue request.
    new_cards_per_day: int = 20
    queue_limit: int = 100
    # Mastery: exponential moving average weight of the newest observation, per concept.
    ema_alpha: float = 0.3
    # How a flashcard grade counts as a mastery observation (quiz answers count their points, 0-1).
    grade_score: dict[str, float] = field(default_factory=lambda: {"again": 0.0, "hard": 0.5, "good": 0.8, "easy": 1.0})


@dataclass(frozen=True)
class ContentRules:
    """Definition-of-done numbers (spec §9) checked by the validator for complete modules."""

    min_questions_per_section: int = 3
    min_scenario_share: float = 0.30
    required_difficulties: frozenset[int] = frozenset({1, 2, 3})
    min_check_yourself: int = 2
    max_check_yourself: int = 3
    min_exercises: int = 2
    max_exercises: int = 4
    min_resources: int = 3
    max_resources: int = 8
    max_definition_words: int = 60


@dataclass(frozen=True)
class ApiLimits:
    search_default: int = 20
    search_max: int = 100
    recent_activity: int = 10


@dataclass(frozen=True)
class Settings:
    content_dir: Path
    db_path: Path
    default_user_id: int = 1
    mastery: MasteryThresholds = field(default_factory=MasteryThresholds)
    review: ReviewSettings = field(default_factory=ReviewSettings)
    practice: PracticeSettings = field(default_factory=PracticeSettings)
    content_rules: ContentRules = field(default_factory=ContentRules)
    limits: ApiLimits = field(default_factory=ApiLimits)

    @property
    def database_url(self) -> str:
        return f"sqlite:///{self.db_path}"


def get_settings() -> Settings:
    return Settings(
        content_dir=Path(os.environ.get("DDIA_CONTENT_DIR", REPO_ROOT / "content")),
        db_path=Path(os.environ.get("DDIA_DB_PATH", REPO_ROOT / "data" / "ddia.db")),
    )
