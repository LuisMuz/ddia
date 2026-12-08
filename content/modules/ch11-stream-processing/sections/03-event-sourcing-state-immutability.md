## Big idea

[[event-sourcing|Event sourcing]] builds the application itself on an append-only log of immutable events that record
what users did, rather than mutating rows in place. Current state is derived by replaying the log, and state and
changelog are two sides of the same coin: integrate the events and you get the state. Immutable events make bugs
recoverable, keep information that updates would destroy, and let you derive several read-optimized views from one log
([[cqrs|CQRS]]). The costs are asynchronous views (and so read-your-writes problems), unbounded history, and the rare
cases where data must really be deleted.

## Explanation

**Event sourcing versus CDC.** Event sourcing comes from the domain-driven design community. Like
[[change-data-capture|CDC]], it stores all changes to application state as a log of change events, but at a different
level of abstraction:

- In CDC, the application uses the database mutably, updating and deleting at will. The change log is extracted at a
  low level, for example from the replication log, so its order matches the actual write order, and the application
  need not know CDC exists.
- In event sourcing, the application logic is built explicitly on immutable events written to an event log. The event
  store is append-only, updates and deletes are discouraged or forbidden, and events describe things that happened at
  the application level, not low-level state changes.

Recording a user's actions as immutable events is more meaningful than recording their effects on a mutable database.
"The student cancelled their course enrolment" states the intent of one action neutrally, while "a row was deleted from
enrolments and a reason added to feedback" embeds assumptions about how the data will be used. When a new feature
arrives ("offer the place to the next person on the waiting list"), it can simply chain a new side effect off the
existing event. Event sourcing makes applications easier to evolve, helps debugging by showing why something happened,
and guards against bugs. It resembles the chronicle data model and a star schema's [[fact-table|fact table]]. Event
Store and similar databases support it, but a conventional database or a log-based broker works too.

**Deriving current state.** Users want current state (what is in my cart now), not a history of changes. So an
event-sourced application transforms the event log (how data is written) into application state (how it is read).
The transformation can use any logic, but it must be deterministic so that replaying the log always gives the same
state. Replay reconstructs state, as with CDC, but compaction differs:

- A CDC update event usually contains the full new record, so the latest event per primary key determines its value and
  [[log-compaction|log compaction]] can discard older ones.
- Event-sourced events express intent, not the resulting state, so later events do not supersede earlier ones. You need
  the full history to rebuild state, and log compaction does not apply in the same way.

Applications usually store snapshots of derived state to avoid replaying everything, but only as a performance
optimization for reads and crash recovery: the intent is to keep all raw events forever and be able to reprocess the
whole log.

**Commands and events.** A user request first arrives as a [[command|command]], which may still fail, for example
because it would violate an integrity constraint. The application validates it; once accepted, it becomes an
[[event|event]]: durable, immutable, a fact. If a user reserves a seat or registers a username, the application checks
it is free and then records an event such as "seat 12C was reserved for customer 4711". A later cancellation does not
erase the fact that the reservation existed; it is a separate event. Consumers cannot reject an event (it is already in
the log and others may have seen it), so validation must happen synchronously before the event is written, for example
in a serializable transaction that validates the command and publishes the event atomically. Alternatively, split the
request into a tentative reservation event and a later confirmation event, so validation can run asynchronously (as in
building linearizable storage on [[total-order-broadcast|total order broadcast]]).

**State, streams and immutability.** [[batch-processing|Batch processing]] benefits from immutable inputs, and so do event sourcing and CDC.
Databases store current state, optimized for reads, and state changes. But every state is the result of the events
that changed it: available seats result from processed reservations, an account balance from credits and debits, a
response-time graph from individual requests. Mutable state and an append-only log of immutable events do not
contradict each other; they are two sides of the same coin. The *changelog* records how state evolved. Mathematically,
state is the integral of the event stream over time, and the change stream is the derivative of state (an analogy with
limits; a second derivative means nothing). Storing the changelog durably makes state reproducible. If you treat the
log as the [[system-of-record|system of record]] and every mutable state as derived from it, dataflow becomes easier to reason about. Pat
Helland's view: the truth is the log, and the database is a cache of its latest values. Log compaction bridges the two
by keeping only the latest version of each record.

**Advantages of immutable events.**

- *Auditability.* Accountants have kept append-only ledgers for centuries: transactions are recorded in the ledger, and
  accounts such as profit and loss are derived by adding them up. A mistake is never erased; a
  [[compensating-transaction|compensating transaction]] (a refund, say) is added, and the error stays for [[auditing|auditing]].
  Already-published figures are corrected in the next period.
- *Recovery from bugs.* As with batch outputs, buggy code that overwrites data destructively is hard to recover from;
  with an append-only log it is much easier to diagnose what happened and repair the derived state
  ([[human-fault-tolerance|human fault tolerance]]).
- *More information.* A customer who adds an item to their cart and then removes it leaves no trace in a mutable cart
  table, but the events record that they considered the item, which is useful for analytics.

**Several views from one log.** Separating the immutable log from mutable state lets you derive many read-oriented
representations, like many consumers of one stream: Druid ingests directly from Kafka, Pistachio uses Kafka as its
commit log, and Kafka Connect sinks export to many databases and indexes. A new feature that presents data a new way
can get its own read-optimized view built from the log, running beside existing systems without changing them, which is
often easier than a complex schema migration; the old view is shut down when no longer needed. Storing data is simple
if you do not have to think about queries; most of the complexity of schema design, indexing and storage engines comes
from supporting query patterns. Separating the form data is written in from the forms it is read in is called
[[cqrs|command query responsibility segregation]] (CQRS). The idea that data must be written in the same form it is
queried is a fallacy, and normalization debates matter less when a translation step keeps denormalized read views
consistent with the log. Twitter's home timelines are such a view: highly denormalized, kept in sync with new tweets
and follows by the [[fan-out|fan-out]] service.

