#!/usr/bin/env python3
"""Phase 0 extraction: source/ddia.pdf -> source/toc.json + source/extracted/*.md.

Run once (via `make extract`). Needs poppler-utils (pdftotext). Output stays in source/ (gitignored).

The PDF's printed table of contents is the source of truth for structure. Page numbers in the output are the
book's printed page numbers (book page = PDF page - PAGE_OFFSET for this copy, verified by the chapter-opening
pages). Each extract carries `<!-- p.N -->` markers so later sessions can fetch a page range with sed/grep.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PDF = ROOT / "source" / "ddia.pdf"
OUT_TOC = ROOT / "source" / "toc.json"
OUT_DIR = ROOT / "source" / "extracted"

TOC_PDF_PAGES = (9, 14)
PAGE_OFFSET = 22  # printed page 1 is PDF page 23 (checked at chapter openers, Glossary and Index)
EDITION = "1st edition, First Release (O'Reilly, March 2017; revision 2017-03-01)"
SOFT_HYPHEN = "‐"  # the typesetter's line-break hyphen

PART_RE = re.compile(r"^\s*Part (I{1,3})\.\s+(.+?)\s*$")
CHAPTER_RE = re.compile(r"^\s*(\d+)\.\s+(.+?)(?:\s*\.\s*){3,}\s*(\d+)\s*$")
ENTRY_RE = re.compile(r"^(\s+)(\S.*?)\s{2,}(\d+)\s*$")
BACKMATTER_RE = re.compile(r"^\s*(Glossary|Index)(?:\s*\.\s*){3,}\s*(\d+)\s*$")
ROMAN = {"I": 1, "II": 2, "III": 3}


def pdftotext(first: int, last: int, layout: bool = False) -> str:
    args = ["pdftotext", "-f", str(first), "-l", str(last)]
    if layout:
        args.append("-layout")
    return subprocess.run([*args, str(PDF), "-"], check=True, capture_output=True, text=True).stdout


def num_pages() -> int:
    info = subprocess.run(["pdfinfo", str(PDF)], check=True, capture_output=True, text=True).stdout
    return int(re.search(r"^Pages:\s+(\d+)", info, re.M).group(1))  # type: ignore[union-attr]


def book_to_pdf(page: int) -> int:
    return page + PAGE_OFFSET


# --------------------------------------------------------------------------- TOC


def parse_toc() -> tuple[list[dict], dict[str, int]]:
    """Returns (parts, backmatter start pages such as {"Glossary": 553, "Index": 559})."""
    parts: list[dict] = []
    backmatter: dict[str, int] = {}
    chapter: dict | None = None
    for pdf_page in range(TOC_PDF_PAGES[0], TOC_PDF_PAGES[1] + 1):
        lines = pdftotext(pdf_page, pdf_page, layout=True).splitlines()
        entries = []
        for line in lines:
            if "Table of Contents" in line or not line.strip():
                continue
            if m := BACKMATTER_RE.match(line):
                backmatter[m.group(1)] = int(m.group(2))
                chapter = None
                continue
            if m := PART_RE.match(line):
                parts.append({"part": ROMAN[m.group(1)], "title": m.group(2).strip(), "chapters": []})
                continue
            if m := CHAPTER_RE.match(line):
                chapter = {"number": int(m.group(1)), "title": m.group(2).strip(), "start_page": int(m.group(3)),
                           "toc": []}
                parts[-1]["chapters"].append(chapter)
                continue
            if (m := ENTRY_RE.match(line)) and chapter is not None:
                entries.append((len(m.group(1)), m.group(2).strip(), int(m.group(3)), chapter))
        if not entries:
            continue
        base = min(e[0] for e in entries)  # indentation differs per TOC page; level is relative
        for indent, title, page, ch in entries:
            ch["toc"].append({"level": 1 if indent <= base else 2, "title": title, "page": page})
    return parts, backmatter


# --------------------------------------------------------------------------- page classification


def first_lines(pdf_page: int, n: int = 3) -> list[str]:
    return [ln.strip() for ln in pdftotext(pdf_page, pdf_page).splitlines() if ln.strip()][:n]


def find_reference_starts(chapters: list[dict], last_page: int) -> None:
    """References follow each chapter's Summary; the first page with a '[1] ' entry starts them."""
    for i, ch in enumerate(chapters):
        summary = next((e["page"] for e in ch["toc"] if e["title"] == "Summary"), ch["start_page"])
        nxt = chapters[i + 1]["start_page"] if i + 1 < len(chapters) else last_page + 1
        ch["references_start"] = None
        for page in range(summary, nxt):
            text = pdftotext(book_to_pdf(page), book_to_pdf(page))
            if re.search(r"^\[1\] ", text, re.M):
                ch["references_start"] = page
                break


