## Big idea

[[leader-based-replication|Single-leader replication]] can be linearizable, if reads go to a leader that really is the leader. Consensus algorithms
are linearizable, [[multi-leader-replication|multi-leader replication]] is not, and leaderless quorums are best assumed not to be. Linearizability
has a cost. During a network fault, replicas cut off from the rest must become unavailable to stay linearizable: the
honest core of the [[cap-theorem|CAP theorem]]. Even without faults it is slow, because response time is bounded below
by network delay uncertainty. Most systems give it up for performance, not fault tolerance.

## Explanation

**Which replication methods can be linearizable?** The simplest linearizable system keeps one copy of the data, but
then a single failure loses the data or makes it unreachable. So we replicate, and compare the Chapter 5 methods:

- **Single-leader: potentially linearizable.** Reads from the leader, or from synchronously updated followers, can be
  linearizable. Not every such database is, by design ([[snapshot-isolation|snapshot isolation]]) or through concurrency bugs. It also relies
  on knowing who the leader is: a node that wrongly believes it is the leader (section 8.5) will likely violate
  linearizability, and asynchronous failover can lose committed writes, violating durability *and* linearizability.
  (Sharding with a leader per partition does not matter, since linearizability is a single-object guarantee.)
- **Consensus algorithms: linearizable.** They resemble single-leader replication but include measures against split
  brain and stale replicas, so they can implement linearizable storage safely; [[coordination-service|ZooKeeper]] and etcd work this way.
- **Multi-leader: not linearizable.** Writes are processed on several nodes concurrently and replicated
  asynchronously, so conflicts arise, an artefact of there being no single copy.
- **Leaderless: probably not linearizable.** People claim "strong consistency" from *w* + *r* > *n*, but it depends on
  the configuration and the definition. [[last-write-wins|Last write wins]] on [[time-of-day-clock|time-of-day clocks]] (as in Cassandra) is
  almost certainly not linearizable because of [[clock-drift|clock skew]], and [[sloppy-quorum|sloppy quorums]] ruin it entirely.

**Linearizability and quorums.** Even strict quorums can fail it, because of variable network delay. With *n* = 3,
a writer sends *x* = 1 to all three replicas (*w* = 3). Concurrently, reader A queries two replicas (*r* = 2) and gets
the new value from one of them; then reader B, starting after A has finished, queries a different two replicas and
gets the old value from both. The quorum condition holds, yet B sees an older value than A: Alice and Bob again.

- Dynamo-style quorums can be made linearizable at a performance cost: readers must do [[read-repair|read repair]] *synchronously*
  before returning, and writers must read the latest state from a quorum before writing.
- Riak skips synchronous read repair for performance. Cassandra waits for it on quorum reads but still loses
  linearizability with concurrent writes to a key because of last write wins.
- Only reads and writes can be made linearizable this way, not [[compare-and-set|compare-and-set]], which needs consensus.

Safest assumption: a leaderless Dynamo-style system is not linearizable.

**The cost: availability under network faults.** Take two datacentres with a network interruption between them,
while clients can still reach each datacentre:

