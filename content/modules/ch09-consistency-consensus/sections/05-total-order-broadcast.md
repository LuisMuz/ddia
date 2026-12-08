## Big idea

[[total-order-broadcast|Total order broadcast]] delivers every message reliably to every node in the same order, and
once a message is delivered the order before it is fixed. It is a replicated log: the basis of
[[state-machine-replication|state machine replication]], serial transaction execution and [[fencing-token|fencing tokens]]. You can build
linearizable [[compare-and-set|compare-and-set]] from it, and it from a linearizable increment-and-get register. Both are equivalent to
consensus.

## Explanation

**The problem.** On one CPU core the total order is simply execution order. Across nodes, agreeing on one order is
tricky, and timestamp ordering is weaker than [[leader-based-replication|single-leader replication]]: a uniqueness constraint built on it cannot
tolerate any fault. A single leader orders everything on one core, but then: how do you scale past one leader's
throughput, and how do you fail over? That is the problem of [[total-order-broadcast|total order broadcast]], also
called atomic broadcast (a confusing name, unrelated to ACID atomicity) or total order multicast.

Scope matters: partitioned databases with one leader per partition usually order operations only *within* a partition,
so they cannot offer guarantees across partitions, such as consistent snapshots or foreign keys. Ordering across all
partitions is possible but needs extra coordination.

**Two safety properties.** Total order broadcast is a message-exchange protocol that must always satisfy:

- **Reliable delivery:** nothing goes missing; a message that reaches any node eventually reaches every node.
- **Totally ordered delivery:** every node delivers messages in the same order.

These must hold even with faulty nodes or networks. Messages cannot be delivered during a network interruption, but the
algorithm retries until they get through, and then still delivers them in the right order.

**Using it.** [[coordination-service|ZooKeeper]] and etcd implement total order broadcast, a hint of its link to consensus.

- *Database replication:* if each message is a write and every replica processes the same writes in the same order,
  replicas stay consistent, apart from temporary lag. This is
  [[state-machine-replication|state machine replication]] (Chapter 11 returns to it).
- *Serializable transactions:* if each message is a deterministic [[stored-procedure|stored procedure]] and every node runs them in the same
  order, partitions and replicas stay consistent ([[serial-execution|actual serial execution]]).
- *Order fixed at delivery:* a node may not retroactively insert a message before ones already delivered. This is what
  makes total order broadcast stronger than timestamp ordering.
- *A log:* delivering a message is like appending to a log (replication log, transaction log, write-ahead log); every
  node reads the same sequence.
- *Fencing tokens:* append every lock request to the log; its sequence number is monotonically increasing and serves
  as a fencing token. ZooKeeper calls it `zxid`.

**Linearizable storage from total order broadcast.** They are not the same: total order broadcast is
*asynchronous* (order is guaranteed, timing is not, so a recipient may lag), while linearizability is a *recency*
guarantee. (Formally, a plain read-write register is the "easier" problem, solvable where consensus is not; adding
compare-and-set or increment-and-get makes it equivalent to consensus.) But you can build one on the other. For unique
usernames, imagine a linearizable register per username, initially null, claimed with compare-and-set (null → user
ID). Using the log:

1. Append a message tentatively claiming the username.
2. Read the log until your own message is delivered back to you. (Acknowledging right after enqueuing gives something
   like the x86 memory model, neither linearizable nor sequentially consistent.)
3. Look for claims on that username. If the first is yours, commit (perhaps by appending another message) and
   acknowledge; if the first is someone else's, abort.

All nodes see log entries in the same order, so they agree which concurrent claim came first and whether each write
committed or aborted. Serializable [[multi-object-transaction|multi-object transactions]] can be built on a log similarly. This makes *writes*
linearizable, but reads from a store updated asynchronously from the log may be stale: the result is
[[sequential-consistency|sequential consistency]] (timeline consistency), slightly weaker than linearizability. To make
reads linearizable:

- sequence the read through the log: append a message and perform the read when it comes back (etcd's quorum reads
  work somewhat like this);
- fetch the latest log position linearizably, wait until everything up to it is delivered, then read (ZooKeeper's
  `sync()`);
- read from a replica updated synchronously on writes (chain replication).

