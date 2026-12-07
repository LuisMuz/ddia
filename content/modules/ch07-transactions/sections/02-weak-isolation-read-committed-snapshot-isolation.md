## Big idea

Serializable isolation costs performance, so most databases default to weaker levels that block some race conditions
but not all. [[read-committed|Read committed]] forbids [[dirty-read|dirty reads]] and [[dirty-write|dirty writes]],
but still lets a transaction see different parts of the database at different moments ([[read-skew|read skew]]).
[[snapshot-isolation|Snapshot isolation]] gives each transaction a consistent snapshot, implemented with
[[mvcc|multi-version concurrency control]], so readers never block writers. Names are a mess: what PostgreSQL and
MySQL call [[repeatable-read|repeatable read]] is snapshot isolation.

## Explanation

**Why weak isolation matters.** Transactions that touch different data can run in parallel safely; races appear only
when one reads what another is changing, or both change the same data. Such bugs depend on unlucky timing, so they are
rare, hard to reproduce and hard to reason about in large codebases. Serializable isolation would let you pretend
there is no concurrency, but its cost leads many databases to use weaker levels. Those levels have caused real
financial losses, audits and corrupted customer data, and "just use an ACID database" misses the point, because many
"ACID" relational databases default to weak isolation too. You need to understand which races each level permits.

**Read committed.** The most basic level (below it, some databases offer *read uncommitted*, which prevents dirty
writes but not dirty reads) guarantees two things:

1. **No [[dirty-read|dirty reads]]:** you only see committed data. A transaction's writes become visible to others
   only when it commits, and then all at once. This matters because a partially applied multi-object update (the new
   email without the new counter) confuses users and other transactions, and because an aborted transaction's writes
   are rolled back, so a dirty reader would have seen data that never existed.
2. **No [[dirty-write|dirty writes]]:** you only overwrite committed data. Normally the later write wins; if the
   earlier write belongs to an uncommitted transaction, overwriting it is a dirty write. Without this rule, two buyers
   of the same used car could each win one of the two updates: Bob gets the listing, Alice gets the invoice. Read
   committed prevents that. It does *not* prevent the counter race from section 7.1: the second write comes after the
   first commits, so it is not dirty, just wrong (section 7.3).

**Implementing read committed.** It was the default in Oracle 11g, PostgreSQL, SQL Server 2012, MemSQL and others.

- *Dirty writes:* row-level locks. A transaction must lock a row or document before modifying it and hold the lock
  until it commits or aborts; a second writer waits. Databases do this automatically.
- *Dirty reads:* read locks would work, but one long write transaction would stall many readers and spread slowdowns
  across the application. So most databases remember both the old committed value and the uncommitted new value, and
  give readers the old one until the writer commits. (In 2017 only IBM DB2 and SQL Server with
  `read_committed_snapshot=off` used locks for this.)

**The problem with read committed: [[read-skew|read skew]].** Alice has $500 in each of two accounts, and a transfer
moves $100 between them. If she reads one balance before the transfer commits ($500) and the other after it ($400),
she sees a total of $900: $100 has apparently vanished. Rereading the first account would now give $600, hence the
name *nonrepeatable read*. Under read committed this is allowed, since each value was committed when read. (This
"skew" means a timing anomaly, not the partition skew of Chapter 6.) For Alice a reload fixes it, but some work cannot
tolerate it:

- **Backups** take hours while writes continue; parts of the copy are older than others, and restoring makes the
  inconsistency permanent.
- **Analytic queries and integrity checks** that scan large parts of the database give nonsense if they see different
  parts at different times.

**[[snapshot-isolation|Snapshot isolation]].** Each transaction reads from a consistent snapshot: everything committed
when the transaction *started*, and nothing committed later. It is ideal for long read-only queries such as backups and
analytics, which are much easier to reason about on frozen data. PostgreSQL, MySQL/InnoDB, Oracle, SQL Server and others
support it.

**Implementing snapshot isolation.** Writes still take locks (a writer can block another writer of the same object),
but reads take none: *readers never block writers, and writers never block readers*. The database keeps several
committed versions of each object side by side, because different in-progress transactions need different points in
time; this is [[mvcc|MVCC]]. (Read committed alone would need only two versions; engines with MVCC usually use it for
read committed too, taking a new snapshot per *query* instead of per *transaction*.)

In PostgreSQL's design, each transaction gets an always-increasing transaction ID (txid; 32-bit, with vacuum handling
wraparound), and every write is tagged with it:

- Each row has `created_by` (the inserting txid) and `deleted_by` (empty until a transaction deletes it).
- A delete only sets `deleted_by`; garbage collection removes the row once no transaction can see it.
- An update is a delete plus a create: subtracting $100 leaves a $500 row deleted by txid 13 and a $400 row created by
  txid 13.

