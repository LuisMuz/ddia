## Big idea

A write to a database is itself an event, and a replication log is a stream of them. Applications that copy the same
data into a database, cache, search index and warehouse must keep them in sync, and having the application write to
each one ([[dual-writes|dual writes]]) leads to races and partial failures that leave them permanently inconsistent.
[[change-data-capture|Change data capture]] fixes this by making one database the leader: its ordered stream of changes
is applied to every derived system in the same order. With [[log-compaction|log compaction]], the stream itself can hold
a full copy of the data for rebuilding new consumers.

## Explanation

**Databases and streams.** Log-based brokers borrowed ideas from databases; the reverse works too. An event records
something that happened, and "something was written to the database" qualifies. A replication log is a stream of
write events produced by the leader, and followers apply it to end up with the same data. The principle of
[[state-machine-replication|state machine replication]] says the same thing: if every replica processes the same
deterministic events in the same order, all reach the same state. The connection between databases and streams is
fundamental, not just a matter of storing logs on disk.

**Keeping systems in sync.** No single system serves every need, so a typical application combines an OLTP database,
a cache for common requests, a full-text index for search and a [[data-warehouse|data warehouse]] for analytics, each
with its own copy of the data in its own representation. When an item changes, all of them must change.

- Warehouses are usually synchronized by [[etl|ETL]]: take a full copy of the database, transform it and bulk-load it,
  a batch process (Chapter 10 built search indexes and recommendations the same way).
- If periodic full dumps are too slow, applications sometimes use [[dual-writes|dual writes]]: the application code
  writes to each system itself, say the database, then the search index, then invalidates the cache.

**Why dual writes fail.**

- *Race condition.* Clients 1 and 2 concurrently set item X to A and to B. Both write the database and then the index,
  but interleaved: the database sees A then B (final value B), while the index sees B then A (final value A). The two
  systems are now permanently inconsistent, and no error was raised. Without extra concurrency detection such as
  [[version-vector|version vectors]], nobody even notices: one value silently overwrites the other.
- *Partial failure.* One write can succeed while the other fails, which also leaves the systems inconsistent. Making
  both succeed or both fail is [[atomic-commit|atomic commit]], which is expensive.
- The root cause: with one single-leader database, the leader decides the order of writes and replicas follow it. Here
  the database and the search index each have their own leader and neither follows the other, so conflicts arise as
  in multi-leader replication. It would be better to have one leader, the database, and make the search index its
  follower.

**Change data capture.** Replication logs were long treated as an internal detail of the database, not a public API;
clients were meant to use the query language, not parse the log. For decades many databases offered no documented way
to get their changes out, which made it hard to replicate them into a search index, cache or warehouse.
[[change-data-capture|Change data capture]] (CDC) means observing all data changes written to a database and extracting
them in a form other systems can apply, ideally as a stream, immediately as they are written. Apply the changes to a
search index in the same order, and the index matches the database. The index, the warehouse and any other
[[derived-data|derived data]] systems are just consumers of the change stream, other views of the
[[system-of-record|system of record]].

**Implementing CDC.** CDC makes the database the leader and the derived systems followers. A
[[log-based-message-broker|log-based broker]] suits transporting the change events because it preserves their order,
avoiding the reordering of load-balanced brokers.

- *Triggers* can record every change into a changelog table ([[trigger-based-replication|trigger-based replication]]),
  but they are fragile and costly. Parsing the replication log is more robust, though schema changes are a challenge.
- In practice: LinkedIn's Databus, Facebook's Wormhole and Yahoo!'s Sherpa do this at scale; Bottled Water decodes
  PostgreSQL's write-ahead log; Maxwell and Debezium parse MySQL's binlog; Mongoriver reads MongoDB's oplog; GoldenGate
  does it for Oracle.
- CDC is usually asynchronous: the database commits without waiting for consumers. Adding a slow consumer barely
  affects the source, but all the problems of [[replication-lag|replication lag]] apply.

**Initial snapshot.** Replaying a log of every change ever made reconstructs the whole database, but keeping all changes
takes too much space and replaying them too long, so logs get truncated. A new full-text index needs every item, not
just recently changed ones, so without the full history you start from a consistent snapshot, as when setting up a new
follower. The snapshot must correspond to a known offset in the change log, so you know where to start applying
changes afterwards. Some CDC tools take snapshots for you; others leave it as a manual step.

