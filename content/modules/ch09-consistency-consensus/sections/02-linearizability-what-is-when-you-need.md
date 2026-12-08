## Big idea

[[linearizability|Linearizability]] makes a replicated system behave as if there were a single copy of the data and
every operation on it were atomic. It is a *recency* guarantee: once any read has seen a new value, every later read
must see it too. It applies to single objects ([[register|registers]]), unlike
[[serializability|serializability]], which is about [[multi-object-transaction|multi-object transactions]]. You need it for locks and
[[leader-election|leader election]], for hard uniqueness constraints, and whenever two communication channels can race.

## Explanation

**The illusion of one copy.** Ask two replicas of an eventually consistent database the same question at the same time
and you can get two answers. [[linearizability|Linearizability]] (also called atomic, strong, immediate or external
consistency) removes that confusion: the system appears to have one copy of the data, with atomic operations, so the
application can ignore the replicas. As soon as a write completes, every client must be able to read that value, not
something from a stale cache or replica.

Example: Alice and Bob are watching the end of a World Cup final on their phones. Alice refreshes, sees the final
score and tells Bob. Bob refreshes, but his request hits a lagging replica and the game still looks unfinished. Had
they refreshed simultaneously, different answers would be unsurprising; but Bob refreshed *after* hearing Alice, so he
expects a result at least as recent as hers. That stale read violates linearizability.

**What makes a system linearizable.** Consider clients reading and writing a key *x*, which the literature calls a
[[register|register]] (in practice a key, a row or a document). Each request is a bar from the time it is sent to the
time its response arrives; because of network delays, the client knows only that the database processed it somewhere
within that interval. (The analysis pretends there is a global clock, which is fine as long as the algorithm itself
cannot see it.) *x* starts at 0 and client C writes 1 while A and B keep reading:

- A read that finishes before the write starts must return 0.
- A read that starts after the write finishes must return 1.
- A read that overlaps the write is concurrent with it and may return 0 or 1.

That is not enough: readers could see the value flip back and forth while the write is in progress, which no single
copy would do. (A register with only those rules is a *regular register*.) Linearizability adds: there is some instant
during the write when *x* atomically flips from 0 to 1, so **once any read has returned 1, every read that starts
afterwards must return 1**, even if the write has not yet completed.

You can picture each operation taking effect at a single instant inside its bar. Joining those instants gives a
sequence that must be a valid history for a register (each read returns the most recently written value), and the
line joining them must always move forward in time. With [[compare-and-set|compare-and-set]] added (`cas(x, old, new)` succeeds only if
*x* still equals `old`), some consequences:

- Requests sent in one order may be applied in another if they are concurrent: perhaps a read was delayed in the
  network and arrived after two writes.
- A read may return a written value before the writer receives its "ok"; the acknowledgement was simply delayed.
- No transaction isolation is implied: another client may change the value between your reads. `cas` lets you check
  that nobody changed it concurrently; a `cas` whose expected value is stale fails.
- A read that returns an older value than one *another* client already read, when it started after that read
  finished, is not linearizable: Alice and Bob again.

The formal definition is more precise, and linearizability can be checked, at considerable computational cost, by
recording the timing of every request and response and searching for a valid sequential order.

**Linearizability vs serializability.** Both sound like "can be arranged in a sequential order", but they differ:

- [[serializability|Serializability]] is an *isolation* property of *transactions* touching multiple objects: the
  result equals some serial order, which may differ from the order the transactions actually ran.
- Linearizability is a *recency* guarantee on reads and writes of a *single object*. It does not group operations, so
  it does not prevent [[write-skew|write skew]] unless you add measures such as materialising conflicts.

A database providing both offers [[strict-serializability|strict serializability]] (strong one-copy serializability).
[[two-phase-locking|Two-phase locking]] and [[serial-execution|actual serial execution]] are typically linearizable; [[serializable-snapshot-isolation|serializable snapshot isolation]] is not,
because reads come from a snapshot that by design excludes more recent writes.

**When you need it.** A stale sports score harms nobody, but some things only work with linearizability:

- **Locking and [[leader-election|leader election]].** A single-leader system must have exactly one leader. One way
  is a lock that every starting node tries to acquire; whoever succeeds leads. However it is implemented, that lock must
  be linearizable, or nodes will disagree on who holds it. [[coordination-service|Coordination services]] such as
  ZooKeeper and etcd use consensus to provide linearizable operations fault-tolerantly. (Strictly, their writes are
  linearizable but reads may be stale unless you ask for a quorum read in etcd or call `sync()` first in ZooKeeper.)
  Locks still need care, such as fencing (section 8.5), and libraries like Apache Curator offer higher-level recipes.
  Some databases lock at fine granularity: Oracle RAC takes a lock per disk page across nodes sharing a disk, so it
  usually needs a dedicated cluster interconnect.
- **Constraints and uniqueness.** To guarantee, as data is written, that a username, email address or file path is
  unique, so that one of two concurrent attempts fails, you need linearizability. It works like acquiring a lock on the
  name, or a compare-and-set that assigns it only if untaken. Similar constraints: a balance that never goes negative,
  not selling more stock than exists, not double-booking a seat. All need one up-to-date value that every node agrees
  on. Some can be treated loosely (overbook a flight and compensate passengers), but a hard uniqueness constraint
  requires linearizability. Foreign key and attribute constraints do not.
- **Cross-channel timing dependencies.** Bob only noticed the stale score because of a second channel: Alice's voice.
  In software: a web server stores an uploaded photo in file storage, then puts a "resize this" message on a queue
  (the photo is too big for the queue). If the queue is faster than the storage service's internal replication, the
  resizer may fetch an old version of the photo or nothing, and the full-size and resized images stay permanently
  inconsistent. Two channels (storage and queue) race. Linearizable storage prevents it; if you control the second
  channel, read-your-writes-style techniques also work, at the cost of complexity.

## Diagram

The photo-resizing race: the message queue overtakes replication inside the file storage service.

```mermaid
sequenceDiagram
  participant W as Web server
  participant S1 as Storage replica 1
  participant S2 as Storage replica 2
  participant Q as Message queue
  participant R as Resizer
  W->>S1: 1. store full-size photo
  S1-->>W: 2. ok
  W->>Q: 3. resize job
  Q->>R: 4. deliver job
  R->>S2: 5. fetch photo
  S2-->>R: old version (replication not done yet)
  S1->>S2: replicate new photo (too late)
```

## Trade-offs

| | Linearizability | Serializability |
| --- | --- | --- |
| Applies to | Single objects (registers) | Transactions over many objects |
| Guarantees | Recency: reads see the latest completed write | Result equals some serial order |
| Order | Must respect real time | Serial order may differ from real time |
| Prevents write skew? | No (without extra measures) | Yes |
| Both together | Strict serializability | Strict serializability |

## In real systems

- etcd's `Txn` with a compare on a key's revision, and ZooKeeper's ephemeral sequential znodes, are the standard
  building blocks for leader election and locks.
- Unique indexes in a single-leader relational database rely on the leader serialising inserts; enforcing uniqueness
  across regions needs a linearizable (consensus-backed) store such as Spanner.
- Until December 2020, Amazon S3 was only eventually consistent for overwrites and some reads, which produced exactly
  the upload-then-process races described here; it now offers strong [[read-after-write-consistency|read-after-write consistency]].

## Pitfalls and misconceptions

- **Confusing linearizability with serializability.** One is recency for single objects, the other isolation for
  transactions.
- **"Reads may return old or new values during a write, so anything goes."** Once any reader sees the new value, no
  later read may see the old one.
- **Assuming a coordination service's reads are linearizable by default.** ZooKeeper and etcd reads can be stale
  unless requested otherwise.
- **Ignoring side channels.** A queue, a phone call or a second service can expose stale reads.

## Interview angle

Define linearizability with the "single copy, atomic flip" picture and the Alice and Bob example, contrast it with
serializability (and name strict serializability), and give the three use cases: leader election and locks,
uniqueness constraints, and races between two channels such as storage and a queue.

## Check yourself

<details><summary>A read starts after another client's read returned the new value, but returns the old value. Is that linearizable?</summary>No. Once any read has returned the new value, all reads that start afterwards must return it too, even if the write has not finished.</details>

<details><summary>Why is serializable snapshot isolation not linearizable?</summary>Reads come from a consistent snapshot that by design excludes writes more recent than the snapshot, so a read can miss a write that completed before it started.</details>

<details><summary>Why does a unique username constraint need linearizability?</summary>Two concurrent registrations must not both succeed, so all nodes must agree on a single, up-to-date value for who owns the name, like a lock or a compare-and-set.</details>

## Read in the book

pp. 324–332 (Linearizability, What Makes a System Linearizable?, Relying on Linearizability).
