## Big idea

No single tool fits every way an application uses its data, so real systems combine specialized tools, and
[[data-integration|data integration]] (getting data into the right form in all the right places) becomes the central
problem. The author's view: funnel writes through one system that decides their order, and derive every other
representation from that log, deterministically and asynchronously, instead of relying on distributed transactions.
Batch and [[stream-processing|stream processing]] are the tools for deriving data, and [[reprocessing|reprocessing]] history lets systems
evolve gradually. One engine that does both, rather than the two parallel systems of the
[[lambda-architecture|lambda architecture]], is the way forward.

## Explanation

**A chapter of opinions.** The book so far described how things are; this chapter argues how they should be, in the
author's own voice, and readers are invited to disagree. The aim, as in Chapter 1, is applications that are
[[reliability|reliable]], [[scalability|scalable]] and [[maintainability|maintainable]], and beyond that robust,
correct, evolvable and ultimately beneficial to humanity.

**There is no one right tool.** Every problem has several solutions with different trade-offs: log-structured
storage, B-trees and column stores; single-leader, multi-leader and leaderless replication. Software has to pick one
approach, since doing everything in one product almost guarantees doing it badly, so even a "general-purpose" database
is designed for a particular usage pattern. The first challenge is mapping products to the circumstances they fit
(vendors rarely advertise their weaknesses). The second is that complex applications use the same data in several
ways, so you inevitably combine several tools.

**Combining specialized tools by deriving data.** An OLTP database plus a full-text search index is the common case:
PostgreSQL's built-in full-text search may do for simple needs, but sophisticated search needs a specialist tool, and
search indexes make poor systems of record. Add data warehouses, batch and stream processors, caches and denormalized
copies, machine learning and recommendation systems, and change notifications, and integration gets harder with every
representation. Engineers who say "99% of people only need X" mostly reveal their own experience: what looks obscure to
one person is central to another, and the need for integration becomes visible only when you look at dataflows across
a whole organization.

**Reasoning about dataflows.** When several stores hold copies of the same data, be explicit about inputs and outputs:
where is data written first, and which representations derive from which? For example, write to a
[[system-of-record|system of record]] database, capture its changes with [[change-data-capture|CDC]], and apply them
to the search index in the same order. If CDC is the *only* way the index is updated, the index is entirely derived from
the database and consistent with it (barring bugs). If the application writes to both directly, neither system decides
the order of writes, and concurrent conflicting writes can leave them permanently inconsistent ([[dual-writes|dual
writes]]). Funnelling all input through one system that decides a total order makes it easy to derive everything else by
processing writes in that order, which is [[state-machine-replication|state machine replication]] again. Whether the
log comes from CDC or from [[event-sourcing|event sourcing]] matters less than the principle of deciding on a total
order. Updating [[derived-data|derived data]] from a log can usually be made deterministic and [[idempotence|idempotent]], which makes
recovering from faults easy.

**Derived data versus distributed transactions.** Both keep systems consistent, by different means:

- Ordering: distributed transactions use locks for mutual exclusion ([[two-phase-locking|2PL]]); CDC and event
  sourcing use a log.
- Exactly once: transactions use [[atomic-commit|atomic commit]]; log-based systems use deterministic retry and
  idempotence.
- Timing: transaction systems usually provide [[linearizability|linearizability]], with useful guarantees such as
  reading your own writes; derived systems are usually updated asynchronously and do not.

Distributed transactions work in limited settings willing to pay their cost, but [[xa-transactions|XA]] has poor fault
tolerance and performance. A better protocol might be possible, but getting it adopted and integrated with existing
tools would take a long time. So the author sees log-based derived data as the most promising way to integrate systems,
while refusing to tell everyone "eventual consistency is inevitable, deal with it": section 12.4 looks for stronger
guarantees on top of asynchronous derivation.

**The limits of total ordering.** A totally ordered log is easy for small systems (single-leader databases build
exactly that), but it hits limits at scale:

- A total order usually means every event passes through one leader. Beyond one machine's throughput, the log must be
  partitioned, and the order across partitions is ambiguous.
- Geographically distributed datacentres usually have a leader each, because synchronous cross-datacentre coordination
  is slow, so the order of events from different datacentres is undefined.
- Microservices usually keep durable state per service with nothing shared, so events from different services have no
  defined order.
- Clients that update local state immediately or work offline see events in a different order from the servers.

