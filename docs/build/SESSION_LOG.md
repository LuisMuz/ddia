# Session log

Newest first. Each entry: date, unit, what was done, how it was verified, what comes next, open questions.

## 2026-12-07 · X6 Final audit
- **Done:**
  - Rechecked all 89 resource URLs (87 HTTP 200; the 2 MySQL pages block scripts but load through the fetch tool).
  - Audited all 289 quiz answers: no shape problems, and the 7 explanation flags were read and found correct.
  - Restated 14 true/false statements as true claims, since 39 of 46 had been False (now 21 True, 25 False).
  - Gave the 4 select-all questions that had every option correct one wrong option each.
  - Wrote `docs/build/AUDIT.md` with per-chapter content figures.
- **Verified:**
  - `validate --strict --verbose` 0/0/0; a fresh-database sync works.
  - `make lint` is clean; `make test` 129 + 49 passed; the production build succeeds.
  - A clean clone sets up and passes tests by following the README, with no `source/` or databases tracked.
- **Next:** none. Every unit in the ledger is done.
- **Open questions:** the Checkpoint A review request is still open; apply the feedback when it arrives. Answers given
  before the quiz edits keep their recorded points.

## 2026-12-07 · X5 Polish: dark mode, responsive, accessibility, README
- **Done:** Night chart tokens (`data-theme`, else the system preference), a header toggle that remembers the choice,
  an inline script so a saved theme applies before first paint, and Mermaid re-rendered with a night palette. Phones:
  the six-item nav becomes a three-column grid under `sm`, the theme toggle shrinks to its icon, and the
  continue-reading button keeps to one line. Accessibility: a `field` border token (3.5:1 day, 5.0:1 night) replaces
  the 1.7:1 divider colour on inputs, selects and chips; the audit and two accepted exceptions are in
  `docs/ACCESSIBILITY.md`. The README now describes the study loop and every page.
- **Verified:** `make test` 129 + 49 passed; lint clean. In Chrome: theme switch with diagrams re-themed; no sideways
  scroll at 390 px on 13 pages; structure audit (names, labels, headings, ids) clean on 14 pages.
- **Next:** X6 (final audit).
- **Open questions:** the Checkpoint A review request is still open. The browser window could not be resized, so phone
  checks used a 390 px iframe.

## 2026-12-07 · X4 Mixed practice, final exam, interview drill
- **Done:** `GET /api/practice/{mixed,exam,drill}` draws a seeded set across chapters, one chapter at a time, weak and
  unpractised concepts first; `POST`/`GET …/attempts` store and list attempts keyed by mode in
  `learner_quiz_attempts`, so they feed section and concept mastery. Exam: 3 auto-graded questions per chapter across
  difficulties, 60 minutes suggested, answers at the end. Drill: open questions with the section's interview angle,
  4 minutes each. `/practice` hub (chapter picker, size) and `/practice/:mode?seed=` runs; `QuestionCard` gained
  context and after-reveal slots. The dashboard titles practice attempts, and survey links send them to `/practice`.
- **Verified:** `make test` 129 + 48 passed; ruff, mypy, tsc, eslint, prettier clean; exam of 36 questions drawn
  from the real content; hub, drill and exam checked in Chrome.
- **Next:** X5 (polish: dark mode, responsive layout, keyboard navigation, accessibility audit, README).
- **Open questions:** the Checkpoint A review request is still open. The nav now has six items; X5 should check it
  on narrow screens.

## 2026-12-07 · X3 Concept map
- **Done:** `GET /api/concepts` (chapters with prerequisites and part, every term in course order with its mastery
  score, related-term edges deduplicated to one per pair). `/concepts` page in the nav: each chapter is a route with
  a stop per term in teaching order, shaped by practice state (hollow, half, filled, ochre ring); choosing a term
  draws curves to its related terms and fills a side panel (definition, mastery, related terms, where it is taught,
  chapter prerequisites). Prerequisite arcs sit in the left margin, inked for the selected chapter. Opens on the
  weakest concept; `?term=` selects; one tab stop with arrow keys, Home and End. Term pages link to it.
- **Verified:** `make test` 123 + 43 passed; ruff, mypy, tsc, eslint, prettier clean; 358 terms, 586 pairs and 12
  chapters rendered in Chrome, keyboard movement and selection checked.
- **Next:** X4 (mixed practice, final exam, interview drill).
- **Open questions:** the Checkpoint A review request is still open. Narrow screens scroll the map sideways (X5).

## 2026-12-07 · X2 Spaced repetition and mastery
- **Done:** `learner_card_reviews` (migration 0003), an append-only review log; each card's SM-2 schedule is derived
  by replaying it. `GET /api/review/due` (due first, then up to 20 new cards a day from sections marked done) and
  `POST /api/review/{card}`. Concept mastery is an EMA (alpha 0.3) over quiz points and card grades; it drives the
  weak list and the new `study_next` (due reviews, weakest concept, new cards, then reading). Export version 2
  carries card reviews; version 1 still imports. Frontend: `/review` page (answer folded until Space, grades on 1–4
  with interval hints, Again repeats once at the end), a waiting count in the header, due reviews as the chart's
  primary action, and a Reviews section first on the survey report. Settings live in `ReviewSettings`.