# --------------------------------------------------------------------------- text cleaning

FOOTER_RE = [
    re.compile(r"^\d+\s*\|\s*(Chapter \d+:|Part [IVX]+|Table of Contents|About this Book).*$"),
    re.compile(r"^.{3,90}\s\|\s*\d+$"),
    re.compile(r"^[ivxlc\d]+$"),
]


def clean_page(text: str) -> str:
    """Clean one page of `pdftotext -layout` output. Keeps the book's line breaks (grep-friendly)."""
    lines = [ln.rstrip() for ln in text.replace("\f", "").splitlines()]
    while lines and not lines[-1].strip():
        lines.pop()
    while lines and not lines[0].strip():
        lines.pop(0)
    # Drop the running header/footer: the last line in layout mode (e.g. "2 | Chapter 1: ..." or "Reliability | 5").
    if lines and any(r.match(lines[-1].strip()) for r in FOOTER_RE):
        lines.pop()
        while lines and not lines[-1].strip():
            lines.pop()
    # Remove the common left margin.
    indents = [len(ln) - len(ln.lstrip()) for ln in lines if ln.strip()]
    margin = min(indents) if indents else 0
    lines = [ln[margin:] for ln in lines]
    # Rejoin words broken across lines with the typesetter's hyphen: move the tail up to the previous line.
    for i in range(len(lines) - 1):
        if lines[i].endswith(SOFT_HYPHEN):
            nxt = lines[i + 1].lstrip()
            head, _, rest = nxt.partition(" ")
            lines[i] = lines[i][:-1] + head
            lines[i + 1] = rest
    # Collapse runs of blank lines.
    out: list[str] = []
    for ln in lines:
        if ln.strip() or (out and out[-1].strip()):
            out.append(ln)
    return "\n".join(out).strip("\n")


def mark_headings(text: str, headings: dict[str, int]) -> str:
    def repl(m: re.Match[str]) -> str:
        line = m.group(0).strip()
        level = headings.get(line)
        return f"\n{'#' * (level + 1)} {line}\n" if level else m.group(0)

    return re.sub(r"^.+$", repl, text, flags=re.M)


# --------------------------------------------------------------------------- main


def chapter_end(ch: dict, chapters: list[dict], parts: list[dict], last_page: int) -> int:
    """Last printed page belonging to the chapter (including references)."""
    idx = chapters.index(ch)
    if idx + 1 < len(chapters):
        nxt_start = chapters[idx + 1]["start_page"]
        # A part opener (title page + intro) may sit between chapters.
        for p in parts:
            if p["chapters"] and p["chapters"][0] is chapters[idx + 1] and p.get("intro_pages"):
                nxt_start = p["intro_pages"][0]
        return nxt_start - 1
    return last_page