**Visibility rules.** When a transaction starts, the database notes every transaction still in progress. It then
ignores writes by those transactions (even if they commit later), by aborted transactions, and by transactions with a
later txid; everything else is visible. Equivalently, an object is visible if the transaction that created it had
committed when the reader started, and it is either not deleted or deleted by a transaction that had not committed
when the reader started. Because values are never updated in place, a long-running transaction can keep reading old
versions at little cost.

**Indexes under MVCC.** One option: the index points to every version, and queries filter out invisible ones; garbage
collection removes index entries along with old versions (PostgreSQL avoids index updates when versions fit on the same
page). Another: CouchDB, Datomic and LMDB use append-only, copy-on-write [[b-tree|B-trees]]. A write copies each
modified page and its parents up to a new root, leaving untouched pages shared. Each root is a consistent snapshot, so
no txid filtering is needed, though compaction and garbage collection are.

**Repeatable read and naming confusion.** Oracle calls snapshot isolation *serializable*; PostgreSQL and MySQL call it
*[[repeatable-read|repeatable read]]*. The SQL standard's isolation levels come from System R (1975), before snapshot
isolation existed. Its repeatable read looks similar, so vendors use that name to claim compliance. The standard's
definitions are ambiguous and imprecise, implementations of "repeatable read" differ widely, most do not meet the
formal research definition, and IBM DB2 uses the name for serializability. Nobody really knows what repeatable read
means, so test what your database actually does.

## Diagram

Read skew under read committed: Alice's two reads straddle the transfer.

```mermaid
sequenceDiagram
  participant A as Alice (read-only)
  participant DB as Database
  participant T as Transfer transaction
  A->>DB: read account 1
  DB-->>A: 500
  T->>DB: account 1 + 100
  T->>DB: account 2 - 100
  T->>DB: COMMIT
  A->>DB: read account 2
  DB-->>A: 400 (total looks like 900)
  Note over A,DB: Snapshot isolation would return 500 here, from the snapshot taken at Alice's start
```

## Trade-offs

| Level | Prevents | Still allows | Typical implementation |
| --- | --- | --- | --- |
| Read uncommitted | Dirty writes | Dirty reads and everything below | Write locks |
| Read committed | Dirty reads, dirty writes | Read skew, lost updates, write skew | Write locks; old and new value per object (or a snapshot per query) |
| Snapshot isolation | Above, plus read skew | Write skew; lost updates in some engines | Write locks; MVCC, one snapshot per transaction |

## In real systems

- PostgreSQL defaults to read committed; its repeatable read is snapshot isolation, and `VACUUM` cleans up dead row
  versions (a long-open transaction holds them back).
- MySQL/InnoDB defaults to repeatable read, built on undo logs (an MVCC variant).
- `pg_dump` runs inside a single snapshot transaction, so backups are consistent while writes continue.

## Pitfalls and misconceptions

- **"ACID database, so no race conditions."** The default level is usually read committed.
- **Trusting isolation level names.** "Serializable" in Oracle and "repeatable read" in PostgreSQL and MySQL are
  snapshot isolation; DB2's "repeatable read" is serializable.
- **Running backups or audits under read committed.** They can capture an inconsistent state.
- **Long-running transactions under MVCC.** They keep old versions alive and bloat storage.
- **Assuming read committed stops the counter race.** It is not a dirty write, so it is not prevented.

## Interview angle

Walk through read committed (no dirty reads or writes, via row locks plus remembered old values) and show read skew
with the bank transfer. Then explain snapshot isolation with MVCC: txids, `created_by`/`deleted_by`, visibility rules,
and why readers and writers do not block each other. Mention the naming confusion as a reason to test your database.

## Check yourself

<details><summary>What is the difference between a dirty read and a dirty write?</summary>A dirty read sees data written by a transaction that has not committed yet. A dirty write overwrites a value written by a transaction that has not committed yet. Read committed prevents both.</details>

<details><summary>Why does read committed allow read skew, and why does that matter for backups?</summary>Each read only needs to see committed data, so two reads in one transaction can see the database at different moments, before and after another transaction commits. A backup taking hours would mix old and new states, and restoring it would make the inconsistency permanent.</details>

<details><summary>Under MVCC snapshot isolation, which writes does a transaction ignore?</summary>Writes by transactions that were still in progress when it started (even if they commit later), writes by aborted transactions, and writes by transactions with a later transaction ID. Everything else is visible.</details>

## Read in the book

pp. 233–242 (Weak Isolation Levels, Read Committed, Snapshot Isolation and Repeatable Read).