- **Verified:** `make test` 120 + 38 passed; ruff, mypy, tsc, eslint and prettier clean; review flow and chart
  surfacing checked in Chrome against the smoke DB.
- **Next:** X3 (concept map: graph of terms and module prerequisites).
- **Open questions:** the Checkpoint A review request is still open. Day boundaries for "new cards today" are UTC.

## 2026-12-07 · X1 Consolidate the glossary
- **Done:** checked all 358 terms. No name or alias collisions. Near-duplicates by name or definition are distinct
  concepts. No orphans: every term is linked from prose and listed in a section. Added 7 aliases the sections already
  use (XA, CAP, HLL, operation ID, logical timestamp, map-side hash join, log-based broker). Related links are now
  two-way up to 8 per term, cross-chapter first, plus 15 curated cross-chapter pairs: 275 entries added, 34 left
  one-way at hub terms.
- **Verified:** `validate --strict` 0/0; `make test` 111 + 32 passed.
- **Next:** X2 (spaced repetition, SM-2, and the mastery model).
- **Open questions:** the Checkpoint A review request is still open.

## 2026-12-07 · D Checkpoint D: Part III cross-linked, tagged v0.4-part3
- **Done:** 29 cross-chapter glossary links within Part III (first plain mention per section). Skipped generic or
  ambiguous matches: stream, event, command, HBase's write path, an ACID integrity constraint, stragglers meaning late
  events, and product names (Spark, Kafka). README status now says all 12 chapters are written. Tag `v0.4-part3`.
- **Verified:** `validate --strict` 0/0 across all content; `make test` 111 + 32 passed.
- **Next:** X1 (consolidate glossary: dedupe, aliases, related links across chapters).
- **Open questions:** the Checkpoint A review request is still open.

## 2026-12-07 · C12b Chapter 12: correctness, integrity, ethics (module complete)
- **Done:** sections 12.4 (the end-to-end argument, operation IDs, uniqueness through partitioned logs, transfers
  without 2PC; pp. 515–524), 12.5 (timeliness versus integrity, loosely interpreted constraints, coordination-avoiding
  systems, trust but verify, auditability, Merkle trees; pp. 524–533) and 12.6 (predictive analytics, bias, feedback
  loops, surveillance, consent, privacy, legislation, chapter summary; pp. 533–544). 13 terms, 16 questions
  (5 scenarios), 24 cards, exercise 3, 4 resources opened on 2026-12-07. Module complete: 22 terms, 31 questions (32%
  scenarios), 45 cards, 3 exercises, 8 resources + 3 todo. All 12 chapters are now written.
- **Verified:** `validate --strict` 0/0; `make test` 111 + 32 passed; the three new diagrams render at 90% or more.
- **Next:** see `next_unit` in the ledger (Checkpoint D).
- **Open questions:** the Checkpoint A review request is still open. The quiz commit c464810 says five scenarios but
  added four; f09d21d added the fifth and records the correction.

## 2026-12-07 · C12a Chapter 12: data integration, unbundling, derived state
- **Done:** sections 12.1 (data integration, ordering writes through one log, derived data versus distributed
  transactions, limits of total order, causality, reprocessing, lambda versus unified processing; pp. 489–499), 12.2
  (unbundling databases, federation versus unbundling, designing around dataflow, stream processors versus services;
  pp. 499–509) and 12.3 (write and read paths, offline-first clients, pushing changes, reads as events; pp. 509–515).
  9 terms, 15 questions (5 scenarios), 21 cards, 2 exercises, 4 resources opened on 2026-12-07.
- **Verified:** `validate --strict` 0/0; `make test` 111 + 32 passed; the three diagrams render, and 12.3 was cut from
  822 to 544 px wide so it shows at full size.
- **Next:** C12b (sections 12.4–12.6; finalizes the chapter 12 module).
- **Open questions:** the Checkpoint A review request is still open. resources_todo has Kreps's "The Log" (404) and
  Ink & Switch's local-first essay (empty page).

## 2026-12-07 · C11b Chapter 11: time, joins, fault tolerance (module complete)
- **Done:** sections 11.4 (uses of stream processing, CEP, analytics, materialized views, search on streams, event
  versus processing time, stragglers, device clocks, window types; pp. 464–472) and 11.5 (stream-stream, stream-table
  and table-table joins, time dependence and slowly changing dimensions, microbatching, checkpointing, atomic commit,
  idempotence, state recovery, chapter summary; pp. 472–481). 17 terms, 13 questions (4 scenarios), 26 cards,
  exercise 3 (event-time windows, stream joins, effectively-once writes), 4 resources opened on 2026-12-07. Module
  complete: 32 terms, 29 questions (31% scenarios), 52 cards, 3 exercises, 8 resources + 1 todo.
- **Verified:** `validate --strict` 0/0; `make test` 111 + 32 passed; both new diagrams render at 90% scale.
- **Next:** C12a (Chapter 12, The Future of Data Systems).
- **Open questions:** the Checkpoint A review request is still open.

