## Big idea

Ordering keeps recurring because it preserves *causality*: cause before effect, question before answer. Causality is a
[[partial-order|partial order]], since concurrent operations are incomparable, while linearizability imposes a
[[total-order|total order]]. Linearizability implies [[causal-consistency|causal consistency]], but causal consistency
is the strongest model that stays fast and available under [[network-partition|network faults]]. Sequence numbers make ordering cheap, and
[[lamport-timestamp|Lamport timestamps]] give a total order consistent with causality. But a total order is not enough
for decisions such as a unique username: you must also know when the order is *final*.

## Explanation

**Ordering everywhere.** A linearizable register executes operations in a well-defined order. The theme recurs
throughout the book: a single leader's main job is to order writes in the replication log (without one, concurrent
writes conflict); [[serializability|serializability]] makes transactions behave as if executed in some sequential order; timestamps and
clocks try to impose order on a disorderly world. Ordering, linearizability and consensus turn out to be deeply
connected, and the theory clarifies what systems can and cannot do.

**Ordering and causality.** Causality has appeared many times:

- *[[consistent-prefix-reads|Consistent prefix reads]]:* seeing an answer before its question violates cause and effect; the answer is causally
  dependent on the question.
- *Multi-leader overtaking:* an update can arrive before the row it updates was created.
- *[[happens-before|Happens-before]]:* A before B, B before A, or concurrent. If A happened before B, B may have known
  about, built on or depended on A; concurrent operations have no causal link.
- *[[snapshot-isolation|Snapshot isolation]]:* a "consistent" snapshot is consistent with causality. If it contains the answer it contains
  the question; [[read-skew|read skew]] means reading a state that violates causality.
- *[[write-skew|Write skew]]:* going off call depended causally on observing who was on call; SSI detects write skew by tracking
  such dependencies.
- *Alice and Bob:* Alice's exclamation depended on the score being announced, so Bob should see it too; the image
  resizer race is the same pattern.

Causality orders events: cause before effect, send before receive. Chains of operations, each reading something and
writing in response, define the system's *causal order*. A system that obeys it is
[[causal-consistency|causally consistent]]; snapshot isolation is, because if you see some data you also see everything
that causally precedes it.

**The causal order is not a total order.** In a [[total-order|total order]] any two elements can be compared, like
natural numbers (13 > 5). Sets are only [[partial-order|partially ordered]]: {a, b} and {b, c} are incomparable,
since neither contains the other. The consistency models differ the same way:

- **Linearizability:** a total order of operations, one timeline; for any two operations you can say which came
  first. There is no concurrency in a linearizable store: every request is handled atomically at a single point.
- **Causality:** operations are ordered if causally related and incomparable if concurrent, so causality is a
  partial order. Concurrency means the timeline branches and merges.

Git histories look like this: mostly a straight line of commits, with branches when people work concurrently and
merges when their commits are combined.

**Linearizability is stronger than causal consistency.** Linearizability *implies* causality: a linearizable system
preserves it automatically, even across several channels (the storage and the queue), without passing timestamps
around. That makes it simple and appealing, but it hurts performance and availability, especially with large network
delays, which is why some systems abandon it and become hard to use. Linearizability is not the only way to preserve
causality, though. Causal consistency is the strongest model that does not slow down because of network delays and
stays available during network failures (CAP does not apply). Many systems that seem to need linearizability really
need only causal consistency. Research databases that preserve causality with the performance of [[eventual-consistency|eventually consistent]] ones
were promising in 2017 but not yet in production.

**Capturing causal dependencies.** To preserve causality, a replica processing an operation must first have
processed everything that happened before it; if something is missing, the later operation waits. Concurrent operations
can be applied in any order. Determining dependencies means tracking what each node *knew* (did the CEO know about X
when deciding Y?). The techniques generalise those for detecting concurrent writes to one key: causal consistency
tracks dependencies across the whole database, for example with generalised [[version-vector|version vectors]]. The
database must know which version of the data the application read, which is why a write carries the version number
from the prior read, and why SSI checks at commit whether the data a transaction read is still current.

**Sequence number ordering.** Tracking every dependency can be impractical: clients read lots of data before writing,
and it is unclear which reads a write depends on. Instead, order events with sequence numbers or timestamps from a
[[logical-clock|logical clock]] (counters, not quartz). They are compact and totally ordered. We can generate them in a
total order *consistent with causality*: if A happened before B, A gets the lower number; concurrent operations are
ordered arbitrarily. (A total order inconsistent with causality is easy, for example comparing random UUIDs, but tells
you nothing.) In [[leader-based-replication|single-leader replication]], the leader simply increments a counter per operation in the replication
log, and a follower applying the log in order is always causally consistent, even if it lags.

**Noncausal sequence number generators.** Without a single leader (multi-leader, leaderless, or partitioned
databases), common approaches are:

- each node generates its own numbers (one odd, one even; or node ID bits in the number);
- attach a high-resolution time-of-day timestamp (what [[last-write-wins|last write wins]] uses);
- preallocate blocks (node A takes 1–1,000, node B 1,001–2,000).

