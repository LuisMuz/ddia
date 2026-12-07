## Big idea

Once data is partitioned and partitions move, something has to answer "which node holds key *foo* right now?" That is
[[request-routing|request routing]], an instance of [[service-discovery|service discovery]]. The routing decision can
live in any node, in a routing tier, or in the client; the hard part is keeping that component's view of the
partition map up to date, usually with a [[coordination-service|coordination service]] such as ZooKeeper or with a
[[gossip-protocol|gossip protocol]]. Analytic databases go further and run one query across many partitions in
parallel.

## Explanation

**The question.** As partitions are rebalanced, their assignment to nodes changes, so someone must track the changes
to answer: to read or write key "foo", which IP address and port do I connect to? This is
[[service-discovery|service discovery]], a problem for any networked software that runs redundantly on several
machines, and many companies have written (and open-sourced) their own tools for it.

**Three places to route.**

1. *Any node:* clients contact any node, for example through a round-robin load balancer. If it owns the partition it
   answers; otherwise it forwards the request and relays the reply.
2. *A routing tier:* all requests go first to a partition-aware load balancer that handles no requests itself and only
   forwards them.
3. *The client:* clients know the partitioning and the assignment, and connect directly to the right node.

In every case the routing component (a node, the tier or the client) must learn about assignment changes, and all
participants must agree, or requests reach the wrong node. Distributed consensus protocols solve this but are hard to
implement (Chapter 9).

**Coordination services.** Many systems use a separate service such as ZooKeeper for this cluster metadata. Each node
registers with it; it holds the authoritative partition-to-node mapping; the routing tier or partition-aware clients
subscribe and are notified whenever ownership changes or nodes join and leave.

- LinkedIn's Espresso uses Helix (on top of ZooKeeper) with a routing tier.
- HBase, SolrCloud and Kafka track partition assignment in ZooKeeper.
- MongoDB has its own config servers and uses `mongos` daemons as the routing tier.

**Gossip instead.** Cassandra and Riak spread cluster-state changes among the nodes with a
[[gossip-protocol|gossip protocol]]. Requests can go to any node, which forwards them (approach 1). The nodes are more
complex, but there is no external coordination service to depend on. Couchbase does not rebalance automatically, which
simplifies things; its routing tier, moxi, learns about changes from the cluster nodes.

**Finding the routers.** With a routing tier or random-node routing, clients still need IP addresses to connect to.
Those change far less often than partition assignments, so DNS is usually enough.

**Parallel query execution.** So far, queries read or write one key, plus scatter/gather for local indexes, which is
about what most NoSQL datastores support. [[mpp|Massively parallel processing]] (MPP) relational databases, used for
analytics, go much further. A warehouse query with joins, filters, grouping and aggregation is broken by the MPP
optimiser into stages and partitions, many running in parallel on different nodes; queries that scan large parts of
the data benefit most. Chapter 10 covers some of these techniques.

**Chapter summary.** Partitioning is needed when data or load outgrows one machine; the aim is even load without hot
spots, which means choosing a scheme that fits the data and rebalancing as nodes come and go.

- *Key-range partitioning* keeps keys sorted for efficient range queries but risks hot spots on nearby keys; it is
  usually rebalanced dynamically by splitting ranges.
- *Hash partitioning* destroys key order (inefficient range queries) but spreads load more evenly; it often uses a
  fixed number of partitions moved whole between nodes, though dynamic partitioning also works.
- *Hybrids* use a compound key: one part picks the partition, another the sort order.
- *Secondary indexes* are partitioned by document (local: one-partition writes, scatter/gather reads) or by term
  (global: multi-partition writes, one-partition reads).
- *Routing* ranges from partition-aware load balancing to parallel query engines.

Each partition works mostly independently, which is what lets a partitioned database scale. Operations that must write
to several partitions are harder: what if one write succeeds and another fails? The next chapters take that up.

## Diagram

A routing tier that learns the partition map from ZooKeeper.

```mermaid
flowchart LR
  C["Client: get key foo"] --> R["Routing tier"]
  R -->|"foo is in P2"| N2["Node B (P2)"]
  N1["Node A (P1, P3)"] -->|"register"| Z["ZooKeeper: partition to node map"]
  N2 -->|"register"| Z
  N3["Node C (P4)"] -->|"register"| Z
  Z -.->|"notify changes"| R
```

## Trade-offs

| Routing approach | Where the map lives | Strength | Cost |
| --- | --- | --- | --- |
| Any node forwards | Every node (often via gossip) | No external dependency | Extra hop; complex nodes |
| Routing tier | Routing tier, fed by a coordinator | Simple clients and nodes | Another component to run |
| Partition-aware client | Client, fed by a coordinator | No extra hop | Smarter clients in every language |
| ZooKeeper-style coordinator | Authoritative central service | Agreement on the map | Operating a consensus service |
| Gossip | Spread among nodes | No coordinator | Views converge only eventually |

## In real systems

- Kafka has replaced ZooKeeper with KRaft, its own Raft-based metadata quorum, but the role is the same:
  an authoritative partition map that clients learn from.
- Redis Cluster clients are partition-aware: a node replies with a redirect when the client asks the wrong one, and
  the client updates its slot map.
- Kubernetes Services and DNS are general service discovery; sharded databases on Kubernetes still need their own
  partition map on top.

## Pitfalls and misconceptions

- **Caching the partition map forever.** After a rebalance, stale clients send requests to the wrong node.
- **Rolling your own consensus for metadata.** It is hard to get right; reuse a coordination service.
- **Using DNS for the partition map.** DNS suits slowly changing node addresses, not fast-changing assignments.
- **Treating MPP queries as scatter/gather.** MPP engines plan multi-stage parallel execution with joins and
  aggregations, far beyond fanning out a lookup.

## Interview angle

When you sketch a sharded system, say how a request finds its shard and how routers learn about moves: a coordinator
such as ZooKeeper or etcd pushing changes to a routing tier or smart clients, or gossip among nodes. Mention what
happens to in-flight requests during a move (forward or redirect) and why stale maps are tolerable if nodes reject
keys they do not own.

## Check yourself

<details><summary>What are the three places a routing decision can be made?</summary>In any node (it forwards requests it cannot serve), in a dedicated partition-aware routing tier, or in a partition-aware client that connects directly to the owning node.</details>

<details><summary>How do ZooKeeper-based systems and Cassandra or Riak differ in tracking partition ownership?</summary>ZooKeeper-based systems keep an authoritative partition-to-node map in a separate coordination service that notifies routers of changes. Cassandra and Riak spread cluster-state changes among the nodes with a gossip protocol, so any node can forward requests and no external service is needed.</details>

## Read in the book

pp. 214–217 (Request Routing, Parallel Query Execution, and the chapter summary).