## 2026-12-07 · C11a Chapter 11: event streams, CDC, event sourcing
- **Done:** sections 11.1 (chapter introduction, messaging systems, direct messaging, brokers, acknowledgments,
  partitioned logs, offsets, retention and replay; pp. 439–451), 11.2 (databases and streams, dual writes, change data
  capture, initial snapshots, log compaction, change stream APIs; pp. 451–457) and 11.3 (event sourcing, commands
  versus events, state and immutability, CQRS, concurrency control, limits of immutability; pp. 457–464). 15 terms,
  16 questions (5 scenarios), 26 cards, 2 exercises (RabbitMQ versus Kafka; dual writes to Debezium CDC and an
  event-sourced cart), 4 resources opened on 2026-12-07 plus 1 in `resources_todo` (Kafka design docs: redirect stub).
  Module stays `stub` until C11b.
- **Verified:** `validate --strict` 0/0; `make test` 111 + 32 passed; all three diagrams render at 79% scale or more.
- **Next:** C11b, sections 11.4–11.5 (processing streams, time, joins, fault tolerance; pp. 464–479).
- **Open questions:** the Checkpoint A review request is still open.

## 2026-12-07 · C10b Chapter 10: beyond MapReduce (module complete)
- **Done:** section 10.4 (materialization of intermediate state, dataflow engines, recomputation from lineage and
  determinism, Pregel and iterative graph processing, declarative high-level APIs, chapter summary; pp. 419–431).
  9 terms, 7 questions (3 scenarios), 17 cards, exercise 3 (materialized stages vs one Spark job, join plans,
  nondeterministic recomputation, PageRank as supersteps), 4 resources opened on 2026-12-07 (RDD and Pregel papers,
  COST, Spark SQL tuning). Module complete: 30 terms, 25 questions (36% scenarios), 50 cards, 3 exercises,
  8 resources + 1 todo (GNU sort manual: HTTP 429).
- **Verified:** `validate --strict` 0/0; `make test` 111 + 32 passed; the 10.4 diagram was redrawn after the browser
  check (Mermaid put the two subgraphs side by side, too small to read).
- **Next:** C11a (Chapter 11, Stream Processing).
- **Open questions:** the Checkpoint A review request is still open.

## 2026-12-07 · C10a Chapter 10: Unix tools and MapReduce
- **Done:** sections 10.1 (Part III introduction on systems of record and derived data, online/batch/stream systems,
  log analysis with Unix tools, sort versus hash aggregation, the Unix philosophy; pp. 385–388, 389–397), 10.2 (HDFS,
  MapReduce execution and workflows, reduce-side sort-merge joins, grouping, skew, map-side joins; pp. 397–411) and
  10.3 (search indexes and key-value stores as outputs, human fault tolerance, Hadoop versus MPP databases,
  preemption; pp. 411–419). 21 terms, 18 questions (6 scenarios), 33 cards, 2 exercises (sort versus hash under
  memory limits; mini MapReduce with joins, a hot key and versioned outputs), 4 resources opened on 2026-12-07 plus
  1 in `resources_todo` (GNU sort manual: HTTP 429). Module stays `stub` until C10b.
- **Verified:** `validate --strict` 0/0; `make test` 111 + 32 passed; all three diagrams render near natural size
  (the pipeline and join diagrams were regrouped after the browser check).
- **Next:** C10b, section 10.4 (Beyond MapReduce; pp. 419–430), then finalize the module.
- **Open questions:** the Checkpoint A review request is still open.

## 2026-12-07 · Checkpoint C: Part II complete
- **Done:** cross-linked Part II: 77 first mentions, per section, of terms defined in another Part II chapter now
  link to their glossary entries (for example clock skew in chapter 5, two-phase commit in chapter 7, snapshot
  isolation and write skew in chapter 9). Generic words such as leader, transaction and conflict stay unlinked.
  24 glossary entries gained 27 cross-chapter related terms. README status updated. Tagged `v0.3-part2`.
- **Verified:** `validate --strict` 0 errors, 0 warnings; `make test` 111 + 32 passed; lint clean; cross-chapter
  links and term cards open in the browser (9.4).
- **Next:** C10a (Chapter 10, Batch Processing).
- **Open questions:** the Checkpoint A review request is still open.

## 2026-12-07 · F-diagram-zoom Zoomable diagram modal (user feedback)
- **Done:** user feedback said large diagrams render with tiny text. Every diagram now has an "Enlarge" button in its
  top-right corner (the figure gained top padding so the button does not cover it). It opens `DiagramZoom`, a native
  `<dialog>` portalled to `<body>` and titled with the diagram's caption. It starts fitted to the screen (up to 3×);
  zoom with the buttons, the + / − / 0 keys or Ctrl+scroll (25–400%, keeping the centre in place); pan by dragging or
  scrolling. Escape or Close returns focus to the button. The enlarged copy rewrites the SVG ids so markers and scoped
  styles stay unique.