All are faster and more scalable than one leader's counter and give unique, roughly increasing numbers, but none is
consistent with causality: nodes run at different rates, so odd and even counters drift apart; physical clocks skew;
and a causally later operation can draw a number from a lower block. (Spanner's commit-wait does make physical
timestamps causal, but most clocks cannot report their uncertainty.)

**[[lamport-timestamp|Lamport timestamps]].** Proposed by Leslie Lamport in 1978, in one of the most-cited papers in
distributed systems. Each node has a unique ID and a counter; a timestamp is the pair (counter, node ID). Compare by
counter, then by node ID, which gives a total order unrelated to physical time. The key idea: every node and client
tracks the maximum counter it has seen and sends it with every request; a node that receives a larger maximum
immediately advances its own counter to it. For example, client A gets counter 5 from node 2 and sends it to node 1,
whose counter was 1; node 1 jumps to 5, and its next operation gets 6. Every causal dependency therefore yields a
larger timestamp.

Lamport timestamps differ from version vectors: version vectors can tell whether two operations are concurrent or
causally dependent, while Lamport timestamps always impose a total order, so you cannot tell from them. Their
advantage is compactness.

**Timestamp ordering is not sufficient.** For a unique username, a total order seems enough: if two accounts claim
the same name, the lower timestamp wins. That works *after the fact*, once all operations are collected. But a node
receiving a request must decide *now*, without knowing whether another node is concurrently claiming the same name
with a lower timestamp. To be sure, it would have to ask every other node, and if any is down or unreachable the
system halts: not fault-tolerant. The total order only emerges once you have all operations; unknown ones might slot in
earlier. To enforce uniqueness you need to know when the order is *finalised*, that nobody can insert a claim ahead of
yours. That idea is total order broadcast (section 9.5).

## Diagram

Lamport timestamps: carrying the maximum counter forces node 1 past 5, so the causally later write gets a larger
timestamp.

```mermaid
sequenceDiagram
  participant N1 as Node 1 (counter 1)
  participant A as Client A
  participant N2 as Node 2 (counter 4)
  A->>N2: write, max seen = 0
  N2-->>A: ok, timestamp (5, node 2)
  A->>N1: write, max seen = 5
  Note over N1: counter jumps from 1 to 5
  N1-->>A: ok, timestamp (6, node 1)
```

## Trade-offs

| Ordering method | Total order? | Consistent with causality? | Can detect concurrency? | Notes |
| --- | --- | --- | --- | --- |
| Single-leader counter | Yes | Yes | No | Leader is a bottleneck and needs failover |
| Odd/even or node-ID bits | Yes | No | No | Scalable; counters drift apart |
| Physical timestamps | Roughly | No (clock skew) | No | Used by last write wins |
| Preallocated blocks | Yes | No | No | Scalable; blocks break causality |
| Lamport timestamps | Yes | Yes | No | Compact; order known only after collecting everything |
| Version vectors | No (partial) | Yes | Yes | Larger metadata |

## In real systems

- Hybrid logical clocks (in CockroachDB, YugabyteDB and MongoDB's cluster time) combine a physical timestamp with a
  Lamport-style counter, staying close to [[time-of-day-clock|wall-clock time]] while respecting causality.
- MongoDB's causally consistent sessions pass an operation time and cluster time with each request, the "carry the
  maximum you have seen" idea from Lamport timestamps.
- Twitter's Snowflake IDs (timestamp, machine ID, sequence) are roughly time-ordered but, as the book notes, not
  guaranteed to respect causality.

## Pitfalls and misconceptions

- **"Causality and total order are the same thing."** Causality is partial; concurrent operations are incomparable.
- **Assuming you need linearizability when causal consistency suffices.** Causal consistency stays available under
  partitions.
- **Using unique IDs as causal ordering.** Random UUIDs and preallocated blocks give uniqueness, not causality.
- **Expecting Lamport timestamps to detect concurrency.** They totally order everything; use version vectors to
  detect concurrency.
- **Deciding uniqueness from timestamps alone.** You cannot know whether a lower timestamp is still on its way.

## Interview angle

Explain why causality is a partial order and linearizability a total one, why linearizability implies causality but
causal consistency is cheaper and partition-tolerant, and how Lamport timestamps work (pass the maximum counter). The
classic follow-up: "why can't Lamport timestamps enforce unique usernames?", because the order is only known after
collecting every operation, which leads to total order broadcast.

## Check yourself

<details><summary>Why is causality a partial order rather than a total order?</summary>Causally related operations are ordered (one happened before the other), but concurrent operations are incomparable: neither happened before the other, so there is no single line that orders every pair.</details>

<details><summary>What makes Lamport timestamps consistent with causality, unlike odd/even counters?</summary>Every node and client carries the maximum counter value it has seen and sends it with each request; receivers advance their counters to that maximum, so any operation that depends on another gets a larger timestamp.</details>

<details><summary>Why can't a node enforce a unique username using Lamport timestamps alone?</summary>It must decide immediately, but another node may concurrently be claiming the same name with a lower timestamp that it has not heard about yet. Knowing for sure would require contacting every node, which halts if any is unreachable.</details>

## Read in the book

pp. 339–348 (Ordering Guarantees, Ordering and Causality, Sequence Number Ordering, Lamport timestamps, Timestamp
ordering is not sufficient).
