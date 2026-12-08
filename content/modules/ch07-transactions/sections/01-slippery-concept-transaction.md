## Big idea

A [[transaction|transaction]] groups several reads and writes into one unit that either commits entirely or aborts
entirely, so the application can retry instead of untangling [[partial-failure|partial failures]]. Its guarantees are summarised as
[[acid|ACID]]: [[atomicity|atomicity]] (abortability), [[acid-consistency|consistency]] (really the application's
invariants), [[isolation|isolation]] (concurrent transactions do not interfere) and [[durability|durability]]
(committed data survives). Each term is fuzzier than the acronym suggests, and
[[multi-object-transaction|multi-object transactions]] are where they matter most.

## Explanation

**Why transactions exist.** Databases and applications crash mid-write, networks cut clients off, several clients
overwrite each other, readers see half-finished updates, and race conditions cause strange bugs. Handling all of that
by hand is a lot of work. For decades the answer has been the transaction: group operations so that conceptually they
execute as one, ending in *commit* or *abort* (rollback). After an abort the application can safely retry, and it
never has to reason about *partial failure*. Transactions are not a law of nature but a tool to simplify the
programming model, and their *safety guarantees* have costs. Some applications weaken or drop them for performance or
availability, and some safety properties can be had without them. This chapter covers what can go wrong and how
databases guard against it, especially concurrency control and isolation levels, for single-node and distributed
databases alike.

**A slippery concept.** Almost every relational database follows the transaction style of IBM System R (1975); MySQL,
PostgreSQL, Oracle and SQL Server are strikingly similar to it. In the late 2000s, NoSQL databases offered new data
models with replication and partitioning built in, and transactions were the main casualty: dropped entirely, or the
word redefined to mean something much weaker. Two myths followed: that transactions cannot scale, and that "serious
applications" with "valuable data" need them. Both are hyperbole; transactions have advantages and limits like any
design choice.

**ACID.** Härder and Reuter coined the acronym in 1983 to give fault tolerance precise terms, but implementations
differ (isolation especially), so "ACID compliant" says little: it has become mostly marketing. Systems that are not
ACID are sometimes called *BASE* (basically available, soft state, [[eventual-consistency|eventual consistency]]), which is vaguer still; it
effectively means "not ACID".

- **[[atomicity|Atomicity]].** In multi-threaded programming, "atomic" means no other thread can see a half-done
  operation. ACID atomicity is *not* about concurrency (that is isolation). It describes what happens when a fault
  (crash, network cut, full disk, constraint violation) occurs partway through several writes: the transaction is
  aborted and the database discards the writes it had made. Without it you cannot tell which changes took effect, and
  retrying risks duplicates. With it, an aborted transaction changed nothing and can be retried. *Abortability* would
  be a better name.
- **[[acid-consistency|Consistency]].** The word has at least four meanings: replica consistency (Chapter 5),
  [[consistent-hashing|consistent hashing]] (Chapter 6), [[linearizability|linearizability]] in the [[cap-theorem|CAP theorem]] (Chapter 9), and, in ACID, the database being in
  a "good state". ACID consistency means application *invariants* stay true (credits and debits balance) if every
  transaction preserves them. The *application* must write correct transactions; the database can check only some
  invariants (foreign keys, uniqueness) and stores whatever it is given. Atomicity, isolation and durability are
  database properties; consistency is an application property, so the C does not really belong in ACID (it was
  reportedly added to make the acronym work).
- **[[isolation|Isolation]].** When clients touch the same records concurrently, race conditions appear: two clients
  each read a counter at 42, add 1 and write 43, so one increment is lost. Isolation means concurrent transactions
  cannot step on each other. Textbooks formalise it as *serializability*: the result is as if transactions ran one
  after another. In practice serializable isolation is rarely used because of its cost; Oracle 11g's "serializable"
  level is actually the weaker snapshot isolation. Sections 7.2 and 7.3 explore weaker levels.