- **Verified:** 4 new tests (frontend 32 passed), typecheck, lint and build pass; checked in Chrome on ch05.s04.
- **Next:** Checkpoint C (still paused at the user's request; see its resume note).
- **Open questions:** none.

## 2026-12-07 · C09c Chapter 9: two-phase commit and consensus (paused here)
- **Done:** sections 9.6 (atomic commit, 2PC as a system of promises, coordinator failure, 3PC, XA and in-doubt locks;
  pp. 352–364) and 9.7 (consensus properties, epochs and overlapping quorums, limits of consensus, coordination and
  membership services, chapter summary; pp. 364–375). The module range is now 321–375 so the summary, which ends on
  p. 375, is covered. 8 terms (ch09 total 22), quiz now 35 (11 scenarios), 40 cards, a third exercise (strand a
  PostgreSQL 2PC, then compare with etcd Raft elections), 8 verified resources (PostgreSQL PREPARE TRANSACTION and the
  Raft paper added). Module meta set; chapter 9 is complete and so is all of Part II's content.
- **Verified:** `validate --strict` clean; `make test` 111 + 28 passed; all ch09 diagrams checked visually (the 9.7
  quorum flow was redrawn horizontally).
- **Next:** Checkpoint C (cross-link Part II terms, validator clean across the part, tag v0.3-part2). The user asked to
  stop after this module, so the session paused before starting it.
- **Open questions:** Checkpoint A review feedback is still open. `resources_todo` in ch09: Kreps "The Log" (404),
  FLP paper (verified, but no slot left under the 8-resource cap).

## 2026-12-07 · C09b Chapter 9: ordering and total order broadcast
- **Done:** sections 9.4 (causality as a partial order, causal vs linearizable consistency, sequence number
  generators, Lamport timestamps, why timestamps cannot enforce uniqueness; pp. 339–348) and 9.5 (total order
  broadcast, its uses, linearizable storage on a log and the reverse, equivalence to consensus; pp. 348–352). 7 terms,
  quiz now 23 (7 scenarios), 25 cards, a second exercise (Lamport clocks and log-based uniqueness), 2 more resources
  (Lamport, Schneider). Kreps's "The Log" (404) is in `resources_todo`.
- **Verified:** `validate` clean; `make test` 111 + 28 passed; diagrams render.
- **Next:** C09c (sections 9.6–9.7: atomic commit and 2PC, fault-tolerant consensus, coordination services; module
  complete).
- **Open questions:** none.

## 2026-12-07 · C09a Chapter 9: consistency guarantees and linearizability
- **Done:** sections 9.1 (consensus as an abstraction, weakness of eventual consistency; pp. 321–324, now including
  the chapter introduction), 9.2 (definition of linearizability, vs serializability, when you need it; pp. 324–332) and
  9.3 (which replication methods are linearizable, the strict-quorum race, CAP and its flaws, the latency cost;
  pp. 332–339). 7 terms, quiz 12 (4 scenarios), 13 cards, 1 exercise (linearizability checker plus an etcd
  partition), 4 verified resources (Jepsen, Herlihy & Wing, Kleppmann on CP/AP, Brewer).
- **Verified:** `validate` clean; `make test` 111 + 28 passed; diagrams checked visually (the quorum diagram was
  redrawn with 5 lifelines).
- **Next:** C09b (sections 9.4–9.5: ordering, causality, sequence numbers, total order broadcast).
- **Open questions:** none.

## 2026-12-07 · C08b Chapter 8: pauses, knowledge and truth
- **Done:** section 8.4 (leases, pause sources, hard real-time, GC mitigation; pp. 295–300) and 8.5 (majority
  decisions, fencing tokens, Byzantine faults, system models, safety and liveness, models vs reality, chapter summary;
  pp. 300–311). 10 terms (ch08 total 23), quiz 23 (8 scenarios), 36 cards, a third exercise (fencing-token lab with
  etcd), 8 verified resources (Kleppmann on locking, the Byzantine Generals and Lamport clocks papers added; PDFs
  checked locally). Module meta set; chapter 8 is complete.
- **Verified:** `validate --strict` clean; `make test` 111 + 28 passed; diagrams checked visually.
- **Next:** C09a (chapter 9, Consistency and Consensus).
- **Open questions:** none. `resources_todo`: Bailis & Kingsbury "The Network is Reliable", PBFT.

## 2026-12-07 · C08a Chapter 8: faults, networks and clocks
- **Done:** sections 8.1 (partial failure, HPC vs cloud, reliable from unreliable; pp. 273–277, now including the
  chapter introduction), 8.2 (asynchronous networks, faults in practice, detection, timeouts and queueing, circuit vs
  packet switching; pp. 277–287) and 8.3 (time-of-day vs monotonic clocks, NTP accuracy, LWW ordering, confidence
  intervals, TrueTime; pp. 287–295). 13 terms, quiz 12 (4 scenarios), 20 cards, 2 exercises (netem with Phi Accrual,
  clocks with LWW and TrueTime), 5 verified resources. Bailis and Kingsbury and Lamport (both 403) are in
  `resources_todo`.
- **Verified:** `validate` clean; `make test` 111 + 28 passed; diagrams checked visually.
- **Next:** C08b (sections 8.4–8.5: process pauses; knowledge, truth and lies; module complete).
- **Open questions:** none.

## 2026-12-07 · C07b Chapter 7: serializability (module complete)
- **Done:** sections 7.4 (why serializability, actual serial execution, stored procedures, partitioning limits, 2PL,
  deadlocks, predicate and index-range locks; pp. 251–261) and 7.5 (pessimistic vs optimistic, SSI's two checks,
  performance, chapter summary; pp. 261–267). 10 terms (29 in chapter), quiz 25 (9 scenarios), 42 cards, exercise 3
  (three serializable schemes compared), resources at the cap of 8. The H-Store paper link is dead, so it is in
  `resources_todo`. ch07 is `complete`.
- **Verified:** `validate --strict` clean; `make test` 111 + 28 passed; diagrams render (2PL flow redrawn after a
  visual check).
- **Next:** C08a (Chapter 8, The Trouble with Distributed Systems, first half).
- **Open questions:** none.

## 2026-12-07 · C07a Chapter 7: ACID and weak isolation
- **Done:** sections 7.1 (why transactions, ACID letter by letter, durability caveats, single- vs multi-object
  operations, retries; pp. 221–233, now including the chapter introduction), 7.2 (read committed, read skew,
  snapshot isolation and MVCC visibility, repeatable-read naming; pp. 233–242) and 7.3 (lost updates and fixes, write
  skew, phantoms, materializing conflicts; pp. 242–251). 19 terms, quiz 15 (5 scenarios), 26 cards, 2 exercises
  (PostgreSQL anomaly lab, a tiny MVCC store), 5 verified resources (Berenson et al. checked from its PDF).
- **Verified:** `validate` clean; `make test` 111 + 28 passed; sequence diagrams checked visually.
- **Next:** C07b (sections 7.4–7.5: serial execution, 2PL, SSI; module complete).
- **Open questions:** none.

## 2026-12-07 · C06 Chapter 6: Partitioning (module complete)
- **Done:** five sections (pp. 199–217): partitioning with replication; key-range, hash and compound-key
  partitioning and hot keys; local vs global secondary indexes; rebalancing (mod N, fixed, dynamic, per-node,
  automatic vs manual); request routing, MPP and the chapter summary. 17 terms, quiz 17 (7 scenarios), 26 cards,
  2 exercises, 4 verified resources (Karger paper checked from its PDF). HBase docs (legacy) and ZooKeeper overview
  (404) are in `resources_todo`.
- **Verified:** `validate --strict` clean; `make test` 111 + 28 passed; diagrams render without errors or overflow
  (6.2 redrawn after a visual check).
- **Next:** C07a (Chapter 7, Transactions, first half).
- **Open questions:** none.

## 2026-12-07 · C05b Chapter 5: leaderless replication and concurrent writes (module complete)
- **Done:** sections 5.4 (Dynamo-style replication, read repair, anti-entropy, quorums and their limits, sloppy quorums,
  hinted handoff, multi-datacenter; pp. 177–184) and 5.5 (LWW, happens-before, the version-number algorithm, siblings
  and tombstones, version vectors, chapter summary; pp. 184–193). 10 terms (37 in the chapter), quiz 23 (10
  scenarios), 46 cards, exercise 3 (leaderless store simulator), resources at the cap of 8 (Dynamo paper checked from
  its PDF; the local-first essay verified at its /essay/ URL and moved out of `resources_todo`). ch05 is `complete`.
- **Verified:** `validate --strict` clean; `make test` 111 + 28 passed; diagrams render without errors or overflow.
- **Next:** C06 (Chapter 6, Partitioning).
- **Open questions:** none.

## 2026-12-07 · C05a Chapter 5: leaders, replication lag, multi-leader
- **Done:** sections 5.1 (Part II introduction, leader-based replication, sync vs async, new followers, failover,
  replication log formats; pp. 145–148, 151–161), 5.2 (eventual consistency, read-your-writes, monotonic reads,
  consistent prefix reads; pp. 161–168) and 5.3 (multi-leader use cases, conflicts and resolution, topologies;
  pp. 168–177). 27 terms, 13 questions (6 scenarios), 31 cards, 2 exercises (PostgreSQL lag lab; two-leader calendar
  with LWW, siblings and a CRDT), 5 resources opened on 2026-12-07 plus 1 in `resources_todo` (local-first essay:
  empty page). Module stays `stub` until C05b.
- **Verified:** `validate --strict` clean; `make test` 111 + 28 passed; all diagrams render (first sequence diagrams
  in the course).
- **Next:** C05b, sections 5.4–5.5 (leaderless replication, quorums, concurrent writes; pp. 177–192).
- **Open questions:** none.

## 2026-12-07 · Checkpoint B: Part I complete
- **Done:** cross-linked Part I: 37 first plain mentions of terms from other sections now link to their glossary
  entries (for example indexes and message queues in chapter 1, LSM-trees and B-trees in 3.4, Avro and rolling
  upgrades in 4.3), and 19 glossary entries gained cross-chapter related terms. README status updated. Tagged
  `v0.2-part1`.
- **Verified:** `validate --strict` 0 errors, 0 warnings across all four modules; `make test` 111 + 28 passed; lint
  clean; cross-chapter term cards open in the browser.
- **Next:** C05a (Chapter 5, Replication).
- **Open questions:** the Checkpoint A review request is still open.

## 2026-12-07 · C04 Chapter 4: encoding and evolution (module complete)
- **Done:** sections 4.1 (compatibility, language-specific formats, JSON/XML/CSV, binary JSON; pp. 111–117),
  4.2 (Thrift, Protocol Buffers, Avro, merits of schemas; pp. 117–128) and 4.3 (dataflow through databases,
  REST/RPC and message passing, plus the summary; pp. 128–140). 23 terms, 16 questions (6 scenarios), 30 cards,
  3 exercises (bytes of five encodings; compatibility drills with a CI check; dataflow failure drill) and 6 resources
  opened on 2026-12-07. Module metadata written; ch04 is `complete`.
- **Verified:** `validate --strict` clean; `make test` 111 + 28 passed; diagrams render with every label inside its box.
  The proto3 note now says only what the official guide shows: there is no `required` label.
- **Next:** Checkpoint B (cross-link Part I terms, tag `v0.2-part1`).
- **Open questions:** none.

## 2026-12-07 · C03b Chapter 3: analytics and column storage (module complete)
- **Done:** sections 3.3 (OLTP vs OLAP, data warehouses, ETL, star and snowflake schemas; pp. 90–95) and 3.4
  (column storage, bitmap and run-length encoding, vectorized processing, sort orders, column-store writes,
  materialized views and data cubes, chapter summary; pp. 95–104). 16 terms (47 in the chapter), quiz 20 (9
  scenarios), 59 cards, exercise 3 (row vs column store on a star schema with SQLite and DuckDB), and resources at the
  cap of 8 (Kimball, C-Store added; Parquet, DuckDB and Dremel also verified but left out). Module metadata written;
  ch03 is `complete`.
- **Verified:** `validate --strict` clean; `make test` 111 + 28 passed; all ch03 diagrams render with every label
  inside its box. The column-store diagram now groups the unread columns.
- **Next:** C04 (Chapter 4, Encoding and Evolution).
- **Open questions:** none.

## 2026-12-07 · C03a Chapter 3: indexes and storage engines
- **Done:** sections 3.1–3.2 (pp. 69–90: logs, hash indexes, compaction, SSTables, memtables, LSM-trees, Bloom
  filters, compaction strategies, B-trees, WAL, the LSM vs B-tree trade-offs, secondary/clustered/covering/
  concatenated/multi-dimensional indexes, fuzzy search, in-memory databases). 31 terms, 10 questions (5 scenarios),
  38 cards, 2 exercises (build a tiny LSM store; inspect B-tree indexes in SQLite/PostgreSQL), and 6 resources
  opened on 2026-12-07 (both PDFs checked locally). Module stays `stub` until C03b.
- **Verified:** `validate --strict` clean; `make test` 111 + 28 passed; diagrams render with every label inside its
  box. Self-review filled three small gaps.
- **Next:** C03b, sections 3.3–3.4 (OLTP vs analytics, warehousing, column storage; pp. 90–103).
- **Open questions:** none.

## 2026-12-07 · F-diagram-labels Clipped diagram labels
- **Done:** found the cause. Mermaid measures label text in an element attached to `<body>` (Archivo at 87.5%
  stretch), but in the reader labels inherited `.prose-read`'s 100%, so wider text wrapped an extra line and was
  clipped. `.prose-read .mermaid-figure` now sets 87.5%, which also matches the UI type. A test pins the class and
  the rule.
- **Verified:** a browser check compared each label's content size with its box in all nine diagrams (Chapters 1
  and 2): none overflow, including the four labels that clipped before. Frontend 28 tests pass; lint, typecheck and
  build pass.
