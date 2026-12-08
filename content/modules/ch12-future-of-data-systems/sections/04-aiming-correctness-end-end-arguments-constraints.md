## Big idea

A database with strong guarantees does not make an application correct. Duplicate suppression, integrity checks and
encryption can only be done completely by the endpoints of a communication, which is the
[[end-to-end-argument|end-to-end argument]]. So pass an [[operation-identifier|operation ID]] from the client all the
way to the database. Constraints such as uniqueness still need consensus, but in a log-based system that means routing
conflicting requests to the same partition and deciding them in order. A multi-partition operation such as a money
transfer can be made correct without atomic commit: log the request once, then derive the other changes from it.

## Explanation

**Why correctness needs more thought.** A stateless, read-only service that misbehaves can be fixed and restarted. A
database is built to remember things more or less forever, so a mistake may last forever too. For about four decades,
the transaction properties of atomicity, isolation and durability have been the main tool for building correct
applications, but that foundation is weaker than it looks:

- weak isolation levels are widely misunderstood;
- some systems drop transactions altogether for messier models such as leaderless replication;
- "consistency" is talked about constantly but rarely defined, and calls to "embrace weak consistency" often lack a
  clear idea of what that means in practice.

It is very hard to tell whether an application is safe at a given isolation level or replication configuration. Simple
designs often work under low concurrency and no faults, then show subtle bugs under load. Kyle Kingsbury's Jepsen tests
found large gaps between some products' claimed guarantees and their behaviour under network problems and crashes, and
even a perfect database can be misused by application code when its configuration is hard to understand. If you can
tolerate occasional unpredictable corruption or loss, you can hope for the best. If not,
[[serializability|serializability]] and [[atomic-commit|atomic commit]] work, but usually only within one datacentre,
and they limit scale and fault tolerance. Transactions are not going away, but they are not the last word on
correctness.

**The end-to-end argument for databases.** Serializable transactions do not protect you from an application bug that
writes wrong data or deletes good data. Immutable, append-only data makes such mistakes easier to recover from, but it is
not a cure-all. A subtler case is executing an operation exactly once.

- *Exactly-once execution.* When processing fails, you can drop the message (data loss) or retry it, but the first
  attempt may have succeeded unnoticed, so the work happens twice. Processing something twice is corruption too: a
  customer charged twice, a counter incremented twice. Exactly-once means the final effect is as if no fault occurred.
  [[idempotence|Idempotence]] is one of the best tools, but making a non-idempotent operation idempotent takes care:
  extra metadata (such as the set of operation IDs already applied) and [[fencing-token|fencing]] during failover.
- *Duplicate suppression is everywhere, and limited.* TCP uses sequence numbers to reorder packets and drop duplicates,
  but only within one connection. Many databases tie a transaction to a client connection. If the client loses the
  connection after sending `COMMIT` but before hearing back, it does not know whether the transaction committed. If it
  reconnects and retries a transfer that adds 11 to one account and subtracts 11 from another, the transfer may
  happen twice: 22 moved instead of 11. The textbook atomic transaction is not actually correct, and real banks do not
  work that way.
- *Two-phase commit is not enough either.* 2PC lets a coordinator reconnect and resolve in-doubt transactions, so
  client-to-database duplicates can be suppressed. But the user's browser talks to the web server over another network.
  A user on a weak mobile connection sends a form POST, loses the response and retries; the browser warns "submit this
  form again?" and they say yes. To the server it is a new request; to the database, a new transaction. (The
  Post/Redirect/Get pattern avoids the warning normally, but not when the POST times out.)

**Operation identifiers.** Making an operation idempotent across several network hops needs the end-to-end flow of the
request, not just the database's transactions. Generate a unique [[operation-identifier|operation ID]] in the client,
such as a UUID in a hidden form field or a hash of the relevant form fields, so a resubmitted form carries the same ID.
Pass it all the way to the database and execute at most one operation per ID: add a unique constraint on a `request_id`
column, and in the same transaction insert the request row and update the balances. A duplicate fails the insert and
aborts. Relational databases enforce uniqueness constraints correctly even at weak isolation levels, unlike an
application-level check-then-insert, which suffers [[write-skew|write skew]]. The requests table is also an event log:
the balance updates could be derived from it downstream (as in [[event-sourcing|event sourcing]]), provided each event
is processed exactly once, again by request ID.

