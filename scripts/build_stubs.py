#!/usr/bin/env python3
"""Phase 0 (P0.2): source/toc.json -> content/course.json + content/modules/chNN-<slug>/module.json stubs.

Writes structure only (titles, page ranges, IDs); no book text. Refuses to overwrite a module.json whose
content_status is not "stub", so it is safe to re-run.

Section rule (see docs/build/DECISIONS.md D-003): one section per TOC level-1 heading, except "Summary"
(folded into the module summary). Level-1 headings of 14 or more pages are split at level-2 boundaries as
listed in SPLITS. Section IDs (chNN.sMM) are permanent once written.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOC = ROOT / "source" / "toc.json"
CONTENT = ROOT / "content"
MIN_PER_PAGE = 3  # reading-companion estimate: book pages + app section

# (chapter, level-1 title) -> [(section title, [level-2 titles covered])]. The first group also covers the
# level-1 heading's own introduction.
SPLITS: dict[tuple[int, str], list[tuple[str, list[str]]]] = {
    (2, "Relational Model Versus Document Model"): [
        ("Relational vs. Document: Origins and the Object-Relational Mismatch",
         ["The Birth of NoSQL", "The Object-Relational Mismatch", "Many-to-One and Many-to-Many Relationships"]),
        ("Relational vs. Document: History and Today",
         ["Are Document Databases Repeating History?", "Relational Versus Document Databases Today"]),
    ],
    (2, "Graph-Like Data Models"): [
        ("Graph-Like Data Models: Property Graphs and Cypher",
         ["Property Graphs", "The Cypher Query Language", "Graph Queries in SQL"]),
        ("Graph-Like Data Models: Triple-Stores, SPARQL and Datalog",
         ["Triple-Stores and SPARQL", "The Foundation: Datalog"]),
    ],
    (3, "Data Structures That Power Your Database"): [
        ("Hash Indexes, SSTables and LSM-Trees", ["Hash Indexes", "SSTables and LSM-Trees"]),
        ("B-Trees, LSM-Trees Compared, and Other Indexes",
         ["B-Trees", "Comparing B-Trees and LSM-Trees", "Other Indexing Structures"]),
    ],
    (4, "Formats for Encoding Data"): [
        ("Formats for Encoding Data: Language-Specific Formats, JSON and XML",
         ["Language-Specific Formats", "JSON, XML, and Binary Variants"]),
        ("Thrift, Protocol Buffers and Avro", ["Thrift and Protocol Buffers", "Avro", "The Merits of Schemas"]),
    ],
    (5, "Leaderless Replication"): [
        ("Leaderless Replication and Quorums",
         ["Writing to the Database When a Node Is Down", "Limitations of Quorum Consistency",
          "Sloppy Quorums and Hinted Handoff"]),
        ("Detecting Concurrent Writes", ["Detecting Concurrent Writes"]),
    ],
    (7, "Weak Isolation Levels"): [
        ("Weak Isolation: Read Committed and Snapshot Isolation",
         ["Read Committed", "Snapshot Isolation and Repeatable Read"]),
        ("Weak Isolation: Lost Updates, Write Skew and Phantoms",
         ["Preventing Lost Updates", "Write Skew and Phantoms"]),
    ],
    (7, "Serializability"): [
        ("Serializability: Actual Serial Execution and Two-Phase Locking",
         ["Actual Serial Execution", "Two-Phase Locking (2PL)"]),
        ("Serializable Snapshot Isolation (SSI)", ["Serializable Snapshot Isolation (SSI)"]),
    ],
    (8, "Unreliable Clocks"): [
        ("Unreliable Clocks",
         ["Monotonic Versus Time-of-Day Clocks", "Clock Synchronization and Accuracy",
          "Relying on Synchronized Clocks"]),
        ("Process Pauses", ["Process Pauses"]),
    ],
    (9, "Linearizability"): [
        ("Linearizability: What It Is and When You Need It",
         ["What Makes a System Linearizable?", "Relying on Linearizability"]),
        ("Linearizability: Implementations and Cost",
         ["Implementing Linearizable Systems", "The Cost of Linearizability"]),
    ],
    (9, "Ordering Guarantees"): [
        ("Ordering, Causality and Sequence Numbers", ["Ordering and Causality", "Sequence Number Ordering"]),
        ("Total Order Broadcast", ["Total Order Broadcast"]),
    ],
    (9, "Distributed Transactions and Consensus"): [
        ("Atomic Commit and Two-Phase Commit",
         ["Atomic Commit and Two-Phase Commit (2PC)", "Distributed Transactions in Practice"]),
        ("Fault-Tolerant Consensus and Coordination Services",
         ["Fault-Tolerant Consensus", "Membership and Coordination Services"]),
    ],
    (10, "MapReduce and Distributed Filesystems"): [
        ("MapReduce: Job Execution and Joins",
         ["MapReduce Job Execution", "Reduce-Side Joins and Grouping", "Map-Side Joins"]),
        ("MapReduce: Workflow Outputs and Comparison with Databases",
         ["The Output of Batch Workflows", "Comparing Hadoop to Distributed Databases"]),
    ],
    (11, "Databases and Streams"): [
        ("Keeping Systems in Sync and Change Data Capture", ["Keeping Systems in Sync", "Change Data Capture"]),
        ("Event Sourcing, State and Immutability", ["Event Sourcing", "State, Streams, and Immutability"]),
    ],
    (11, "Processing Streams"): [
        ("Processing Streams: Uses and Reasoning About Time",
         ["Uses of Stream Processing", "Reasoning About Time"]),
        ("Stream Joins and Fault Tolerance", ["Stream Joins", "Fault Tolerance"]),
    ],
    (12, "Unbundling Databases"): [
        ("Unbundling Databases: Composing Storage and Designing Around Dataflow",
         ["Composing Data Storage Technologies", "Designing Applications Around Dataflow"]),
        ("Observing Derived State", ["Observing Derived State"]),
    ],
    (12, "Aiming for Correctness"): [
        ("Aiming for Correctness: End-to-End Arguments and Constraints",
         ["The End-to-End Argument for Databases", "Enforcing Constraints"]),
        ("Timeliness, Integrity, and Auditing", ["Timeliness and Integrity", "Trust, but Verify"]),
    ],
}

SLUG_OVERRIDES = {1: "reliable-scalable-maintainable", 8: "trouble-with-distributed-systems",
                  12: "future-of-data-systems"}


def slugify(text: str, max_words: int = 6) -> str:
    words = re.sub(r"[^a-z0-9]+", " ", text.lower().replace("’", "").replace("'", "")).split()
    stop = {"the", "a", "an", "and", "of", "vs", "to", "it", "with", "your", "for"}
    kept = [w for w in words if w not in stop] or words
    return "-".join(kept[:max_words])


def chapter_sections(ch: dict) -> list[dict]:
    toc = ch["toc"]
    by_title = {e["title"]: e for e in toc}
    sections: list[dict] = []
    level1 = [e for e in toc if e["level"] == 1 and e["title"] != "Summary"]
    for e in level1:
        idx = toc.index(e)
        subs = []
        for f in toc[idx + 1:]:
            if f["level"] == 1:
                break
            subs.append(f["title"])
        groups = SPLITS.get((ch["number"], e["title"]))
        if groups is None:
            sections.append({"title": e["title"], "pages": [e["page"], e["end_page"]], "covers": [e["title"], *subs]})
            continue
        covered = [t for _, ts in groups for t in ts]
        if sorted(covered) != sorted(subs):
            raise SystemExit(f"ch{ch['number']} {e['title']!r}: split covers {covered}, TOC has {subs}")
        for gi, (title, ts) in enumerate(groups):
            start = e["page"] if gi == 0 else by_title[ts[0]]["page"]
            end = by_title[ts[-1]]["end_page"]
            covers = ([e["title"]] if gi == 0 else []) + ts
            sections.append({"title": title, "pages": [start, end], "covers": covers})
    return sections


def main() -> int:
    toc = json.loads(TOC.read_text(encoding="utf-8"))
    course_parts = []
    for part in toc["parts"]:
        mod_ids = []
        for ch in part["chapters"]:
            n = ch["number"]
            mid = f"ch{n:02d}"
            mod_ids.append(mid)
            slug = SLUG_OVERRIDES.get(n) or slugify(ch["title"])
            mdir = CONTENT / "modules" / f"{mid}-{slug}"
            mfile = mdir / "module.json"
            if mfile.exists():
                existing = json.loads(mfile.read_text(encoding="utf-8"))
                if existing.get("content_status") != "stub":
                    print(f"skip {mfile.relative_to(ROOT)} (content_status={existing.get('content_status')})")
                    continue
            sections = []
            for i, s in enumerate(chapter_sections(ch), start=1):
                pages = s["pages"]
                sections.append({
                    "id": f"{mid}.s{i:02d}",
                    "title": s["title"],
                    "book_pages": pages,
                    "file": f"sections/{i:02d}-{slugify(s['title'])}.md",
                    "estimated_minutes": max(10, (pages[1] - pages[0] + 1) * MIN_PER_PAGE),
                    "covers": s["covers"],
                    "terms": [],
                    "key_takeaways": [],
                })
            module = {
                "id": mid,
                "part": part["part"],
                "order": n,
                "title": ch["title"],
                "slug": slug,
                "book_pages": ch["body_pages"],
                "references_pages": ch["references_pages"],
                "content_status": "stub",
                "summary": "",
                "learning_objectives": [],
                "prerequisites": [],
                "sections": sections,
            }
            mdir.mkdir(parents=True, exist_ok=True)
            mfile.write_text(json.dumps(module, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            print(f"{mid} {slug}: {len(sections)} sections")
        course_parts.append({
            "number": part["part"],
            "title": part["title"],
            "intro_pages": part.get("intro_pages"),
            "modules": mod_ids,
        })
    course = {
        "id": "ddia",
        "title": "Designing Data-Intensive Applications",
        "author": "Martin Kleppmann",
        "edition": toc["edition"],
        "page_numbers": "Printed page numbers of the 1st edition, First Release (March 2017).",
        "parts": course_parts,
    }
    (CONTENT / "course.json").write_text(json.dumps(course, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("wrote content/course.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