- **Next:** C03a.
- **Open questions:** none.

## 2026-12-07 · C02b Chapter 2: graph models (module complete)
- **Done:** sections 2.4–2.5 (pp. 49–64: property graphs, Cypher, recursive CTEs, triple-stores, RDF, SPARQL, graph
  vs CODASYL, Datalog, chapter summary). 13 more terms (41 in the chapter), 10 more questions (25; 44% scenario),
  19 more cards (56), a third exercise (emigration query as a recursive CTE and as Datalog-style rules), and the
  Neo4j Cypher manual as the eighth resource. Module metadata written; `content_status: complete`.
- **Verified:** `validate --strict` clean with the full definition-of-done checks; `make test` 111 + 27 passed;
  every chapter 2 diagram renders. Post-2017 notes were checked on the web: GQL (ISO/IEC 39075, 2024) was confirmed;
  the SQL:2023 year for SQL/PGQ could not be confirmed, so it was dropped.
- **Found:** Mermaid labels that wrap to an extra line get clipped (ch01.s04 and ch02.s05). This is app code, so it
  became unit `F-diagram-labels` before C03a (D-014).
- **Next:** F-diagram-labels, then C03a.
- **Open questions:** none.

## 2026-12-07 · C02a Chapter 2: models and query languages
- **Done:** sections 2.1–2.3 (pp. 27–49: relational vs document, the IMS/CODASYL history, schema-on-read, locality,
  convergence, declarative queries, CSS, MapReduce, aggregation pipeline). 28 glossary terms, 15 quiz questions
  (6 scenarios), 37 flashcards, 2 exercises, and 7 resources opened on 2026-12-07, which also confirm two
  post-2017 notes (MongoDB `$lookup`, map-reduce deprecated in 5.0). The module stays `stub` until C02b.