**Concurrency control.** The biggest downside of event sourcing and CDC is that log consumers are usually
asynchronous, so a user may write to the log and then read a derived view that does not yet show their write
([[read-after-write-consistency|read-your-writes]]). Fixes: update the read view synchronously with appending the event,
which needs a transaction (so the log and view share a store, or you use a distributed transaction), or use the total
order broadcast approach from Chapter 9. On the other hand, event logs simplify some concurrency control. Much of the
need for [[multi-object-transaction|multi-object transactions]] comes from one user action changing data in several
places; if an event is a self-contained description of the action, the action is one append, which is easy to make
atomic. If the log and the state are partitioned the same way, a single-threaded consumer per partition needs no
concurrency control for writes: the log defines a serial order of events, removing the nondeterminism of concurrency
([[serial-execution|actual serial execution]]). Events that touch several partitions need more work (Chapter 12).

**Limitations of immutability.** Many systems rely on immutability without being event-sourced: databases use
immutable or multi-version structures for snapshots ([[mvcc|MVCC]]), and Git, Mercurial and Fossil keep immutable
file histories. Can you keep all history forever?

- It depends on churn. Workloads that mostly add data are easy to keep immutably. Workloads with many updates and
  deletes on a small dataset grow a huge history; fragmentation, compaction and garbage collection then become crucial.
- Sometimes data must be deleted for administrative reasons: [[privacy|privacy]] regulations after an account is closed, data
  protection law requiring wrong information to be removed, or a leak of sensitive data. Appending a "deleted" event is
  not enough; you must rewrite history as if the data was never written. Datomic calls this
  [[excision|excision]]; Fossil calls it shunning.
- True deletion is hard, because copies live in many places: storage engines, filesystems and SSDs write to new
  locations instead of overwriting, and backups are deliberately immutable. Deletion is more "making data harder to
  retrieve" than "making it impossible", but sometimes you must try (Chapter 12).

## Diagram

Commands become events; the immutable event log is the system of record, and several read views are derived from it.

```mermaid
flowchart LR
  C["Command: reserve seat"] -- "validate" --> L[("Event log: append-only")]
  L --> V1["View: seat map"]
  L --> V2["View: customer bookings"]
  L --> V3["Analytics"]
```

## Trade-offs

| | Mutable database (update in place) | Event-sourced log with derived views |
| --- | --- | --- |
| Recorded | Current state only | Every action, with intent |
| Bug recovery | Hard: bad writes overwrite data | Fix the code and rebuild the views |
| New read patterns | Schema migration | Build a new view from the log |
| Reading your own writes | Immediate | Views lag unless updated synchronously |
| Storage | Proportional to current data | Grows with history; needs snapshots |
| Deleting data | Simple | Hard: needs excision across all copies |

## In real systems

- EventStoreDB (now KurrentDB), Axon Server and Marten (on PostgreSQL) are purpose-built event stores; many teams instead use Kafka
  topics or an append-only table in a relational database.
- Git is an everyday example of derived state: the working tree is computed from an immutable history of commits, and
  `git revert` adds a compensating commit instead of erasing history.
- Accounting ledgers and bank statements correct mistakes with reversing entries, never by deleting the original
  transaction.
- Rewriting history to remove data, as `git filter-repo` does or as Datomic's excision does, is the exception kept for
  legal or security reasons.

## Pitfalls and misconceptions

- **Validating commands in asynchronous consumers.** Once an event is in the log, consumers cannot reject it; validate
  first, or use tentative and confirmation events.
- **Nondeterministic projections.** If rebuilding a view from the same log gives different results, replay is useless.
- **Treating snapshots as the source of truth.** They are caches; the log is the system of record.
- **Assuming append-only means you never need to delete.** Privacy law and leaks can require real deletion, including
  from backups.
- **Recording database effects instead of user intent.** "Row deleted" events lose the meaning that makes event sourcing
  valuable.

## Interview angle

Contrast event sourcing with CDC (application-level intent versus low-level extracted changes), explain the command
versus event distinction and where validation must happen, and describe CQRS with several views derived from one log.
Discuss the costs honestly: asynchronous views, history growth, and deletion for privacy.

## Check yourself

<details><summary>Why can't an event-sourced log be compacted the way a CDC topic can?</summary>A CDC event carries the full new value of a record, so the latest event per key is enough. Event-sourced events describe actions and intent, and later events do not replace earlier ones, so reconstructing state needs the full history.</details>

<details><summary>Where must a command be validated in event sourcing, and why?</summary>Before it becomes an event, synchronously, for example in a serializable transaction that validates it and appends the event. Once the event is in the log, consumers cannot reject it and others may already have seen it.</details>

<details><summary>How does an event log simplify concurrency control?</summary>If each event describes a whole user action, the action is a single atomic append instead of a multi-object transaction. And if the log and the state are partitioned the same way, one single-threaded consumer per partition processes events in a fixed serial order, with no locking.</details>

## Read in the book

pp. 457–464 (Event Sourcing; State, Streams, and Immutability).
