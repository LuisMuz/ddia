## Big idea

When writes can land on different replicas in different orders, the database must tell whether one write
[[happens-before|happened before]] another or whether they were [[concurrency|concurrent]]. Overwriting is fine
for the first; the second is a conflict. Last write wins forces an order and silently drops writes. Version numbers,
and per-replica [[version-vector|version vectors]], detect concurrency without losing data, at the cost of
[[siblings]] that the application must merge, using [[tombstone|tombstones]] to remember deletions.

## Explanation

**Concurrent writes are unavoidable.** Dynamo-style databases let several clients write the same key at once, so
conflicts occur even with strict quorums, and also during read repair or hinted handoff. Network delays and partial
failures deliver writes in different orders: node 1 gets A but never B, node 2 gets A then B, node 3 gets B then A. If
each node simply overwrote the key on every write, they would disagree forever. To be eventually consistent, replicas
must *converge*, and most implementations handle this poorly, so to avoid losing data you need to know how your
database resolves conflicts.

**Last write wins.** Store only the most "recent" value and discard older ones. If "recent" is unambiguous and every
write reaches every replica, they converge. But neither client in the example knew about the other, so neither write
happened first: they are *concurrent*, and their order is undefined. [[last-write-wins|LWW]] imposes an arbitrary
order anyway, usually with timestamps. It was the only resolution method in Cassandra and an option in Riak. It
converges at the cost of durability: of several concurrent writes, all acknowledged to their clients, only one
survives. It can even drop writes that were *not* concurrent, because of [[clock-drift|clock skew]] (Chapter 8). It is acceptable
where losing writes is fine, such as caches. Otherwise, the only safe way to use LWW is to write each key once and
treat it as immutable, for example Cassandra's recommended practice of a UUID key per write.

**What "concurrent" means.** Operation A [[happens-before|happens before]] B if B knows about A, depends on it or
builds on it. B incrementing a value A inserted happened after A; B is *causally dependent* on A. Two clients writing
the same key, each unaware of the other, are concurrent. So there are three cases: A before B, B before A, or
concurrent (neither knows about the other). If one happened before the other, the later write may overwrite the
earlier; if they are concurrent, there is a conflict to resolve. Concurrency is not about overlapping in physical time,
which clocks cannot even measure reliably. Two operations far apart in time can still be concurrent if a slow or broken
network kept each from learning about the other. (People compare this with relativity: events too far apart for light
to travel between them cannot affect each other.)

**Capturing happens-before on one replica.** Two clients edit a shopping cart, starting empty:

1. Client 1 adds milk. The server stores it as version 1 and returns the value and version.
2. Client 2, unaware of the milk, adds eggs. The server makes version 2 and keeps *both* values, [milk] and [eggs],
   returning them.
3. Client 1 sends [milk, flour] based on version 1. The server sees it replaces [milk] (version 1) but is concurrent
   with [eggs], so version 3 = [milk, flour] replaces version 1, and [eggs] stays.
4. Client 2 merges what it saw ([milk], [eggs]), adds ham, and sends [eggs, milk, ham] based on version 2. That
   replaces [eggs] but is concurrent with [milk, flour], so version 4 is stored alongside version 3.
5. Client 1 merges [milk, flour] and [eggs], adds bacon, and sends it based on version 3. It replaces version 3 but is
   concurrent with version 4, so two values remain.

The clients are never fully up to date, yet old versions are eventually overwritten and no write is lost. The server
only compares version numbers and never interprets the values, so they can be any data structure. The algorithm:

- The server keeps a version number per key, increments it on every write, and stores it with the value.
- A read returns every value not yet overwritten plus the latest version. Clients must read before writing.
- A write carries the version from the prior read and must merge all the values that read returned. (The write's
  response can act like a read, so writes can be chained.)
- The server overwrites all values at or below that version (they were merged into the new value) and keeps values
  with higher versions (they are concurrent with this write).

A write with no version is concurrent with everything, so it overwrites nothing and simply becomes one more value.