- **Verified:** `validate --strict` clean; `make test` 111 + 27 passed; all three diagrams render in the reader.
  Self-review found three small gaps (normal-form rule of thumb, insert-time vs query-time joins, the analytics
  example), all filled.
- **Next:** C02b, sections 2.4–2.5 (graph models, pp. 49–63), then finalise the module.
- **Open questions:** none.

## 2026-12-07 · Checkpoint A
- **Done:** `docs/ARCHITECTURE.md` (content, app code and learner state kept apart; content model and validation;
  backend layers and endpoints; frontend routes; how to add a chapter). README brought up to date. Tag
  `v0.1-architecture`.
- **Verified:** every factual claim in the architecture doc checked against the code (DB pragmas, startup migrations,
  error classes, mastery rules, versions, the Vite proxy). Tests and validator as in P1.4.
- **Review requested:** the Chapter 1 slice and the architecture. Per the user rule, work continues with C02a;
  feedback will be applied when it arrives (app-code changes go into an `F-` unit).
- **Next:** C02a.
- **Open questions:** none.

## 2026-12-07 · P1.4 Vertical slice: Chapter 1
- **Done:**
  - Chapter 1 to the full definition of done (`content_status: complete`): four sections in my own words (pp. 3–23),
    35 glossary terms, a 20-question quiz (9 scenarios, every type, difficulties 1–3), 46 flashcards (one per term
    plus key figures), three hands-on exercises with folded solutions, and 8 resources, each opened on 2026-12-07.
    Kleppmann's lecture playlist could not be confirmed and waits in `resources_todo`.
  - Self-review against the extract: one gap (why in-machine redundancy used to be enough, p. 8), now filled.
  - Fixes found on the smoke path: the reader margin lists terms in reading order; term search results show
    aliases in parentheses; "I don't know" on an open question is final and scores zero on both client and server.
    Bare `[[slug]]` links now carry lower-case text; section 1.1 covers p. 3.
