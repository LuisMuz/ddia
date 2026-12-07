## Big idea

The goal is to spread data and load evenly; uneven partitioning is [[skew|skew]], and an overloaded partition is a
[[hot-spot|hot spot]]. [[key-range-partitioning|Key-range partitioning]] keeps keys sorted, so range scans are cheap,
but sequential keys pile onto one partition. [[hash-partitioning|Hash partitioning]] spreads keys evenly but loses
their order. Compound keys combine both, and truly hot keys still need help from the application.

## Explanation

**The goal: even load.** If every node takes a fair share, 10 nodes should handle 10 times the data and throughput of
one. If some partitions get more data or queries, the partitioning is [[skew|skewed]] and much less effective: in the
extreme, one busy node is the bottleneck while nine sit idle. A partition with disproportionate load is a
[[hot-spot|hot spot]]. Assigning records to random nodes would spread data evenly, but then a read cannot know where
an item lives and must ask every node. Assume a key-value model where records are always found by primary key; we can
do better.

**Partitioning by key range.** Give each partition a continuous range of keys, like the volumes of a printed
encyclopedia. If you know the boundaries you know which partition holds a key, and if you know which node holds that
partition you can ask it directly. Ranges need not be evenly spaced, because data is not evenly distributed (one
volume might cover A–B, another T–Z). Boundaries can be set by an administrator or chosen automatically (section 6.4).
Bigtable, HBase, RethinkDB and MongoDB before 2.4 work this way.

- *Strength:* within a partition, keys can stay sorted (as in [[sstable|SSTables]]), so range scans are easy and the
  key can act as a [[concatenated-index|concatenated index]], fetching related records in one query. A sensor
  database keyed by timestamp can fetch a whole month's readings in one scan.
- *Weakness:* some access patterns create hot spots. With timestamp keys, partitions are time ranges, and all of
  today's writes hit today's partition while the others sit idle.
- *Fix:* put something else first in the key, such as the sensor name followed by the timestamp. Writes spread across
  sensors, but reading many sensors over a time range now takes one range query per sensor.

**Partitioning by hash of key.** To avoid skew, many datastores apply a hash function to the key. A good hash turns
skewed input into a uniform output: similar strings get very different 32-bit values. It need not be cryptographic
(Cassandra and MongoDB use MD5, Voldemort uses Fowler–Noll–Vo). Beware language built-ins: Java's
`Object.hashCode()` and Ruby's `Object#hash` can give the same key different hashes in different processes. Each
partition then owns a *range of hashes*, and a key goes to the partition whose range contains its hash. Boundaries can
be evenly spaced or chosen pseudorandomly.

**About "consistent hashing".** [[consistent-hashing|Consistent hashing]] (Karger et al.) spreads load across
internet-wide caches such as CDNs, using random boundaries so no central control or consensus is needed. "Consistent"
here has nothing to do with replica or ACID consistency. It works poorly for databases and is rarely used as defined,
so database documentation that mentions it is often inaccurate. Saying *hash partitioning* avoids the confusion.

**The cost of hashing.** Adjacent keys scatter across all partitions, so their order is lost and range queries get
expensive. In MongoDB's hash-sharding mode a range query goes to every partition; Riak, Couchbase and Voldemort do not
support primary-key range queries at all.

**Compound keys: a compromise.** Cassandra hashes only the *first* column of a compound primary key to choose the
partition and uses the remaining columns as a concatenated index for sorting within its SSTables. You cannot scan a
range of the first column, but with a fixed first column you can scan a range of the others efficiently. This suits
one-to-many data: with key `(user_id, update_timestamp)` each user's updates sit together on one partition, sorted by
time, while different users spread across partitions.

**Skewed workloads and hot spots.** Hashing reduces hot spots but cannot remove them: if every request is for *one*
key, it goes to one partition. A celebrity with millions of followers can trigger such a storm of writes to one user ID
or post ID, and identical keys hash identically. In 2017 most systems could not compensate automatically, so the
application had to:

- *Split the hot key:* append (or prepend) a random two-digit number, spreading its writes over 100 keys on different
  partitions.
- *Pay on reads:* every read must now fetch all 100 keys and combine them.
- *Track which keys are split:* do it only for the few hot keys; for ordinary keys it is pure overhead.

## Diagram

Key range keeps neighbours together; hashing scatters them evenly.

```mermaid
flowchart LR
  subgraph KR["Key range"]
    K1["P1: keys a–f"]
    K2["P2: keys g–p"]
    K3["P3: keys q–z"]
  end
  subgraph HP["Hash of key"]
    H1["P1: hashes 0–33%"]
    H2["P2: hashes 33–66%"]
    H3["P3: hashes 66–100%"]
  end
  T["2026-12-07 sensor writes"] -->|"all land in one range"| K2
  T -->|"spread by hash"| H1
  T -->|"spread by hash"| H2
  T -->|"spread by hash"| H3
```

## Trade-offs

| Scheme | Range queries | Load distribution | Example systems (2017) |
| --- | --- | --- | --- |
| Key range | Efficient | Hot spots on sequential keys | Bigtable, HBase, RethinkDB |
| Hash of key | Scatter to all partitions, or unsupported | Even, except for single hot keys | Riak, Couchbase, Voldemort, MongoDB (hashed) |
| Compound key (hash first column, sort the rest) | Efficient within one first-column value | Even across first-column values | Cassandra |
| Random suffix on hot keys | Reads must combine all split keys | Even for the split key | Application-level |

## In real systems

- Cassandra's partition key plus clustering columns is the compound-key pattern; DynamoDB's partition key plus sort
  key is the same idea.
- Time-series databases often use a series ID plus time as the key, or bucket by time and add a shard number, to
  avoid the "everything writes to today" hot spot.
- DynamoDB documentation recommends "write sharding" (adding a random or calculated suffix to hot partition keys),
  the book's hot-key technique.

## Pitfalls and misconceptions

- **Timestamps as the leading key.** Every write goes to the newest partition.
- **Using a language's default object hash.** It may differ between processes, so nodes disagree about placement.
- **"Hashing removes all hot spots."** One extremely popular key still lands on one partition.
- **Calling hash partitioning "consistent hashing".** The term means something else and is used inaccurately.
- **Salting every key.** Only hot keys justify the read overhead and bookkeeping.

## Interview angle

Given a schema and access pattern, pick the partition key and justify it: range scans favour key range, even write load
favours hashing, and a compound key often gets both. Then ask "what is the hottest key?" and describe splitting it with
a random suffix and paying for it on reads.

## Check yourself

<details><summary>Why can key-range partitioning by timestamp create a hot spot, and how do you avoid it?</summary>New writes all have current timestamps, so they all land in the partition holding the latest range while the others are idle. Put another component first, such as the sensor or user ID, so writes spread out; time-range reads then need one query per prefix.</details>

<details><summary>What does Cassandra's compound primary key give you?</summary>Only the first column is hashed to choose the partition, and the rest sort the rows within it. Load spreads across partitions by the first column, while range scans over the other columns are efficient for a fixed first column, for example all updates by one user in a time window.</details>

<details><summary>How can an application relieve a single very hot key, and what does it cost?</summary>Add a random number (say two digits) to the key so its writes spread over 100 keys on different partitions. Every read must then fetch and combine all 100 keys, and the application must track which keys are split.</details>

## Read in the book

pp. 201–206 (Partitioning of Key-Value Data, Partitioning by Key Range, Partitioning by Hash of Key, Skewed Workloads
and Relieving Hot Spots).
