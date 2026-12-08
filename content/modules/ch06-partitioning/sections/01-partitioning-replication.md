## Big idea

Replication copies the same data to several nodes; [[partitioning|partitioning]] (sharding) splits a dataset that is
too big, or too busy, for one node into pieces, each record belonging to exactly one partition. Partitions are
spread across a shared-nothing cluster so data and query load scale with the number of nodes. In practice the two are
combined: every partition is replicated, and each node leads some partitions and follows others.

## Explanation

**Why partition?** Replication alone cannot help when the dataset no longer fits on one machine or one machine cannot
handle the write throughput: every replica still holds everything. Partitioning breaks the database into smaller
databases. Each record (row, document) belongs to exactly one partition, and each partition behaves like a small
database of its own, though some operations may touch several partitions at once.

**Many names, one idea.** The same concept is called a *shard* (MongoDB, Elasticsearch, SolrCloud), a *region*
(HBase), a *tablet* (Bigtable), a *vnode* (Cassandra, Riak) or a *vBucket* (Couchbase). "Partition" is the most
established word. It has nothing to do with a *network* partition, which is a fault (Chapter 8).

**What it buys.** Partitions live on different nodes of a [[shared-nothing-architecture|shared-nothing]] cluster, so a
large dataset spreads over many disks and query load over many processors. A query that touches one partition runs
independently on that partition's node, so throughput grows by adding nodes. Large queries can also be parallelised
across nodes, but that is much harder. Teradata and Tandem NonStop SQL pioneered partitioned databases in the 1980s;
NoSQL databases and Hadoop-based warehouses rediscovered them. The fundamentals apply to both transactional and
analytic systems, even though each is tuned differently.

**Chapter map.** First, how to split a dataset (key range or hash) and how secondary indexes interact with
partitioning; then rebalancing when nodes come and go; finally, how requests find the right partition.

**Partitioning plus replication.** Each record is in exactly one partition, but that partition is stored on several
nodes for fault tolerance, and a node usually stores several partitions. With [[leader-based-replication|leader-based replication]], each
partition's leader sits on one node and its followers on others, so a node is leader for some partitions and follower
for others. Everything in Chapter 5 applies to replicating partitions, and the choice of partitioning scheme is mostly
independent of the replication scheme, so the rest of the chapter ignores replication.

## Diagram

Four partitions, each with a leader and two followers, spread over four nodes: every node leads one partition and
follows two others.

```mermaid
flowchart LR
  subgraph N1["Node 1"]
    A1["P1 leader"]
    A2["P3 follower"]
    A3["P4 follower"]
  end
  subgraph N2["Node 2"]
    B1["P2 leader"]
    B2["P1 follower"]
    B3["P4 follower"]
  end
  subgraph N3["Node 3"]
    C1["P3 leader"]
    C2["P1 follower"]
    C3["P2 follower"]
  end
  subgraph N4["Node 4"]
    D1["P4 leader"]
    D2["P2 follower"]
    D3["P3 follower"]
  end
```

## Trade-offs

| | Replication | Partitioning |
| --- | --- | --- |
| What each node holds | A full copy | One slice (plus replicas of other slices) |
| Scales | Reads, availability | Data volume, reads and writes |
| Main difficulty | Keeping copies consistent | Spreading load evenly, cross-partition queries |
| Usually used | Together: every partition is replicated | Together: every partition is replicated |

## In real systems

- Managed "distributed SQL" databases (CockroachDB, YugabyteDB, Spanner) split tables into ranges or tablets and run a
  separate replication group for each, exactly the leader-per-partition layout above.
- Kafka topics are partitioned logs; each partition has a leader broker and follower replicas.

## Pitfalls and misconceptions

- **Confusing partitioning with network partitions.** One is a design choice for scale, the other a fault.
- **"Replication scales writes."** Every replica applies every write; only partitioning spreads writes.
- **Assuming a node has one role.** In partitioned, replicated systems a node leads some partitions and follows others.

## Interview angle

When a design outgrows one machine, say which limit is hit: if it is read load or availability, replicate; if it is
data size or write throughput, partition, and replicate each partition. Mention that the partitioning and replication
choices are largely independent.

## Check yourself

<details><summary>Why is replication not enough for very large datasets or write-heavy workloads?</summary>Every replica stores the whole dataset and applies every write, so replication cannot help when the data exceeds one node's capacity or the writes exceed one node's throughput. Partitioning splits both data and writes across nodes.</details>

<details><summary>How are partitioning and leader-based replication usually combined?</summary>Each partition is replicated: its leader lives on one node and its followers on others. A node stores several partitions, leading some and following others, so load and failures are spread across the cluster.</details>

## Read in the book

pp. 199–201 (chapter introduction, Partitioning and Replication).