Formally, deciding a total order is [[total-order-broadcast|total order broadcast]], which is equivalent to
[[consensus|consensus]]. Most consensus algorithms assume one node can handle the whole stream and cannot share the
ordering work. Consensus that scales beyond one node and works well across geographies was still an open research
problem.

**Ordering events to capture causality.** Without causal links, the missing total order does not matter: concurrent
events can go in any order, and all updates to one object can be ordered by routing them to the same partition. But
causality can be subtle. A user unfriends their ex-partner and then sends their remaining friends a rude message about
them, intending the ex not to see it. If friendships and messages are stored separately, a notification service may
process the message before the unfriend event and notify the ex. The notification is effectively a join of messages with
the friend list, with the time-dependence problem of stream joins. There is no simple answer, but there are starting
points:

- [[logical-clock|Logical timestamps]] give a total order without coordination, but recipients must still handle
  out-of-order delivery and carry extra metadata.
- Log an event recording what the user saw before deciding, give it a unique ID, and have later events reference it,
  recording the causal dependency explicitly (section 12.3 develops this idea).
- [[conflict-resolution|Conflict resolution]] algorithms handle events arriving in an unexpected order for maintaining
  state, but not when actions have external side effects such as notifications.

Perhaps patterns will emerge that capture causality efficiently without forcing every event through the bottleneck of
total order broadcast.

**Batch and stream processing.** Data integration means consuming inputs, transforming, joining, filtering,
aggregating, training and evaluating models, and writing the outputs: derived datasets such as search indexes,
materialized views, recommendations and metrics. Batch and stream processors do this. They share most principles and
differ fundamentally only in bounded versus unbounded input, and even the engines blur: Spark streams by running
[[microbatching|microbatches]] on a batch engine, while Flink runs [[batch-processing|batch jobs]] on a streaming engine. Either can emulate
the other, though with different performance (microbatching handles hopping and [[sliding-window|sliding windows]] poorly).

**Maintaining derived state.** Batch processing has a functional flavour: deterministic [[pure-function|pure functions]]
whose output depends only on their input, immutable inputs, append-only outputs, no other side effects. Stream
processing adds managed, fault-tolerant state. Deterministic functions with clear inputs and outputs help fault tolerance
and make an organization's dataflows easier to reason about: whatever the derived data (index, model, cache), think of
pipelines that push state changes through functional code into derived systems. Derived systems could be updated
synchronously, the way a database updates secondary indexes in the same transaction, but asynchrony is what makes
log-based systems robust: a fault stays local, whereas a distributed transaction aborts if any participant fails, so it
amplifies failures. Secondary indexes that cross partitions (term-partitioned indexes need multi-partition writes,
document-partitioned ones multi-partition reads) are also most reliable and scalable when maintained asynchronously.

**Reprocessing for application evolution.** Stream processing reflects input changes in derived views quickly; batch
processing can [[reprocessing|reprocess]] large amounts of history to derive new views. Reprocessing is a powerful way
to evolve a system: without it, [[schema-evolution|schema evolution]] is limited to simple changes such as adding an
optional field or a new record type (with schema-on-write or schema-on-read alike); with it, you can restructure a
dataset into a completely different model.

- *Railway gauges.* 19th-century England had competing gauges, and trains could not cross between them. After a
  standard was chosen in 1846, lines were converted gradually by adding a third rail (dual gauge) so trains of both
  gauges could run, and the extra rail was removed once all trains were converted. It was expensive, which is why
  non-standard gauges survive (BART in the San Francisco Bay Area is one).
- *Derived views allow the same gradual migration.* Keep the old and the new schema as two independently derived views
  of the same data, shift a few users to the new view to test performance and find bugs, increase the share gradually,
  and finally drop the old view. Every step is reversible, so you always have a working system to go back to, and less
  risk lets you move faster.

**The lambda architecture.** How should batch reprocessing of history be combined with stream processing of recent
data? The [[lambda-architecture|lambda architecture]] records incoming data as immutable events appended to a growing
dataset (like event sourcing) and derives read-optimized views. It runs two systems in parallel: a stream processor
(such as Storm) quickly produces approximate updates, and a batch processor (such as Hadoop MapReduce) later produces a
corrected view from the same events, on the grounds that batch is simpler and less error-prone, streams were thought
harder to make fault-tolerant, and streams may use fast approximate algorithms. It popularized deriving views from
immutable events and reprocessing them, but it has practical problems:

- The same logic must be maintained in two frameworks. Libraries such as Summingbird abstract over both, but debugging,
  tuning and operating two systems remains.
