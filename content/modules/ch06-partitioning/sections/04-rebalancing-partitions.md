## Big idea

[[rebalancing|Rebalancing]] moves partitions between nodes as load grows, data grows or machines fail. It should leave
load fair, keep the database online, and move as little data as possible. Hash mod N fails the last test. The working
strategies are a fixed number of partitions, [[dynamic-partitioning|dynamic partitioning]] by splitting and merging,
and a fixed number of partitions per node. Fully automatic rebalancing is convenient but can turn a slow node into a
cascading failure.

## Explanation

**Why rebalance, and the requirements.** Throughput grows (add CPUs), data grows (add disks and RAM), or a machine
fails (others take over). Each moves data and requests between nodes. Whatever the scheme, rebalancing should:

- leave load (data, reads, writes) shared fairly;
- keep the database accepting reads and writes meanwhile;
- move no more data than necessary, to be fast and spare network and disk I/O.

**How not to do it: hash mod N.** Assigning `hash(key) mod N` to node N looks easy, but when N changes almost every
key moves. A hash of 123456 lives on node 6 with 10 nodes, node 3 with 11 and node 0 with 12. That makes rebalancing
needlessly expensive, which is why partitions own ranges of hashes instead.

**Fixed number of partitions.** Create many more partitions than nodes (say 1,000 for 10 nodes, about 100 each). A new
node *steals* a few partitions from every existing node until the spread is fair again; removing a node reverses it.

- Only whole partitions move. The number of partitions and the key-to-partition mapping never change, only the
  partition-to-node assignment.
- Moving takes time, so the old assignment serves reads and writes until the transfer finishes.
- More powerful nodes can be given more partitions.
- Used by Riak, Elasticsearch, Couchbase and Voldemort.
- The count is set at the start and usually never changed (splitting is often not implemented), so it caps the number
  of nodes. Choose enough for growth, but every partition has overhead.
- Partition size grows with the dataset. Too large makes rebalancing and recovery expensive, too small adds overhead,
  and with a fixed count, "just right" is hard when the data size varies a lot.

**Dynamic partitioning.** With key ranges, fixed boundaries chosen wrongly could put all data in one partition, and
fixing them by hand is tedious. So HBase and RethinkDB split a partition in two when it exceeds a size (10 GB by default
in HBase), and merge it with a neighbour when it shrinks, much like a [[b-tree|B-tree]]'s top level. After a split, one
half can move to another node (HBase moves files through HDFS).

- The number of partitions adapts to the data: few when small (low overhead), many when large, each capped in size.
- Caveat: an empty database starts with one partition, so until the first split all writes hit one node. HBase and
  MongoDB allow [[pre-splitting|pre-splitting]] an empty database, which for key ranges requires knowing the key
  distribution in advance.
- It works for hash partitioning too: MongoDB since 2.4 splits dynamically with either scheme.

**Partitioning proportionally to nodes.** With dynamic partitioning, the partition *count* follows the data size; with
a fixed count, partition *size* follows the data size. Either way the count is independent of the node count. Cassandra
and Ketama instead fix the number of partitions *per node* (256 by default in Cassandra). Partitions grow with the data
while the cluster is unchanged, and shrink again when nodes are added; since more data usually means more nodes,
partition size stays fairly stable. A joining node picks that many existing partitions at random, splits them and takes
half of each. Random splits can be unfair individually but even out over many partitions (Cassandra 3.0 added an
algorithm that avoids unfair splits). Random boundaries require hash partitioning, and this is the closest match to the
original consistent hashing.

**Automatic or manual?** It is a spectrum. Couchbase, Riak and Voldemort *propose* an assignment automatically but wait
for an administrator to commit it.

- *Fully automatic* means less routine operational work, but rebalancing is expensive (rerouting requests, moving lots
  of data) and can overload the network or nodes and hurt other requests.
- *Combined with automatic failure detection* it can be dangerous: an overloaded node responds slowly, others decide it
  is dead and move load away from it, adding load to it, to themselves and to the network, possibly cascading.
- *A human in the loop* is slower but prevents operational surprises.

## Diagram

Fixed number of partitions: a new node takes a few partitions from each existing node; keys never change partition.

```mermaid
flowchart LR
  subgraph Before["Before: 3 nodes, 12 partitions"]
    A["Node 0: P0 P1 P2 P3"]
    B["Node 1: P4 P5 P6 P7"]
    C["Node 2: P8 P9 P10 P11"]
  end
  subgraph After["After: node 3 joins"]
    A2["Node 0: P0 P1 P2"]
    B2["Node 1: P4 P5 P6"]
    C2["Node 2: P8 P9 P10"]
    D2["Node 3: P3 P7 P11"]
  end
  A -->|"P3 moves"| D2
  B -->|"P7 moves"| D2
  C -->|"P11 moves"| D2
```

## Trade-offs

| Strategy | Partition count | Partition size | Watch out for | Used by (2017) |
| --- | --- | --- | --- | --- |
| hash mod N | = nodes | Varies | Almost all keys move when N changes | Nobody, ideally |
| Fixed number of partitions | Fixed at setup | Grows with data | Count caps cluster size; size hard to tune | Riak, Elasticsearch, Couchbase, Voldemort |
| Dynamic (split/merge) | Grows with data | Bounded | One partition at the start; pre-split | HBase, RethinkDB, MongoDB |
| Fixed per node | Grows with nodes | Fairly stable | Random splits can be unfair; needs hashing | Cassandra, Ketama |

## In real systems

- Elasticsearch fixes the number of primary shards when an index is created; changing it means a split, shrink or
  reindex.
- Kafka lets you add partitions to a topic but not remove them, and adding them changes which partition a keyed
  message goes to, the hash mod N problem in practice.
- Cassandra's `num_tokens` setting is the partitions-per-node knob; newer versions default to fewer tokens with a
  smarter allocation algorithm.

## Pitfalls and misconceptions

- **hash mod N with a changing N.** Nearly every key moves.
- **Too few fixed partitions.** You cannot grow past the partition count without a disruptive resharding.
- **Too many partitions.** Per-partition overhead adds up.
- **Forgetting the cold start of dynamic partitioning.** A new empty database funnels writes to one node until you
  pre-split.
- **Letting failure detection trigger automatic rebalancing.** A slow node can be pushed into a cascading failure.

## Interview angle

Explain why mod N is wrong with numbers (most keys move), then describe one strategy in depth, usually many fixed
partitions per node, including how a new node steals partitions and how reads and writes continue during the move.
Bonus: argue for a human approving rebalances to avoid cascades.

## Check yourself

<details><summary>Why is hash(key) mod N a bad way to assign keys to nodes?</summary>When the number of nodes N changes, the result of mod N changes for almost every key, so nearly all data has to move, making rebalancing very expensive.</details>

<details><summary>With a fixed number of partitions, what changes when a node joins?</summary>Only the assignment of partitions to nodes: the new node takes a few whole partitions from each existing node. The number of partitions and which partition each key belongs to stay the same, and the old assignment serves requests until the transfer completes.</details>

<details><summary>Why can automatic rebalancing combined with automatic failure detection be dangerous?</summary>A node that is merely overloaded and slow may be declared dead; moving its load elsewhere adds more work to it, the other nodes and the network, which can make things worse and cascade into a wider failure.</details>

## Read in the book

pp. 209–214 (Rebalancing Partitions, Strategies for Rebalancing, Operations: Automatic or Manual Rebalancing).
