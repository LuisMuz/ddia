"""ORM models. Importing this package registers every table on Base.metadata (used by Alembic)."""

from app.models.base import Base, UTCDateTime, utcnow
from app.models.content import (
    FTS_CONTENT,
    FTS_NOTES,
    FTS_PREFIX,
    ContentFlashcard,
    ContentMeta,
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
    LearnerCardReview,
    LearnerNote,
    LearnerQuizAnswer,
    LearnerQuizAttempt,
    LearnerSectionProgress,
)

CONTENT_TABLES = [
    ContentMeta,
    ContentPart,
    ContentModule,
    ContentSection,
    ContentTerm,
    ContentSectionTerm,
    ContentQuestion,
    ContentFlashcard,
    ContentResource,
]
LEARNER_TABLES = [LearnerSectionProgress, LearnerQuizAttempt, LearnerQuizAnswer, LearnerNote, LearnerCardReview]

__all__ = [
    "CONTENT_TABLES",
    "DEFAULT_USER_ID",
    "FTS_CONTENT",
    "FTS_NOTES",
    "FTS_PREFIX",
    "LEARNER_ID_COLUMNS",
    "LEARNER_TABLES",
    "Base",
    "ContentFlashcard",
    "ContentMeta",
    "ContentModule",
    "ContentPart",
    "ContentQuestion",
    "ContentResource",
    "ContentSection",
    "ContentSectionTerm",
    "ContentTerm",
    "LearnerCardReview",
    "LearnerNote",
    "LearnerQuizAnswer",
    "LearnerQuizAttempt",
    "LearnerSectionProgress",
    "UTCDateTime",
    "utcnow",
]
