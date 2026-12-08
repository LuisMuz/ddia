## Big idea

[[leaderless-replication|Leaderless (Dynamo-style) replication]] drops the leader: clients send each write to
several replicas and read from several in parallel. With *n* replicas, a write needs *w* acknowledgements and a read
asks *r* nodes. If *w* + *r* > *n*, the two sets overlap, so a read should see the latest write: a
[[quorum|quorum]]. Missed writes are repaired by [[read-repair|read repair]] and [[anti-entropy|anti-entropy]], and
[[sloppy-quorum|sloppy quorums]] with [[hinted-handoff|hinted handoff]] buy extra write availability. Quorums are
not a hard guarantee: edge cases still return stale data.

## Explanation

**No leader.** In single- and multi-leader systems a leader decides the order of writes, and followers apply them in
that order. Some systems let *any* replica accept writes directly. The idea is old, faded during the relational era,
and returned with Amazon's in-house Dynamo. Riak, Cassandra and Voldemort copied it, hence "Dynamo-style". (Amazon's
DynamoDB product is different: in 2017 it used single-leader replication.) Either the client sends writes to several
replicas, or a *coordinator* node does so for it, but the coordinator does not order writes. That difference has big
consequences.

**Writing while a node is down.** With three replicas and one rebooting, a leader-based system might need a failover.
A leaderless one has no failover: the client sends the write to all three, two accept it, and with two
acknowledgements required the write counts as successful. When the third node returns it lacks that write, so reads
from it would be stale. That is why reads also go to *several* nodes in parallel, and version numbers decide which
answer is newest (section 5.5).

**Catching up.** Two mechanisms copy missed writes:

- **[[read-repair|Read repair]]:** a client reading from several nodes notices a stale answer (version 6 from one
  replica, version 7 from two others) and writes the newer value back to the stale replica. This works well for values
  that are read often.
- **[[anti-entropy|Anti-entropy]]:** a background process compares replicas and copies missing data. Unlike a
  replication log, it copies in no particular order and may take a long time.

Not every system has both (Voldemort had no anti-entropy). With read repair alone, rarely read values may be missing on
some replicas, so their durability is lower.

**Quorums.** If every successful write is on at least two of three replicas, at most one replica is stale, so reading
two guarantees at least one fresh answer. In general, with *n* replicas, writes wait for *w* confirmations and reads
for *r* responses. If *w* + *r* > *n*, at least one of the nodes read must hold the latest successful write. These are
[[quorum|quorum]] reads and writes (strict quorums): *r* and *w* are the minimum votes for a valid read or write.

- The parameters are usually configurable. A common choice is an odd *n* (3 or 5) with *w* = *r* = (*n* + 1) / 2,
  rounded up.
- A read-heavy workload might pick *w* = *n*, *r* = 1: fast reads, but one failed node blocks all writes.
- A cluster can have more than *n* nodes; each value lives on *n* of them, which allows partitioning (Chapter 6).
- If *w* < *n*, writes survive an unavailable node; if *r* < *n*, reads do. With *n* = 3, *w* = *r* = 2, one node may
  be down; with *n* = 5, *w* = *r* = 3, two may.
- Requests go to all *n* replicas; *w* and *r* only say how many responses to wait for.
- If fewer than *w* or *r* nodes respond, the operation fails. Why a node did not respond (crash, full disk, network)
  does not matter.

**Limitations of quorum consistency.** Quorums need not be majorities; the read set and the write set only have to
overlap. You can also choose *w* + *r* ≤ *n*: reads and writes still go to *n* nodes but need fewer replies, so
stale reads are likelier, in exchange for lower latency and higher availability during network trouble. Even with
*w* + *r* > *n*, stale values can appear:

- With a sloppy quorum (below), the *w* writes and *r* reads may land on different nodes, so there is no overlap.
- Concurrent writes have no clear order. The only safe answer is to merge them; picking a winner by timestamp (last
  write wins) loses writes to [[clock-drift|clock skew]].
- A write concurrent with a read may be on only some replicas, so the read may return either value.
- A write that succeeded on fewer than *w* replicas is reported as failed but not rolled back where it did succeed, so
  later reads may or may not see it.
- If a node with the new value fails and is restored from a replica with an old value, the new value may end up on
  fewer than *w* nodes.
- Even when everything works, unlucky timing can return stale data (Chapter 9, [[linearizability|linearizability]] and quorums).

So Dynamo-style databases suit workloads that tolerate eventual consistency. *w* and *r* tune the *probability* of
stale reads; they are not guarantees. Typically you do not get read-your-writes, monotonic reads or consistent prefix
reads either. Stronger guarantees need transactions or consensus (Chapters 7 and 9).

**Monitoring staleness.** Even if the application tolerates stale reads, you need to know whether replication is
healthy. With a leader, lag is easy to measure: subtract a follower's log position from the leader's. Leaderless
systems apply writes in no fixed order, which makes this hard, and with read repair only, a rarely read value can be
arbitrarily old. Research can predict the share of stale reads from *n*, *w* and *r*, but it was not common practice.
"Eventual" should be measurable.