- The two outputs must be merged for each request. That is easy for simple aggregations over a [[tumbling-window|tumbling window]] and hard
  for joins, [[sessionization|sessionization]] or outputs that are not time series.
- Reprocessing all history often is expensive, so the batch layer often processes incremental batches (an hour's data
  every hour), which brings back stragglers and [[window|windows]] spanning batches. Incrementalizing the batch layer makes it
  more like the streaming layer, defeating the point of keeping it simple.

**Unifying batch and stream processing.** Newer systems give the benefits of lambda without its downsides by running
both kinds of computation in one system. That needs three increasingly common features:

- replaying historical events through the same engine that handles recent ones (log-based brokers can replay, and some
  stream processors read from [[distributed-filesystem|HDFS]]);
- [[exactly-once-semantics|exactly-once semantics]] for stream processors, discarding partial output of failed tasks as
  batch processing does;
- windowing by [[event-time|event time]], since [[processing-time|processing time]] is meaningless when reprocessing history. Apache Beam
  expresses such computations and runs them on Apache Flink or Google Cloud Dataflow.

## Diagram

Funnel writes through one ordered log, and derive every other representation from it.

```mermaid
flowchart LR
  W["User writes"] --> DB[("System of record")]
  DB -- "CDC log, one order" --> IX["Search index"]
  DB -- "CDC log, one order" --> C["Cache"]
  DB -- "CDC log, one order" --> DW["Warehouse"]
```

## Trade-offs

| | Distributed transactions (XA) | Log-based derived data |
| --- | --- | --- |
| Ordering | Locks (two-phase locking) | A log decides the order |
| Exactly once | Atomic commit | Deterministic retry and idempotence |
| Read your own writes | Usually yes (linearizable) | Not by default (asynchronous) |
| Faults | One failed participant aborts everyone | Faults stay local; consumers catch up |
| Heterogeneous systems | Poorly supported in practice | Any consumer of the log |

| | Lambda architecture | Unified batch and stream engine |
| --- | --- | --- |
| Code paths | Two (batch and stream) | One |
| Outputs | Merged at read time | One output |
| Reprocessing | Batch layer, often incremental | Replay through the same engine |
| Needs | Two systems to operate | Replay, exactly-once, event-time windows |

## In real systems

- PostgreSQL's `tsvector` full-text search is often enough for simple search, while larger systems stream changes into
  Elasticsearch or OpenSearch through CDC.
- Apache Beam pipelines run unchanged in batch or streaming mode on Flink, Spark or Google Cloud Dataflow, windowed by
  event time.
- Architectures that rebuild state by replaying a Kafka log through the same stream job, an approach often called the
  *kappa architecture*, replaced many lambda deployments.
- Blue-green and shadow reads (serving a share of traffic from a new derived view and comparing results) are common ways
  to migrate data models gradually.

## Pitfalls and misconceptions

- **Letting the application write to every store directly.** Nobody owns the order of writes, so the stores diverge.
- **"Eventual consistency is inevitable; live with it."** Stronger guarantees can be built on derived data (section
  12.4).
- **Assuming a single total order scales indefinitely.** Partitions, datacentres, microservices and offline clients all
  break it.
- **Big-bang schema migrations.** Two derived views side by side make the change gradual and reversible.
- **Maintaining the same logic twice for lambda.** Prefer one engine that can replay history.

## Interview angle

Argue for log-based derived data over distributed transactions for integrating heterogeneous systems, and be honest
about its cost (asynchrony, no read-your-writes by default). Explain why total order breaks down at scale and how to
handle causality across services. Describe the lambda architecture, its problems, and what a unified batch and stream
system needs.

## Check yourself

<details><summary>Why should a search index be updated only from the database's change log?</summary>Then the index is entirely derived from the system of record, in the order the database decided, so it stays consistent with it. If the application writes to both, neither decides the order, and concurrent writes can leave them permanently different.</details>

<details><summary>Give three situations in which a single total order of events is impractical.</summary>Throughput beyond one leader (the log must be partitioned), several datacentres with a leader each, microservices that each own their state, and clients that update local state or work offline.</details>

<details><summary>What three features does a unified batch and stream processing system need?</summary>Replaying historical events through the same engine as live ones, exactly-once semantics for stream processing, and windowing by event time rather than processing time.</details>

## Read in the book

pp. 489–499 (chapter introduction, Data Integration: Combining Specialized Tools by Deriving Data, Batch and Stream
Processing).