- **Verified:**
  - `validate --strict`: 0 errors, 0 warnings. `make test`: backend 111 passed, frontend 27 passed. Lint, mypy and
    `tsc` clean.
  - Smoke path in Chrome on real content (temporary DB): map, section, term card, mark done and reload, search,
    quiz at 20 of 20 with 1.2 shown as mastered, then export, import into a fresh DB, and identical course and
    attempt history.
- **Next:** Checkpoint A: write `ARCHITECTURE.md`, tag `v0.1-architecture`, request a review, then carry on with C02a.
- **Open questions:** none.

## 2026-12-07 · P1.3 Frontend
- **Done:**
  - App shell: route-glyph wordmark, Chart/Survey/Glossary nav, header search focused by `/`, skip link,
    not-found and error screens.
  - Course map, the one bold element: parts as regions, chapters as territories, sections as waypoints on a
    winding strip. Strips alternate direction so the road between chapters stays in the gutter. Route segments
    ink in as sections are done, the carmine pin marks the next section, and stubs are dashed. Weak concepts and
    "Continue reading" sit above the chart.
  - Reader: route rail; one Literata column with "Read: pp." under the title; term links with hover/focus
    definition cards; lazy Mermaid themed from the tokens; check-yourself answers folded; key takeaways;
    mark as done with the ink-in motion; prev/next. The margin holds an autosaving note and term sidenotes.
  - Chapter overview, glossary and term pages, and search with kind filters.
  - Quiz player: one question at a time, commit before reveal, "I don't know", self-grades for open
    questions; results by section and concept; attempt history.
  - Survey report: needs work, then continue reading, then coverage by part as a miniature of the chart, then
    quiz results, recent activity, and export/import with a conflict prompt.
  - Done green darkened to `#4E8A5E` after the dataviz validator failed the old pair against ochre (D-013).
- **Verified:**
  - `make test`: backend 109 passed, frontend 26 passed (reader, quiz player, map, shell shortcut, import
    conflict, term links, grading).
  - `make lint` is clean. `bun run build` succeeds.
  - Every screen was checked in Chrome at desktop width and 390 px against demo content generated in the job's
    temp folder (placeholder drafts for ch01–ch06 plus seeded progress; never committed).
  - Removed accessories: contour rings behind regions, and the shadow on term cards.
- **Next:** P1.4. Author Chapter 1 (pp. 3–22, sections ch01.s01–s04) to the full definition of done, run
  `make validate`, then `make dev` and walk the smoke path in the browser.
- **Open questions:** none.

## 2026-12-06 · P1.2 Backend API
- **Done:**
  - Migration `0002`: the `content_meta` table plus FTS5 tables `fts_content` and `fts_notes`. Content sync now
    writes the course metadata and rebuilds the search index.
  - `app/api/schemas.py`, with API models separate from content schemas.
  - Repositories: content and learner.
  - Services: course, progress, mastery, glossary, search, quiz, notes, dashboard, backup.
  - Seven routers covering every Phase 1 endpoint, plus `POST /progress/sections/{id}/visit`. Review/SRS stays in X2.
  - `create_app(settings)` factory. `make api` and `make types`. The generated
    `frontend/src/api/{openapi.json,schema.d.ts}` is committed.
