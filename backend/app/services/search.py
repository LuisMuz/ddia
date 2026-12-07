"""Full-text search over sections, terms, questions (fts_content) and the learner's notes (fts_notes)."""

from __future__ import annotations

import html
import re

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.schemas import SearchHit, SearchKind, SearchResults
from app.config import Settings
from app.models import FTS_CONTENT, FTS_NOTES
from app.repositories import content as content_repo

_START, _END = "\x02", "\x03"
_TOKEN_RE = re.compile(r"\w+", re.UNICODE)
# Column weights for bm25(): kind, ref_id, module_id, section_id (unindexed), title, body.
_CONTENT_WEIGHTS = "0, 0, 0, 0, 8.0, 1.0"


def fts_query(raw: str) -> str | None:
    """Turn free text into a safe FTS5 query: every word quoted, the last one as a prefix ("repl" finds
    "replication"). Operators and punctuation in the input are never interpreted."""
    tokens = _TOKEN_RE.findall(raw.lower())[:12]
    if not tokens:
        return None
    quoted = [f'"{t}"' for t in tokens]
    quoted[-1] += "*"
    return " ".join(quoted)


def snippet_html(snippet: str) -> str:
    return html.escape(snippet).replace(_START, "<mark>").replace(_END, "</mark>")


def search(session: Session, settings: Settings, raw: str, kind: SearchKind | None, limit: int) -> SearchResults:
    query = fts_query(raw)
    if query is None:
        return SearchResults(query=raw, results=[])
    hits: list[SearchHit] = []
    if kind != "note":
        sql = (
            f"SELECT kind, ref_id, module_id, section_id, title, "
            f"snippet({FTS_CONTENT}, -1, :s, :e, '…', 14) AS snip, bm25({FTS_CONTENT}, {_CONTENT_WEIGHTS}) AS rank "
            f"FROM {FTS_CONTENT} WHERE {FTS_CONTENT} MATCH :q"
        )
        params: dict[str, object] = {"q": query, "s": _START, "e": _END, "limit": limit}
        if kind is not None:
            sql += " AND kind = :kind"
            params["kind"] = kind
        sql += " ORDER BY rank LIMIT :limit"
        for row in session.execute(text(sql), params).all():
            hits.append(
                SearchHit(
                    kind=row.kind,
                    id=row.ref_id,
                    title=row.title,
                    module_id=row.module_id,
                    section_id=row.section_id,
                    snippet_html=snippet_html(row.snip),
                    score=row.rank,
                )
            )
    if kind in (None, "note"):
        sql = (
            f"SELECT section_id, snippet({FTS_NOTES}, 2, :s, :e, '…', 14) AS snip, bm25({FTS_NOTES}) AS rank "
            f"FROM {FTS_NOTES} WHERE {FTS_NOTES} MATCH :q AND user_id = :u ORDER BY rank LIMIT :limit"
        )
        rows = session.execute(
            text(sql), {"q": query, "s": _START, "e": _END, "u": settings.default_user_id, "limit": limit}
        ).all()
        for row in rows:
            section = content_repo.get_section(session, row.section_id)
            hits.append(
                SearchHit(
                    kind="note",
                    id=row.section_id,
                    title=f"Your note on {section.title}" if section else "Your note",
                    module_id=section.module_id if section else None,
                    section_id=row.section_id,
                    snippet_html=snippet_html(row.snip),
                    score=row.rank,
                )
            )
    hits.sort(key=lambda h: h.score)
    return SearchResults(query=raw, results=hits[:limit])