- **Multi-leader:** each datacentre keeps working; writes queue up and are exchanged when the link returns.
- **Single-leader:** the leader lives in one datacentre, so writes and linearizable reads from the other must cross
  the link synchronously. When it breaks, clients of the follower datacentre cannot write or read linearizably; they
  can only read possibly stale data. If the application needs linearizability, it is down there until the link is
  repaired (clients that can reach the leader's datacentre are fine).

**The [[cap-theorem|CAP theorem]].** This is not specific to replication schemes or multiple datacentres: it applies
to *any* linearizable database on any unreliable network, even within one datacentre.

- If you require linearizability and some replicas are disconnected, they must wait or return errors: they are
  *unavailable*.
- If you do not require linearizability, each replica can process requests independently while disconnected, staying
  available but not linearizable.

These are sometimes called CP and AP, but that classification has flaws and is best avoided. So applications that do
not need linearizability tolerate network problems better. Eric Brewer named this CAP in 2000, though designers had
known the trade-off since the 1970s. It began as a rule of thumb without precise definitions, meant to start a
discussion. At a time when many distributed databases offered linearizable semantics on shared-storage clusters, it
pushed engineers to explore shared-nothing designs suited to large web services. It deserves credit for that culture
shift, which led to the NoSQL explosion from the mid-2000s.

**Why CAP is unhelpful.** "Consistency, Availability, Partition tolerance: pick two" is misleading:

- Network partitions are faults; you do not get to choose them. When the network works, a system can be both
  linearizable and totally available. During a partition you must pick one, so "either Consistent or Available when
  Partitioned" is a better phrasing.
- Definitions of availability conflict, and the formal theorem's definition does not match the usual meaning; many
  "highly available" systems do not satisfy CAP's idiosyncratic one.
- The formal theorem is very narrow: one consistency model (linearizability) and one fault (a
  [[network-partition|network partition]]), saying nothing about delays, dead nodes or other trade-offs. (The "P" is a
  network partition, not a data partition.)

It was historically influential but has little practical value for design, and more precise impossibility results
have superseded it.

**The cost: latency, all the time.** Surprisingly few systems are linearizable. Even RAM on a multi-core CPU is not:
a write by one core may not be visible to a read on another core shortly afterwards unless a
[[memory-barrier|memory barrier (fence)]] is used. Each core has its own cache and store buffer, writes reach main
memory asynchronously, and there are several copies of the data. CAP does not explain this, since a core cut off from
the rest of the computer is not expected to keep working: the reason is *performance*. Many distributed databases
likewise drop linearizability mainly for speed, not fault tolerance. Linearizability is slow all the time, not only
during faults. And no faster algorithm exists: Attiya and Welch proved that the response time of linearizable reads and
writes is at least proportional to the uncertainty of network delays, which is large in real networks. Weaker models
can be much faster, which matters for latency-sensitive systems (Chapter 12 discusses avoiding linearizability
without sacrificing correctness).

## Diagram

A strict quorum (*n* = 3, *w* = 3, *r* = 2) that is still not linearizable: B starts after A finishes but reads an
older value.

```mermaid
sequenceDiagram
  participant A as Reader A
  participant R1 as Replica 1
  participant R2 as Replica 2
  participant R3 as Replica 3
  participant B as Reader B
  Note over R1: writer's x = 1 arrives early
  Note over R2,R3: x = 1 still in flight
  A->>R1: get x
  R1-->>A: 1
  A->>R2: get x
  R2-->>A: 0
  Note over A: returns 1
  B->>R2: get x
  R2-->>B: 0
  B->>R3: get x
  R3-->>B: 0
  Note over B: starts later, returns 0
```

## Trade-offs

| Replication | Linearizable? | Why |
| --- | --- | --- |
| Single-leader | Potentially | Only with reads from a real leader or synchronous followers |
| Consensus (ZooKeeper, etcd) | Yes | Prevents split brain and stale replicas |
| Multi-leader | No | Concurrent writes on several nodes, async replication |
| Leaderless (Dynamo-style) | Probably not | LWW clocks, sloppy quorums, delay races; fixable only for reads and writes, at a cost |

| During a network partition | Requires linearizability | Does not require it |
| --- | --- | --- |
| Disconnected replicas | Wait or return errors (unavailable) | Keep serving, maybe stale |
| Typical setup | Single leader, consensus | Multi-leader, leaderless |

## In real systems

- Spanner and CockroachDB choose consistency over availability under partition (CP in CAP terms) and pay for it in
  write latency; Cassandra and DynamoDB default to staying available with weaker reads.
- The PACELC formulation extends CAP: even without a partition there is a latency vs consistency trade-off, which is
  the "linearizability is slow all the time" point.
- Languages expose the CPU-level version: Java's `volatile`, C++ `std::atomic` with sequential consistency, and
  explicit fences exist because ordinary memory is not linearizable across cores.

## Pitfalls and misconceptions

- **"Quorums give strong consistency."** Even strict quorums can return stale data under delay races.
- **"Pick two of C, A and P."** Partitions are not optional; the choice only arises during one.
- **Labelling every system CP or AP.** The definitions are narrow and often do not fit real systems.
- **"We gave up linearizability for fault tolerance."** Usually it is for latency, which linearizability costs all the
  time.

## Interview angle

Expect "is your quorum store linearizable?" and "explain CAP". Walk through which replication methods can be
linearizable, show the strict-quorum race, state CAP as "consistent or available when partitioned" while criticising
the pick-two framing, and mention the Attiya–Welch latency bound and CPU caches to show that the main cost is latency.

## Check yourself

<details><summary>Why can single-leader replication fail to be linearizable even when reads go to the leader?</summary>A node may wrongly believe it is still the leader and serve stale or conflicting data, and asynchronous failover can lose committed writes. Some databases also use snapshot isolation or have concurrency bugs.</details>

<details><summary>Restate the CAP theorem in a way that avoids the "pick two" trap.</summary>When a network partition occurs, a system must choose between linearizability and total availability; when there is no partition it can have both. Partitions are faults that happen whether you like it or not.</details>

<details><summary>Why do multi-core CPUs and many databases give up linearizability?</summary>For performance: caches and asynchronous replication are much faster, and linearizable operations have response times at least proportional to delay uncertainty, all the time, not just during faults.</details>

## Read in the book

pp. 332–339 (Implementing Linearizable Systems, Linearizability and quorums, The Cost of Linearizability, The CAP
theorem, Linearizability and network delays).