- **[[durability|Durability]].** Once a transaction commits, its data is not forgotten despite crashes or hardware
  faults. On one node this means nonvolatile storage, usually with a [[write-ahead-log|write-ahead log]] for recovery;
  in a replicated database, copies on some number of nodes. The database must wait for these before reporting a
  commit. Perfect durability does not exist: if every disk and backup is destroyed, nothing can help.

**Disk vs replication: nothing is perfect.** Durability once meant archive tape, then disk, now often replication.

- A dead machine's disk keeps your data but makes it unavailable; replicas stay available.
- Correlated faults (power loss, a bug that crashes every node on the same input) can take out all replicas at once,
  so in-memory databases still write to disk.
- [[asynchronous-replication|Asynchronous replication]] can lose recent writes when the leader fails.
- On sudden power loss, SSDs have violated their guarantees, even `fsync`; disk firmware has bugs.
- Storage engine and filesystem interactions can corrupt files after a crash.
- Data can silently rot on disk; if unnoticed, replicas and recent backups may be corrupt too, so you need historical
  backups.
- One study found 30–80% of SSDs develop a bad block in their first four years; hard drives have fewer bad sectors
  but fail completely more often.
- An unpowered SSD can start losing data within weeks, depending on temperature.

So combine disk writes, remote replication and backups, and treat "guarantees" with scepticism.