**Log compaction.** With limited history, every new derived system needs a new snapshot.
[[log-compaction|Log compaction]] is an alternative. As in log-structured storage engines
([[compaction|compaction]]), the broker periodically keeps only the most recent record for each key and discards older
ones; a [[tombstone|tombstone]] (a null value) deletes a key during compaction. A key that is never overwritten or
deleted stays forever, so the space needed depends on the current contents of the database, not on how many writes ever
happened. For CDC this works when every change carries a primary key and each update replaces the whole previous value.
To rebuild a derived system such as a search index, start a new consumer at offset 0 of the compacted topic and read it
all: it contains the latest value of every key (and maybe some older ones), a full copy of the database without
snapshotting the source again. Kafka supports this, which lets a broker serve as durable storage, not just transient
messaging.

**Change streams as a first-class API.** Databases increasingly offer change streams directly instead of retrofitted,
reverse-engineered CDC:

- RethinkDB lets a query subscribe to notifications when its results change.
- Firebase and CouchDB provide data synchronization based on a change feed that applications can also use.
- Meteor uses MongoDB's oplog to subscribe to changes and update the user interface.
- VoltDB lets transactions export data as a stream: a special table that transactions can insert into but nobody can
  query, whose log of committed tuples consumers read asynchronously.
- Kafka Connect integrates CDC tools for many databases with Kafka, from where the changes can feed search indexes and
  stream processors.

## Diagram

Dual writes race: the two systems receive the same two writes in opposite orders and end up disagreeing.

```mermaid
sequenceDiagram
  participant C1 as Client 1
  participant DB as Database
  participant IX as Search index
  participant C2 as Client 2
  C1->>DB: set X = A
  C2->>DB: set X = B
  C2->>IX: set X = B
  C1->>IX: set X = A
  Note over DB,IX: Database ends with B, index ends with A
```

## Trade-offs

| | Periodic ETL dumps | Dual writes | Change data capture |
| --- | --- | --- | --- |
| Freshness | Hours or a day behind | Immediate | Seconds behind (asynchronous) |
| Ordering | Consistent snapshot | Races between writers | Follows the database's commit order |
| Partial failure | Rerun the batch | Systems diverge silently | Consumer resumes from its offset |
| Load on the source | Heavy full reads | Extra application work | Reads the log; little impact |
| Adding a new consumer | Next dump | Change the application code | Snapshot or compacted topic, then follow |

## In real systems

- Debezium runs as Kafka Connect source connectors that read the MySQL binlog, the PostgreSQL write-ahead log (through
  logical decoding) or the MongoDB oplog. Each connector takes an initial snapshot and then streams changes, with
  offsets recorded in Kafka.
- PostgreSQL's logical decoding and replication slots, MySQL's row-based binlog, MongoDB change streams and DynamoDB
  Streams expose change feeds as supported interfaces.
- Kafka topics with `cleanup.policy=compact` keep the latest value per key and remove keys whose latest value is a
  tombstone after `delete.retention.ms`.

## Pitfalls and misconceptions

- **"Dual writes are fine if each write is retried."** Retries do not fix the ordering race; the systems can still
  diverge silently.
- **Starting CDC without a snapshot aligned to a log offset.** The derived system either misses rows or applies changes
  twice.
- **Expecting CDC consumers to be up to date.** CDC is asynchronous; read-your-writes problems apply.
- **Compacting a topic whose messages are partial updates.** Compaction keeps only the last message per key, so each
  message must carry the full new value.

## Interview angle

Explain why writing to a database and a search index from application code leads to inconsistency (ordering race and
partial failure), and how CDC fixes it by giving the derived systems a single leader. Be ready to describe bootstrapping
a new consumer with a snapshot plus offset, or from a compacted topic, and to name a CDC tool and how it reads the
source database's log.

## Check yourself

<details><summary>Give two ways dual writes make systems inconsistent.</summary>Concurrent writers can reach the two systems in different orders, so each ends with a different value and no error is raised. And one write can succeed while the other fails, which only atomic commit would prevent.</details>

<details><summary>Why must a CDC snapshot correspond to a known log offset?</summary>After loading the snapshot, the consumer must start applying changes exactly where the snapshot left off. An earlier position would reapply changes and a later one would skip some.</details>

<details><summary>How does log compaction let you rebuild a derived system without a new snapshot?</summary>The compacted topic keeps the latest value for every key, so a new consumer that reads it from offset 0 sees a full copy of the current data, then keeps following new changes.</details>

## Read in the book

pp. 451–457 (Databases and Streams, Keeping Systems in Sync, Change Data Capture).