- **Verified:**
  - `make test`: 109 passed.
  - API tests cover every router: navigation across modules, persistence across app instances, the mastery
    thresholds, search safety with FTS operator input, HTML escaping, notes indexing, and dashboard states.
  - An export → fresh DB → import round trip restores identical course, attempts and search results.
  - Import conflict returns 409, and `force=true` overrides it.
  - An OpenAPI drift test passes. `make lint` is clean.
  - `make api` served `/api/health` and `/api/dashboard` from `data/ddia.db`.
- **Next:** P1.3, the frontend.
  - Read `docs/DESIGN.md` and load the frontend-design skill first.
  - Vite + React + TS strict + Tailwind, set up with bun. `openapi-typescript` and `openapi-fetch` (or a thin
    typed client) on top of `src/api/schema.d.ts`.
  - Vite proxy `/api` → `:8000`. `make dev` runs the API and Vite together.
- **Open questions:** none.

## 2026-12-06 · P1.1 Backend core
- **Done:**
  - `backend/` set up with uv: FastAPI, Pydantic v2, SQLAlchemy 2.1, Alembic, pytest, ruff, mypy (strict).
  - `app/config.py`: settings, mastery thresholds, definition-of-done numbers. `app/db.py`.
  - `app/errors.py`: DomainError plus 5 typed errors, mapped to HTTP in one place.
  - ORM models: 8 `content_*` tables and 4 `learner_*` tables. Alembic `0001` migration.
  - `app/content/`: schemas, loader, markdown helpers, validator (error/warning/info), sync
    (upserts plus `id-migrations.json` applied to learner rows), CLI.
  - Makefile targets: setup, test, lint, validate, content-sync, migrate. `content/id-migrations.json`.
- **Verified:**
  - `make test`: 67 passed. These include proof that re-sync keeps learner data unchanged even after deleting
    sections or questions, that sync is idempotent, that invalid content is refused with the DB unchanged, and
    that ID migrations rename learner rows.
  - Migrations match the models (no autogenerate diff), and downgrade then upgrade works.
  - `make lint` clean. `make validate` gives 0/0/0 on the repo's content. `make content-sync` ran twice on
    `data/ddia.db` (3 parts, 12 modules, 58 sections).
- **Next:** P1.2, the backend API: every Phase 1 endpoint, the FTS5 index (add it to content sync and a migration),
  export/import, tests, and OpenAPI → TypeScript type generation.
- **Open questions:** none.

## 2026-12-06 · P0.2 rework after user review (final edition, bun)
- **User feedback:**
  1. Use the 12-chapter PDF `ddia-new.pdf` and remove the old one.
  2. Update all pages to the new edition.
  3. Recalculate the splits.
  4. Keep the stack, but use bun instead of npm.
- **Done:**
  - Deleted `ddial.pdf`; `ddia.pdf` now links to `ddia-new.pdf`.
  - `extract_pdf.py` handles the final edition: TOC on PDF pp. 9–14, back matter, and `glossary.md` extraction.
  - Re-extracted 12 chapters, 3 part intros and the glossary.
  - Regenerated `course.json` and 12 stub modules (58 sections) from the updated `SPLITS`.
  - Rebuilt the ledger: 37 units, C12a/C12b added, P1.4 now covers pp. 3–22.
  - bun: added to the Makefile PATH, plus a `make check-tools` target; CLAUDE.md and README updated.
  - New decisions D-007 and D-008.
- **Verified:**
  - All 12 extracts have every page marker in range.
  - 181/181 TOC headings are found in the extracts, and no running headers or footers remain.
  - Page offset 22 checked at Ch 1 (p.3), Ch 10 (p.389), the Glossary (p.553) and the Index (p.559).
  - `make check-tools` reports bun 1.4.5. `make state` is clean.
- **Next:** P1.1, the backend core.
- **Open questions:** none.

## 2026-12-06 · P0.1 + P0.2 (first session)
- **Done:**
  - P0.1: scaffold, `.gitignore` (source/ ignored), CLAUDE.md, the design brief `docs/DESIGN.md` (user request:
    a unique, learning-driven design; use the frontend-design and claude-in-chrome skills), Makefile (`state`, `extract`),
    ledger and the helpers `scripts/ledger.py` and `scripts/render_state.py`.
  - P0.2:
    - Edition detected: 1st ed., Sixth Early Release, 2016-07-11, 491 PDF pages, 11 chapters, no Ch 12.
    - `scripts/extract_pdf.py` wrote `source/toc.json`, `source/extracted/ch01–ch11.md` and `part1–3.md`, with
      `<!-- p.N -->` markers and `## References` after each chapter body.
    - `scripts/build_stubs.py` wrote `content/course.json` and 11 stub `module.json` files (51 sections).
    - Ledger: 20 content units, C12 blocked, checkpoints A–D as units.
- **Verified:**
  - Every chapter extract has a marker for every page in its range.
  - Every TOC heading (165 entries) is found as a heading in its extract.
  - Running headers and footers are stripped (grep finds none). `make state` is clean.
- **Next:** STOP for user review (spec §11.4). After confirmation: `scripts/ledger.py finish P0.2 "..."`, then P1.1.
- **Open questions for the user:**
  1. Is the detected edition, with 11 chapters, OK? Do you have a copy that includes Ch 12?
  2. Are the section splits (D-003) and unit splits (D-005) OK?
  3. Keep the stack in spec §3?
  4. Page refs follow your early-release copy (D-002). OK?
