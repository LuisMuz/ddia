"""Small, dependency-free helpers for inspecting authored markdown (section files, exercises.md).

The app renders markdown in the browser; the backend only checks structure and extracts references.
"""

from __future__ import annotations

import re

# The section template (spec §4), as level-2 headings in this exact order.
SECTION_HEADINGS: tuple[str, ...] = (
    "Big idea",
    "Explanation",
    "Diagram",
    "Trade-offs",
    "In real systems",
    "Pitfalls and misconceptions",
    "Interview angle",
    "Check yourself",
    "Read in the book",
)

# [[term-slug]] or [[term-slug|shown text]]
TERM_LINK_RE = re.compile(r"\[\[([^\]|\n]+?)(?:\|([^\]\n]+))?\]\]")
_FENCE_RE = re.compile(r"^\s*(```|~~~)")
_H2_RE = re.compile(r"^##\s+(.+?)\s*#*\s*$")
_TABLE_SEP_RE = re.compile(r"^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)+\|?\s*$")
_DETAILS_RE = re.compile(r"<details\b", re.IGNORECASE)
_MERMAID_RE = re.compile(r"^\s*```mermaid\s*$", re.MULTILINE)


def _outside_fences(text: str) -> list[tuple[str, bool]]:
    """Each line with a flag telling whether it is outside a fenced code block."""
    result: list[tuple[str, bool]] = []
    in_fence = False
    for line in text.splitlines():
        if _FENCE_RE.match(line):
            result.append((line, False))
            in_fence = not in_fence
            continue
        result.append((line, not in_fence))
    return result


def h2_sections(text: str) -> list[tuple[str, str]]:
    """Split markdown into (heading, body) pairs at level-2 headings, ignoring headings inside code fences.

    Text before the first level-2 heading is returned under the heading "".
    """
    sections: list[tuple[str, list[str]]] = [("", [])]
    for line, outside in _outside_fences(text):
        m = _H2_RE.match(line) if outside else None
        if m:
            sections.append((m.group(1).strip(), []))
        else:
            sections[-1][1].append(line)
    out = [(h, "\n".join(body).strip()) for h, body in sections]
    return out if out[0][1] else out[1:]


def term_links(text: str) -> list[str]:
    """Slugs referenced with [[slug]] outside code fences, in order of appearance (with repeats)."""
    slugs: list[str] = []
    for line, outside in _outside_fences(text):
        if outside:
            slugs.extend(m.group(1).strip() for m in TERM_LINK_RE.finditer(line))
    return slugs


def count_mermaid(text: str) -> int:
    return len(_MERMAID_RE.findall(text))


def has_table(text: str) -> bool:
    lines = [line for line, outside in _outside_fences(text) if outside]
    return any(_TABLE_SEP_RE.match(line) and i > 0 and "|" in lines[i - 1] for i, line in enumerate(lines))


def count_details(text: str) -> int:
    return len(_DETAILS_RE.findall(text))


def exercises(text: str) -> list[tuple[str, str]]:
    """Exercises in exercises.md: every level-2 heading that starts with "Exercise"."""
    return [(h, body) for h, body in h2_sections(text) if h.lower().startswith("exercise")]


_MERMAID_BLOCK_RE = re.compile(r"^\s*```mermaid\s*$.*?^\s*```\s*$", re.MULTILINE | re.DOTALL)
_TAG_RE = re.compile(r"<[^>]+>")
_MD_PUNCT_RE = re.compile(r"[#*_`>|~]+")


def plain_text(text: str) -> str:
    """Markdown -> plain text for the search index: drops diagrams, tags and markup; keeps link text."""
    text = _MERMAID_BLOCK_RE.sub(" ", text)
    text = TERM_LINK_RE.sub(lambda m: m.group(2) or m.group(1).replace("-", " "), text)
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)  # [text](url) -> text
    text = _TAG_RE.sub(" ", text)
    text = re.sub(r"^\s*:?-{3,}.*$", " ", text, flags=re.MULTILINE)  # table separator rows
    text = _MD_PUNCT_RE.sub(" ", text)
    return re.sub(r"\s+", " ", text).strip()