**The end-to-end argument.** Saltzer, Reed and Clark (1984) argued that some functions can be implemented completely and
correctly only with the knowledge of the applications at the endpoints of a communication, so the communication system
itself cannot provide them fully; a partial version inside it may still be useful for performance. Duplicate
suppression is such a function: TCP removes duplicate packets and stream processors offer exactly-once processing, but
neither stops a user resubmitting a timed-out request. Only an ID passed from the end-user client to the database does.
The same holds for:

- *Integrity checks.* Ethernet, TCP and TLS checksums catch corruption on the wire, but not bugs in the software at
  either end or corruption on disk. Catching everything needs end-to-end checksums.
- *Encryption.* A Wi-Fi password protects against people snooping nearby, TLS against network attackers, but neither
  against a compromised server. Only end-to-end encryption and authentication cover everything.

The low-level features are still worth having, because they make higher-level problems rarer (HTTP would often be
mangled without TCP reordering packets). They are just not sufficient alone.

**Applying end-to-end thinking.** The application must take end-to-end measures such as duplicate suppression itself.
That is unfortunate, because fault-tolerance mechanisms are hard to get right, and we have not found the abstraction that
would hide the remaining high-level faults from application code. Transactions collapse many problems (concurrent
writes, constraint violations, crashes, network interruptions, disk failures) into commit or abort, a huge
simplification, but not enough. They are expensive, especially across heterogeneous systems, and when we avoid them we
reimplement fault tolerance in application code, where reasoning about concurrency and partial failure is hard and
mistakes cause lost or corrupted data. The author calls for abstractions that make application-specific end-to-end
correctness easy while performing and operating well at scale.

**Enforcing constraints.** Uniqueness is the main example: one user per username or email address, one file per name,
one person per seat. Similar constraints include a balance that never goes negative, never selling more than is in
stock, and no overlapping room bookings, and the same techniques usually apply.

- *Uniqueness needs consensus.* With concurrent requests for the same value, the system must decide which one wins and
  reject the rest. The usual way is a single leader that makes all decisions, which works if you accept routing every
  request through one node and that node does not fail; tolerating its failure is the [[consensus|consensus]] problem
  again. You can scale out by partitioning on the unique value (requests by request ID, usernames by hash of the
  username). Asynchronous multi-leader replication is ruled out, since two leaders may accept conflicting writes. To
  reject violations *immediately*, synchronous coordination is unavoidable.
- *Uniqueness in log-based messaging.* A log gives every consumer the same order ([[total-order-broadcast|total order
  broadcast]], equivalent to consensus), and a stream processor reads each partition sequentially on one thread. So:
  1. append every username request to a partition chosen by hash of the username;
  2. a processor reads the partition in order, keeps a local table of taken names, records the name and emits success
     if it is free, and emits a rejection otherwise;
  3. the client watches the output stream for the response to its request.

  This is the same as building linearizable storage on total order broadcast. It scales with the number of partitions,
  and it works for many other constraints, since the processor can apply arbitrary validation logic. The principle:
  route writes that may conflict to the same partition and process them sequentially (an idea pioneered by Bayou in the
  1990s).

**Multi-partition request processing.** A transfer touches three possibly different partitions: the request ID, the
payee account and the payer account. Traditionally it needs atomic commit across all three, forcing it into a total
order with every other transaction on those partitions and hurting throughput. Partitioned logs achieve the same
correctness without atomic commit:

1. The client gives the transfer a unique request ID and appends it to a log partition chosen by that ID.
2. A stream processor reads the requests and, for each, emits a debit instruction for payer A (partitioned by A) and a
   credit instruction for payee B (partitioned by B), both carrying the request ID.
