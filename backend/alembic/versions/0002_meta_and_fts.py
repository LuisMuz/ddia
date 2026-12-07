"""content_meta table and FTS5 search tables

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-06
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | Sequence[str] | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TOKENIZE = "porter unicode61 remove_diacritics 2"


def upgrade() -> None:
    op.create_table(
        "content_meta",
        sa.Column("key", sa.String(length=64), nullable=False),
        sa.Column("value", sa.JSON(), nullable=False),
        sa.PrimaryKeyConstraint("key", name=op.f("pk_content_meta")),
    )
    # Derived from content files; rebuilt on every content sync.
    op.execute(
        "CREATE VIRTUAL TABLE fts_content USING fts5("
        "kind UNINDEXED, ref_id UNINDEXED, module_id UNINDEXED, section_id UNINDEXED, title, body, "
        f"tokenize = '{TOKENIZE}')"
    )
    # Derived from learner notes; maintained by the notes service and by import.
    op.execute(
        "CREATE VIRTUAL TABLE fts_notes USING fts5("
        f"user_id UNINDEXED, section_id UNINDEXED, body, tokenize = '{TOKENIZE}')"
    )
    op.execute("INSERT INTO fts_notes (user_id, section_id, body) SELECT user_id, section_id, body_md FROM learner_notes")


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS fts_notes")
    op.execute("DROP TABLE IF EXISTS fts_content")
    op.drop_table("content_meta")