**Merging siblings.** No data is dropped silently, but clients must clean up concurrent values, which Riak calls
[[siblings]]. Merging them is the same problem as multi-leader conflict resolution. Picking one by version or
timestamp is LWW again and loses data, so applications often need smarter logic. For a cart, taking the union works:
[milk, flour, eggs, bacon] and [eggs, milk, ham] merge to [milk, flour, eggs, bacon, ham]. But if users can *remove*
items, a union brings removed items back. Instead of deleting an item outright, the system leaves a deletion marker
with a version, a [[tombstone|tombstone]] (as in log compaction), so the merge knows it was removed. Because merging by
hand is error-prone, CRDTs can do it automatically, including deletions (Riak's data types).

**Version vectors.** With several replicas accepting writes and no leader, a single version number is not enough.
Each replica keeps its *own* version number per key, increments it on writes it processes, and tracks the numbers it
has seen from the other replicas. The set of version numbers from all replicas is a
[[version-vector|version vector]]. Riak 2.0 uses a refinement, the dotted version vector. As in the cart example,
replicas send the version vector to clients on reads, and clients send it back on writes (Riak calls the encoded string
a *causal context*). It lets the database tell overwrites from concurrent writes and makes it safe to read from one
replica and write to another. That may create siblings, but nothing is lost if they are merged correctly. Version
vectors are sometimes called vector clocks, but the two differ subtly; for comparing replica states, version vectors
are the right structure.

**Chapter summary.** Replication serves high availability, disconnected operation, lower latency and read
scalability. The goal is simple, but it means thinking hard about concurrency and faults (and that is before silent
corruption from software bugs).

- **Single-leader:** all writes go to one leader that streams changes to followers; follower reads may be stale.
  Popular because it is easy to understand and has no conflicts.
- **Multi-leader:** any of several leaders accepts writes and they stream changes to each other.
- **Leaderless:** clients write to and read from several nodes in parallel, detecting and fixing stale replicas.

Multi-leader and leaderless setups are more robust to faulty nodes, network interruptions and latency spikes, but are
harder to reason about and give only weak consistency. Synchronous vs asynchronous replication changes behaviour under
faults profoundly: promoting an asynchronous follower can lose committed data. Read-after-write, monotonic reads and
consistent prefix reads describe how applications should behave under lag. Concurrent writes in multi-leader and
leaderless systems cause conflicts, detected with happens-before tracking and resolved by merging.

## Diagram

The shopping cart example: arrows show which write each later write was based on. The final two values are
concurrent siblings.

```mermaid
flowchart LR
  V1["v1: milk (client 1)"] --> V3["v3: milk, flour (client 1)"]
  V2["v2: eggs (client 2)"] --> V4["v4: eggs, milk, ham (client 2)"]
  V1 --> V4
  V2 --> V5["v5: milk, flour, eggs, bacon (client 1)"]
  V3 --> V5
  V4 -.-|concurrent siblings| V5
```

## Trade-offs

| Approach | Converges? | Loses data? | Cost |
| --- | --- | --- | --- |
| Overwrite on arrival | No: replicas disagree forever | Yes | None, but broken |
| Last write wins (timestamps) | Yes | Yes: concurrent and even skew-ordered writes | Simple; acceptable for caches or write-once keys |
| Version numbers (one replica) | Yes | No | Clients read before writing and merge siblings |
| Version vectors (many replicas) | Yes | No | Larger metadata; siblings to merge |
| CRDT data types | Yes | No (merges are automatic) | Limited to supported data types |

## In real systems

- Cassandra still resolves conflicts per cell by timestamp (LWW), which is why time-ordered or UUID keys and immutable
  writes are common patterns there.
- Amazon DynamoDB's multi-region global tables reconcile concurrent updates with last writer wins, a reminder to
  check which writes your database may drop.
- Git's commit graph is a happens-before graph: a merge commit is exactly a client merging siblings.

## Pitfalls and misconceptions

- **"Concurrent means at the same moment."** It means neither operation knew about the other, however far apart in
  time.
- **Treating LWW as harmless.** Acknowledged writes disappear silently, and clock skew can drop non-concurrent ones.
- **Deleting items before merging siblings.** Without tombstones, unions resurrect removed items.
- **Writing without the version from a prior read.** The write is concurrent with everything and overwrites nothing.
- **Equating version vectors with vector clocks.** Related, but version vectors are the structure for comparing
  replica states.

## Interview angle

"Two users update the same key in a leaderless store. What happens?" Explain happens-before vs concurrent, why LWW
loses data, and how version numbers or version vectors keep siblings for the application (or a CRDT) to merge, with
tombstones for deletes. Walking through the shopping cart example, or noting that a key written once with a UUID
avoids conflicts entirely, shows real understanding.

## Check yourself

<details><summary>When are two operations concurrent?</summary>When neither happens before the other, that is, neither knows about, depends on or builds on the other, regardless of when they physically happened.</details>

<details><summary>In the version-number algorithm, what does the server do when it receives a write with version 3?</summary>It overwrites all values with version 3 or lower (the client has merged them into the new value), keeps values with higher versions as concurrent siblings, and stores the new value with a new, incremented version number.</details>

<details><summary>Why do sibling merges need tombstones?</summary>If an item is removed in one sibling but not the other, a union of the siblings would bring it back. A tombstone records the removal with a version, so the merge knows the item was deleted.</details>

## Read in the book

pp. 184–193 (Detecting Concurrent Writes, and the chapter summary).