3. Further processors consume the instructions, deduplicate by request ID, and apply them to balances.

Logging the request first is what avoids the distributed transaction: if the client sent the debit and credit directly,
both partitions would have to commit atomically. A single message write is atomic in almost every system, so the request
is either in the log or not. If the processor in step 2 crashes, it restarts from its checkpoint and may emit duplicate
instructions, but deterministically the same ones, which step 3 removes using the request ID. To prevent overdrafts,
add a processor partitioned by payer account that maintains balances and admits only valid transfers into the request
log. Splitting a multi-partition transaction into two differently partitioned stages plus an end-to-end request ID
applies every request exactly once to both accounts, despite faults, with no atomic commit protocol.

## Diagram

A transfer without atomic commit: the request is logged once, and the debit and credit are derived from it.

```mermaid
flowchart LR
  R["Transfer with request ID"] --> L[("Request log")]
  L --> P["Processor"]
  P --> D["Debit A"]
  P --> C["Credit B"]
```

## Trade-offs

| | Atomic commit across partitions | Log request, then derive changes |
| --- | --- | --- |
| Atomicity | Commit protocol (2PC) | One atomic message append |
| Duplicates | Handled inside the transaction | Request ID, deduplicated downstream |
| Throughput | Partitions coordinate with each other | Partitions processed independently |
| Visibility | Immediate after commit | Asynchronous; clients wait for output if needed |

| Mechanism | What it deduplicates | Misses |
| --- | --- | --- |
| TCP sequence numbers | Packets within one connection | Retries over a new connection |
| Transaction per connection or 2PC | Database-level retries | A user resubmitting a form |
| End-to-end operation ID | Every retry of the same operation | Nothing on the path, if checked at the end |

## In real systems

- Stripe's API accepts an `Idempotency-Key` header so retried requests return the first result instead of charging
  twice; many payment APIs work the same way.
- Kafka's idempotent producer attaches producer IDs and sequence numbers to suppress duplicates, but only within its
  session, which is the TCP lesson again: applications still need their own IDs.
- Username or reservation services often route claims by key to a single partition or single-writer service, the
  log-based uniqueness pattern.
- Saga-style payment flows record the request first and derive the debit and credit steps, each deduplicated by
  request ID.

## Pitfalls and misconceptions

- **"We use serializable transactions, so the data is correct."** Application bugs and duplicate user requests still
  corrupt it.
- **Retrying a non-idempotent transaction after a timeout.** It may already have committed; use an operation ID.
- **Checking uniqueness with select-then-insert.** Under weak isolation this suffers write skew; use a unique constraint
  or a single partition.
- **Accepting writes on several leaders for a unique value.** Conflicting writes may both succeed.
- **Sending a debit and a credit as two independent messages.** Without logging the request first, one may happen
  without the other.

## Interview angle

Explain the end-to-end argument with duplicate suppression: why TCP, transactions and 2PC are each insufficient, and how
a client-generated operation ID with a unique constraint fixes it. Then show how to enforce uniqueness with a
partitioned log and a single-threaded processor, and how to transfer money across partitions without 2PC.

## Check yourself

<details><summary>Why can't a database transaction alone prevent a user's double submission?</summary>The retry arrives as a new HTTP request and a new transaction, so the database sees two independent operations. Only an ID generated at the client and checked at the database recognises them as the same operation.</details>

<details><summary>How does a log-based system enforce unique usernames?</summary>Requests are partitioned by hash of the username, and a single processor per partition reads them in order, records which names are taken, and emits success or rejection messages that clients wait for.</details>

<details><summary>Why is the transfer request logged before deriving debit and credit instructions?</summary>Appending one message is atomic, so the request either exists or not. Debits and credits derived from it can be reproduced deterministically after a crash and deduplicated by request ID, so no cross-partition atomic commit is needed.</details>

## Read in the book

pp. 515–524 (Aiming for Correctness: The End-to-End Argument for Databases, Enforcing Constraints).
