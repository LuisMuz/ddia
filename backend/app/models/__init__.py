"""ORM models. Importing this package registers every table on Base.metadata (used by Alembic)."""

from app.models.base import Base, UTCDateTime, utcnow
from app.models.content import (
    ContentFlashcard,
    ContentModule,
    ContentPart,
    ContentQuestion,
    ContentResource,
    ContentSection,
    ContentSectionTerm,
    ContentTerm,
)
from app.models.learner import (
    DEFAULT_USER_ID,
    LEARNER_ID_COLUMNS,
    LearnerNote,
    LearnerQuizAnswer,
    LearnerQuizAttempt,
    LearnerSectionProgress,
)

CONTENT_TABLES = [
    ContentPart,
    ContentModule,
    ContentSection,
    ContentTerm,
    ContentSectionTerm,
    ContentQuestion,
    ContentFlashcard,
    ContentResource,
]
LEARNER_TABLES = [LearnerSectionProgress, LearnerQuizAttempt, LearnerQuizAnswer, LearnerNote]

__all__ = [
    "CONTENT_TABLES",
    "DEFAULT_USER_ID",
    "LEARNER_ID_COLUMNS",
    "LEARNER_TABLES",
    "Base",
    "ContentFlashcard",
    "ContentModule",
    "ContentPart",
    "ContentQuestion",
    "ContentResource",
    "ContentSection",
    "ContentSectionTerm",
    "ContentTerm",
    "LearnerNote",
    "LearnerQuizAnswer",
    "LearnerQuizAttempt",
    "LearnerSectionProgress",
    "UTCDateTime",
    "utcnow",
]
