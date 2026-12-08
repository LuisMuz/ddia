## Big idea

A [[secondary-index|secondary index]] finds records by a value rather than by their key, so it does not map neatly
onto partitions. A [[local-index|document-partitioned (local) index]] keeps each partition's index next to its data:
writes touch one partition, but reads must [[scatter-gather|scatter/gather]] across all of them. A
[[global-index|term-partitioned (global) index]] partitions the index by the indexed value: reads go to one place, but
writes touch several partitions and are usually applied asynchronously.

## Explanation

**Why secondary indexes are awkward.** With key-only access, the key tells you the partition. A secondary index usually
does not identify one record; it finds every occurrence of a value: all actions by user 123, all articles containing
*hogwash*, all red cars. Relational and document databases rely on them; many key-value stores (HBase, Voldemort)
avoided them for complexity, though Riak added them; and they are the whole point of search servers such as Solr and
Elasticsearch. There are two ways to partition them.

**By document (local index).** A used-car site partitions listings by document ID (IDs 0–499 in partition 0, 500–999
in partition 1, and so on) and wants to filter by colour and make. With a declared index, each partition indexes only
its *own* documents: adding a red car to partition 0 adds its ID to partition 0's `color:red` entry.

- *Writes are simple:* adding, updating or deleting a document touches only the partition that holds it, which is why
  this is called a [[local-index|local index]].
- *Reads are expensive:* red cars can be in any partition, so a query goes to all of them and merges the results:
  [[scatter-gather|scatter/gather]]. Even in parallel, the slowest partition decides the response time
  ([[tail-latency-amplification|tail latency amplification]]).
- *Widely used anyway:* MongoDB, Riak, Cassandra, Elasticsearch, SolrCloud and VoltDB do it this way. Vendors advise
  partitioning so that index queries hit one partition, which is often impossible, especially when a query filters on
  several indexes (colour *and* make).

If your database only supports key-value access and you build an index by hand (a map from value to IDs), keeping it
consistent with the data is hard: races and [[partial-failure|partial failures]] desynchronise it easily ([[multi-object-transaction|multi-object transactions]],
Chapter 7).

**By term (global index).** Instead, build one index that covers all partitions. It cannot live on one node, which
would be a bottleneck, so it is partitioned too, but by the indexed *term* rather than by document ID: colours a–r in
index partition 0, s–z in partition 1; makes split between f and h. Red cars from every data partition appear under
`color:red`. The name comes from full-text search, where the terms are a document's words. The index can be split by
the term itself (useful for range scans, such as asking price) or by a hash of the term (more even load).

- *Reads are efficient:* a query goes only to the partition holding its term, with no scatter/gather.
- *Writes are slower and more complex:* one document's terms may live on many index partitions on many nodes.
- *Freshness:* keeping the index always current would need a distributed transaction across those partitions, which
  not every database supports. In practice global indexes are often updated *asynchronously*, so a read right after a
  write may not see it. DynamoDB said its global secondary indexes normally update within a fraction of a second but
  can lag longer during infrastructure faults. Riak search and Oracle's data warehouse (which offers both local and
  global) also use term partitioning; Chapter 12 returns to building such indexes.

## Diagram

The same query, "red cars", against each kind of index.

```mermaid
flowchart TB
  subgraph Local["Document-partitioned (local)"]
    Q1["query: color = red"] --> P0["partition 0: own index"]
    Q1 --> P1["partition 1: own index"]
    Q1 --> P2["partition 2: own index"]
  end
  subgraph Global["Term-partitioned (global)"]
    Q2["query: color = red"] --> I0["index partition for colors a–r"]
    W["write: new red Ford"] -.->|"async"| I0
    W -.->|"async"| I1["index partition for makes a–f"]
  end
```

## Trade-offs

| | Document-partitioned (local) | Term-partitioned (global) |
| --- | --- | --- |
| Write | One partition | Several index partitions, often on other nodes |
| Read by indexed value | Scatter/gather to all partitions | One index partition |
| Index freshness | Updated with the document | Often asynchronous; may lag |
| Tail latency | Slowest partition decides | Not amplified by fan-out |
| Used by (2017) | MongoDB, Cassandra, Elasticsearch, SolrCloud, Riak, VoltDB | DynamoDB GSIs, Riak search, Oracle (optional) |

## In real systems

- Elasticsearch shards are local indexes: every search fans out to one copy of each shard and merges the results.
- DynamoDB still distinguishes local secondary indexes (same partition key) from global secondary indexes, which are
  eventually consistent.
- Many teams maintain their own "global index" as a second table or a search cluster fed by [[change-data-capture|change data capture]], which
  is asynchronous by construction.

## Pitfalls and misconceptions

- **Assuming an index lookup touches one node.** With local indexes it touches every partition.
- **Reading your own write through a global index.** It may not be there yet.
- **Hand-rolled indexes in a key-value store.** Without transactions they drift out of sync with the data.
- **Multi-index filters.** Partitioning for one index cannot make a query over two indexes single-partition.

## Interview angle

"Users search products by category in a sharded store. What happens?" Contrast local indexes (cheap writes,
scatter/gather reads, tail latency) with global indexes (one-partition reads, multi-partition writes, asynchronous
lag), and pick based on the read/write ratio and how stale search results may be.

## Check yourself

<details><summary>Why does a query on a document-partitioned index go to every partition?</summary>Each partition indexes only its own documents, and matching documents can be in any partition, so the query must ask all partitions and merge the answers (scatter/gather).</details>

<details><summary>What makes writes to a term-partitioned index harder?</summary>A single document contains many terms, and each term's index entry may live on a different partition and node. Updating them all atomically would need a distributed transaction, so updates are usually asynchronous and the index can lag behind the data.</details>

## Read in the book

pp. 206–209 (Partitioning and Secondary Indexes, by Document, by Term).