**Sloppy quorums and hinted handoff.** Quorums tolerate failed and slow nodes without failover, because requests
return after *w* or *r* replies. That makes leaderless databases attractive for high availability, low latency and
occasional stale reads. But a network problem can cut a client off from the nodes it needs, even though they are alive
for other clients. In a large cluster the client may still reach *other* nodes. Should it return errors, or write to
reachable nodes that are not among the value's *n* "home" nodes? The latter is a [[sloppy-quorum|sloppy quorum]]:
*w* and *r* still count, but may include stand-in nodes, like sleeping on a neighbour's couch when locked out. When the
network heals, the stand-ins forward those writes to the home nodes: [[hinted-handoff|hinted handoff]] (the neighbour
sends you home). Sloppy quorums raise write availability, but even with *w* + *r* > *n* a read may miss the latest
value until handoff completes. A sloppy quorum is really an assurance of *durability* (stored on *w* nodes somewhere),
not a quorum in the traditional sense. In 2017 Riak enabled it by default; Cassandra and Voldemort did not.

**Multiple datacenters.** Leaderless replication tolerates concurrent writes, network interruptions and latency spikes,
so it fits multi-datacenter setups too. Cassandra and Voldemort count replicas across all datacenters in *n* (you
configure how many per datacenter), send each write to all of them, but usually wait only for a quorum in the local
datacenter; remote writes are often asynchronous. Riak keeps clients and *n* within one datacenter and replicates
between clusters asynchronously in the background, much like multi-leader replication.

## Diagram

A quorum write and read with *n* = 3, *w* = 2, *r* = 2, and read repair of a replica that missed the write.

```mermaid
sequenceDiagram
  participant C1 as Writer
  participant R1 as Replica 1
  participant R2 as Replica 2
  participant R3 as Replica 3 (was down)
  participant C2 as Reader
  C1->>R1: set x = 7
  C1->>R2: set x = 7
  C1--xR3: set x = 7 (missed)
  R1-->>C1: ok
  R2-->>C1: ok
  C2->>R2: get x
  C2->>R3: get x
  R2-->>C2: x = 7 (version 7)
  R3-->>C2: x = 6 (version 6, stale)
  C2->>R3: read repair: x = 7
```

## Trade-offs

| Setting | Effect | Risk |
| --- | --- | --- |
| *w* + *r* > *n* (e.g. 3/2/2) | Read and write sets overlap; reads usually fresh | Still stale in edge cases; needs *w*, *r* nodes reachable |
| *w* + *r* ≤ *n* | Lower latency, higher availability | Stale reads more likely |
| *w* = *n*, *r* = 1 | Very fast reads | One failed node blocks all writes |
| Read repair only | No background work | Rarely read values stay stale; lower durability |
| Anti-entropy | Repairs everything eventually | Unordered, can be slow |
| Sloppy quorum + hinted handoff | Writes accepted during partitions | No overlap guarantee until handoff completes |

## In real systems

- Cassandra exposes the quorum choice per query as a consistency level (`ONE`, `QUORUM`, `LOCAL_QUORUM`, `ALL`), and
  its repair tool is the anti-entropy process.
- `LOCAL_QUORUM` is the multi-datacenter pattern from the book: wait for a quorum in your own datacenter and replicate
  to others asynchronously.
- Merkle trees are the usual way anti-entropy finds differing ranges without comparing every value.

## Pitfalls and misconceptions

- **"w + r > n guarantees the latest value."** Sloppy quorums, concurrent writes, [[partial-failure|partial failures]] and restores all
  break it.
- **"A failed write did not happen."** It may have succeeded on some replicas and appear in later reads.
- **"Quorums must be majorities."** Any overlapping read and write sets work; majorities are just a common choice.
- **Read repair as the only repair.** Cold data can stay stale indefinitely.
- **Confusing Dynamo with DynamoDB.** The book notes they have different architectures.

## Interview angle

Expect to compute quorums: "with *n* = 5, what *w* and *r* tolerate two failures and still overlap?" (3 and 3). Then
show you know why quorums are not strong consistency (sloppy quorums, concurrent writes, failed-but-not-rolled-back
writes), how replicas converge (read repair, anti-entropy, hinted handoff), and how Cassandra's consistency levels map
to *w* and *r*.

## Check yourself

<details><summary>Why does w + r > n make reads likely to see the latest write?</summary>The w nodes that acknowledged the write and the r nodes queried by the read must share at least one node, so at least one response comes from a replica holding the latest successful write. Version numbers identify it.</details>

<details><summary>How do read repair and anti-entropy differ?</summary>Read repair fixes stale replicas when a client happens to read the value from several nodes, so it only helps values that are read. Anti-entropy is a background process that compares replicas and copies missing data in no particular order, covering rarely read values too.</details>

<details><summary>What is a sloppy quorum, and what does it give up?</summary>When the home nodes for a value are unreachable, writes (and reads) are accepted by other reachable nodes, which later forward the writes home (hinted handoff). It increases write availability but loses the guaranteed overlap, so a read may miss the latest value until handoff completes.</details>

## Read in the book

pp. 177–184 (Leaderless Replication, Writing to the Database When a Node Is Down, Limitations of Quorum
Consistency, Sloppy Quorums and Hinted Handoff).