def main() -> int:
    if not PDF.exists():
        print(f"missing {PDF}", file=sys.stderr)
        return 1
    total = num_pages()
    parts, backmatter = parse_toc()
    chapters = [c for p in parts for c in p["chapters"]]
    # The last chapter ends where the back matter (Glossary) begins.
    last_page = min(backmatter.values()) - 1 if backmatter else total - PAGE_OFFSET

    # Locate part openers ("PART I" title pages) between chapters.
    for pdf_page in range(1, total + 1):
        head = first_lines(pdf_page, 2)
        if head and re.fullmatch(r"PART (I{1,3})", head[0]):
            part = next(p for p in parts if p["part"] == ROMAN[head[0].split()[1]])
            first_ch = book_to_pdf(part["chapters"][0]["start_page"])
            part["intro_pdf_pages"] = [pdf_page, first_ch - 1]
            part["intro_pages"] = [pdf_page - PAGE_OFFSET, first_ch - 1 - PAGE_OFFSET]

    find_reference_starts(chapters, last_page)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    for ch in chapters:
        end = chapter_end(ch, chapters, parts, last_page)
        body_end = (ch["references_start"] - 1) if ch["references_start"] else end
        ch["end_page"] = end
        ch["body_pages"] = [ch["start_page"], body_end]
        ch["references_pages"] = [ch["references_start"], end] if ch["references_start"] else None
        # Page range for each TOC entry: from its page to the page where the next entry at the same or a
        # higher level starts (end pages overlap by one page because sections start mid-page).
        toc = ch["toc"]
        for i, e in enumerate(toc):
            nxt = next((f["page"] for f in toc[i + 1:] if f["level"] <= e["level"]), None)
            e["end_page"] = max(e["page"], nxt) if nxt is not None else body_end
        headings = {e["title"]: e["level"] for e in toc}
        nn = f"{ch['number']:02d}"
        out = [f"# Chapter {ch['number']}: {ch['title']}", "",
               f"<!-- book pages {ch['start_page']}-{end}; body {ch['body_pages'][0]}-{body_end}; "
               f"pdf = book + {PAGE_OFFSET} -->", ""]
        for page in range(ch["start_page"], end + 1):
            if page == ch["references_start"]:
                out += ["<!-- references -->", "## References", ""]
            text = clean_page(pdftotext(book_to_pdf(page), book_to_pdf(page), layout=True))
            if page == ch["start_page"]:
                text = re.sub(r"^\s*CHAPTER \d+\s*\n", "", text)
            out += [f"<!-- p.{page} -->", mark_headings(text, headings), ""]
        (OUT_DIR / f"ch{nn}.md").write_text("\n".join(out), encoding="utf-8")
        ch.pop("references_start")

    for p in parts:
        if p.get("intro_pages"):
            a, b = p["intro_pages"]
            if a < 1:  # opener sits before printed page 1; record PDF pages instead
                p["intro_pages"] = None
            out = [f"# Part {p['part']}: {p['title']}", ""]
            for page in range(a, b + 1):
                marker = f"<!-- p.{page} -->" if page >= 1 else f"<!-- pdf.{book_to_pdf(page)} -->"
                out += [marker, clean_page(pdftotext(book_to_pdf(page), book_to_pdf(page), layout=True)), ""]
            (OUT_DIR / f"part{p['part']}.md").write_text("\n".join(out), encoding="utf-8")

    # The book's own glossary: for checking term coverage only. App definitions are always written fresh.
    if "Glossary" in backmatter:
        g_start = backmatter["Glossary"]
        g_end = backmatter.get("Index", g_start + 1) - 1
        out = ["# Glossary (book back matter)", ""]
        for page in range(g_start, g_end + 1):
            out += [f"<!-- p.{page} -->", clean_page(pdftotext(book_to_pdf(page), book_to_pdf(page), layout=True)), ""]
        (OUT_DIR / "glossary.md").write_text("\n".join(out), encoding="utf-8")

    toc_doc = {
        "source": "source/ddia.pdf",
        "edition": EDITION,
        "page_offset": PAGE_OFFSET,
        "pdf_pages": total,
        "notes": [
            "Page numbers are this copy's printed page numbers; PDF page = book page + page_offset.",
            "Back matter: Glossary and Index start pages are in `backmatter`; glossary text is in extracted/glossary.md.",
            "TOC level 1 = top-level heading inside a chapter; level 2 = its subsections.",
        ],
        "parts": parts,
        "backmatter": backmatter,
    }
    OUT_TOC.write_text(json.dumps(toc_doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for ch in chapters:
        print(f"ch{ch['number']:02d} {ch['title'][:45]:45} pages {ch['start_page']}-{ch['end_page']} "
              f"body {ch['body_pages']} entries {len(ch['toc'])}")
    for p in parts:
        print(f"part {p['part']} {p['title']} intro {p.get('intro_pages')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