**Total order broadcast from linearizable storage.** Conversely, take a linearizable integer register with atomic
increment-and-get (or compare-and-set). For each message, increment-and-get the register and attach the value as a
sequence number, then send to all nodes, resending lost messages; recipients deliver in sequence-number order. Unlike
Lamport timestamps, these numbers have **no gaps**: a node that has delivered 4 and receives 6 knows it must wait for
5. Gap-free numbering is exactly what timestamp ordering lacks.

How hard is a linearizable increment-and-get integer? Trivial if nothing fails: a variable on one node. The difficulty
is network interruptions and restoring the value when that node fails. Think hard enough about a linearizable sequence
number generator and you end up with a consensus algorithm. This is not an accident. Total order broadcast, a linearizable
compare-and-set register and a linearizable increment-and-get counter are all **equivalent to consensus**: build any one
and you can build the rest, which is a deep and unexpected result. Section 9.7 tackles consensus directly.

## Diagram

Claiming a username through the log: every node sees the same order, so the first claim wins everywhere.

```mermaid
sequenceDiagram
  participant A as Node A
  participant Log as Total order broadcast log
  participant B as Node B
  A->>Log: append: claim "luna" for user 17
  B->>Log: append: claim "luna" for user 42
  Log-->>A: deliver 1: claim by 17
  Log-->>B: deliver 1: claim by 17
  Log-->>A: deliver 2: claim by 42
  Log-->>B: deliver 2: claim by 42
  Note over A: first claim is mine: commit
  Note over B: first claim is not mine: abort
```

## Trade-offs

| | Lamport / timestamp ordering | Total order broadcast |
| --- | --- | --- |
| Order known | Only after collecting all operations | Fixed at delivery |
| Gaps in sequence | Yes: cannot tell if something is missing | No: wait for the missing number |
| Fault tolerance for uniqueness | Halts if any node unreachable | Tolerates failures (via consensus) |
| Cost | Cheap, local | Needs consensus |

| Read option on top of a log | Linearizable? | Cost |
| --- | --- | --- |
| Read local replica | No (sequential consistency) | Fast |
| Sequence read through the log | Yes | One log round trip |
| `sync()` then read | Yes | Wait for log position |
| Synchronously updated replica (chain replication) | Yes | Slower writes |

## In real systems

- Apache Kafka is a partitioned log: total order within a partition, none across partitions, exactly the scope caveat
  above.
- Raft and ZooKeeper's Zab are, at heart, total order broadcast protocols; the replicated log drives a state machine
  (the key-value store).
- Calvin-style deterministic databases (and FaunaDB in its time) sequence transactions through a global log and then
  execute them deterministically on every replica.

## Pitfalls and misconceptions

- **"Atomic broadcast is about ACID atomicity."** It is only about reliable, totally ordered delivery.
- **Assuming log-based writes make reads linearizable.** Reads from an asynchronously updated replica are only
  sequentially consistent.
- **Using per-partition order as a global order.** Cross-partition guarantees need extra coordination.
- **"A counter on one node is a sequence generator."** Making it fault-tolerant is exactly consensus.

## Interview angle

Define total order broadcast (reliable plus totally ordered delivery, order fixed at delivery), connect it to
replicated logs and state machine replication, and walk through the username claim on a log. Finish with the
equivalence: linearizable compare-and-set, total order broadcast and consensus are interchangeable, which is why
coordination services expose a log.

## Check yourself

<details><summary>What two properties must total order broadcast always satisfy?</summary>Reliable delivery (a message delivered to one node is delivered to all) and totally ordered delivery (all nodes deliver messages in the same order), even when nodes or the network are faulty.</details>

<details><summary>Why do sequence numbers from a linearizable increment-and-get register beat Lamport timestamps for total order broadcast?</summary>They have no gaps, so a node that receives message 6 after delivering 4 knows it must wait for 5. With Lamport timestamps you can never know whether a smaller timestamp is still on its way.</details>

<details><summary>Building a username service on a log, why might reads still be stale, and how do you fix it?</summary>Reads from a store updated asynchronously from the log may lag (sequential consistency). Fix by sequencing reads through the log, waiting for the latest log position (like ZooKeeper's sync()) before reading, or reading from a synchronously updated replica.</details>

## Read in the book

pp. 348–352 (Total Order Broadcast, Using total order broadcast, Implementing linearizable storage using total order
broadcast, Implementing total order broadcast using linearizable storage).
