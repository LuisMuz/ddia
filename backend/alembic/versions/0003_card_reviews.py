"""learner_card_reviews: append-only flashcard review log for spaced repetition

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-07
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | Sequence[str] | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "learner_card_reviews",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("card_id", sa.String(length=16), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(), nullable=False),
        sa.Column("grade", sa.String(length=8), nullable=False),
        sa.CheckConstraint("grade IN ('again', 'hard', 'good', 'easy')", name=op.f("ck_learner_card_reviews_card_grade")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_learner_card_reviews")),
    )
    op.create_index(op.f("ix_learner_card_reviews_card_id"), "learner_card_reviews", ["card_id"], unique=False)
    op.create_index(op.f("ix_learner_card_reviews_user_id"), "learner_card_reviews", ["user_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_learner_card_reviews_user_id"), table_name="learner_card_reviews")
    op.drop_index(op.f("ix_learner_card_reviews_card_id"), table_name="learner_card_reviews")
    op.drop_table("learner_card_reviews")