**Single-object and multi-object operations.** Atomicity (all-or-nothing on error) and isolation (others see all of a
transaction's writes or none) matter most when one transaction changes several objects that must stay in sync. An
email app stores an unread counter beside the messages ([[denormalization|denormalized]] for speed). Without
isolation a user may see a new unread email while the counter still says zero: a *dirty read* of uncommitted data.
Without atomicity, a failure between inserting the email and incrementing the counter leaves them out of sync; with
it, the insert is rolled back.

- *Grouping:* relational databases tie a transaction to the client's TCP connection: everything between `BEGIN
  TRANSACTION` and `COMMIT` on that connection. That is imperfect: if the connection drops after the client sent
  `COMMIT` but before the acknowledgement, the client cannot tell whether it committed. A transaction manager can use
  a unique transaction ID instead (Chapter 12).
- *No grouping:* many nonrelational databases have no such mechanism. A multi-put API may update some keys and fail on
  others, leaving partial updates.

**Single-object writes.** Even one object needs atomicity and isolation. Writing a 20 KB JSON document raises
questions: is a half-received 10 KB fragment stored? Does a power failure splice old and new values? Can a concurrent
reader see a partial value? Storage engines almost universally make single-object writes on one node atomic (via a
crash-recovery log) and isolated (via a per-object lock). Some offer richer single-object operations, such as an
atomic increment (which avoids the read-modify-write race) and compare-and-set (write only if the value is unchanged;
section 7.3). These prevent lost updates, but they are not transactions in the usual sense. Calling them "lightweight
transactions" or "ACID" is marketing; a transaction normally groups several operations on several objects. (In ACID
terms, an "atomic increment" is really an *isolated* increment.)

**Do we need multi-object transactions?** Many distributed stores dropped them because they are hard across partitions
and can hurt availability or performance, though nothing fundamentally prevents them (Chapter 9). Single-object
operations suffice for some uses, but coordinated writes are common:

- *Foreign keys* (or graph edges) must stay valid when inserting records that refer to each other.
- *Documents* keep related fields together, but missing joins encourage denormalization, and denormalized copies must
  be updated together.
- *Secondary indexes* are separate objects from the record; without isolation a record can appear in one index but
  not yet in another.

You can build these without transactions, but error handling gets much harder and concurrency bugs appear.

**Handling errors and aborts.** ACID databases would rather abort a transaction than leave it half-finished. Leaderless
datastores work on a best-effort basis: they do what they can and do not undo work after an error, leaving recovery to
the application. Many developers think only of the happy path; ORMs such as Rails's ActiveRecord and Django do not
retry aborted transactions but raise exceptions and discard the user's input, wasting the point of aborts. Retrying is
simple and effective, but not perfect:

- If the commit succeeded but the acknowledgement was lost, a retry runs the transaction twice unless the application
  deduplicates (see [[idempotence|idempotence]]).
- If the error is overload, retries make it worse: limit them, back off exponentially, and treat overload errors
  differently.
- Retry only transient errors (deadlock, isolation violation, network blip, failover), not permanent ones such as a
  constraint violation.
- Side effects outside the database (sending an email) happen even if the transaction aborts; coordinating several
  systems needs [[two-phase-commit|two-phase commit]] (Chapter 9).
- If the client process dies while retrying, the data it was writing is lost.

## Diagram

Atomicity in the email example: a failure after the insert rolls the insert back, so mailbox and counter stay in sync.

```mermaid
sequenceDiagram
  participant App
  participant DB as Database
  App->>DB: BEGIN
  App->>DB: INSERT email for user 2
  DB-->>App: ok
  App->>DB: UPDATE unread counter + 1
  DB--xApp: error (disk full)
  App->>DB: ROLLBACK
  Note over DB: email insert undone, nothing half-applied
  App->>DB: retry the whole transaction later
```

## Trade-offs

| Letter | Whose property | What it promises | Common misunderstanding |
| --- | --- | --- | --- |
| Atomicity | Database | All writes or none after a fault; safe retry | Thinking it is about concurrency |
| Consistency | Application | Invariants preserved by correct transactions | Expecting the database to enforce all rules |
| Isolation | Database | Concurrent transactions do not interfere | Assuming the default level is serializable |
| Durability | Database | Committed data survives faults | Believing any single technique is enough |

## In real systems

- PostgreSQL, MySQL (InnoDB) and SQL Server all default to a weaker isolation level than serializable (read committed
  or repeatable read), so "ACID" alone tells you little.
- MongoDB added multi-document transactions in version 4.0 after years of single-document atomicity, a sign that
  denormalized data and secondary indexes do need multi-object guarantees.
- Cassandra calls its single-partition compare-and-set "lightweight transactions"; when a database says
  "transactions", check whether they span several objects.

## Pitfalls and misconceptions

- **"ACID compliant" means the same everywhere.** Isolation levels and durability mechanisms differ widely.
- **Atomicity as concurrency control.** In ACID, atomicity is about aborting on faults; isolation handles concurrency.
- **Trusting the database for consistency.** It only enforces the constraints you declare.
- **Blind retries.** A lost acknowledgement plus a retry duplicates work; retries under overload amplify it.
- **Single-object compare-and-set called a transaction.** It cannot keep two objects in sync.

## Interview angle

Define each ACID letter precisely, stressing that atomicity means abortability and that consistency belongs to the
application. Give a multi-object example (counter plus rows, foreign keys, secondary indexes) and explain safe retry:
retry transient errors with backoff, deduplicate with idempotency keys, and keep side effects out of the transaction.

## Check yourself

<details><summary>What does atomicity mean in ACID, and why might "abortability" be a better word?</summary>If a fault occurs partway through a transaction's writes, the transaction is aborted and all its writes are discarded, so the application can safely retry. It is about recovering from faults, not about concurrency, which is why "abortability" describes it better.</details>

<details><summary>Why is consistency arguably not a property of the database?</summary>ACID consistency means application-defined invariants hold. Only the application can write transactions that preserve them; the database can check a few kinds of constraint but generally stores whatever it is given.</details>

<details><summary>Name two problems with simply retrying aborted transactions.</summary>Any two of: a transaction that actually committed but whose acknowledgement was lost runs twice; retries under overload make it worse; permanent errors will fail again; external side effects such as emails repeat; data is lost if the client dies while retrying.</details>

## Read in the book

pp. 221–233 (chapter introduction, The Slippery Concept of a Transaction, The Meaning of ACID, Single-Object and
Multi-Object Operations).
