## Big idea

[[consensus|Consensus]] means nodes propose values and all decide the same one, irrevocably, and every working node
eventually decides. Real algorithms (Viewstamped Replication, Paxos, Raft, Zab) decide a *sequence* of values, which
is total order broadcast. They avoid the "to elect a leader you need a leader" trap with [[epoch-number|epoch
numbers]] and overlapping majority quorums. They need a majority, rely on timeouts and are hard to build, so
applications outsource them to [[coordination-service|coordination services]] such as ZooKeeper and etcd. Those also
provide leases, fencing tokens, failure detection, change notifications and
[[membership-service|membership]].

## Explanation

**The consensus problem.** Several people try to book the last seat or claim the same username: consensus decides
which incompatible operation wins. Formally, nodes propose values and the algorithm decides one, satisfying:

- **Uniform agreement:** every node that decides picks the same value.
- **Integrity:** each node decides at most once.
- **Validity:** a decided value was proposed by some node (this rules out trivial answers like always deciding null).
- **Termination:** every node that does not crash eventually decides.

Agreement and integrity are the core: everyone decides the same, and nobody changes their mind. Without fault
tolerance the first three are easy: make one node a dictator. But if it fails, nothing is decided, which is exactly 2PC
with a dead coordinator. Termination formalises fault tolerance: the algorithm must make progress even if some nodes
fail. (Termination is a [[liveness-property|liveness property]]; the other three are safety properties.) The model assumes a crashed node
never returns, as if its datacentre were buried in a landslide, so any algorithm that waits for recovery, such as 2PC,
fails termination.

- Termination needs a **majority** of nodes working (proved); that majority can form a quorum. So termination assumes
  fewer than half the nodes are crashed or unreachable.
- Most implementations keep the safety properties even if a majority fails or the network is badly broken: an outage
  can stop progress but cannot cause invalid decisions.
- Most algorithms assume no [[byzantine-fault|Byzantine faults]]. Byzantine-tolerant consensus is possible if fewer than one-third of
  nodes are faulty.

**Consensus algorithms and total order broadcast.** The best known are Viewstamped Replication (VSR), Paxos, Raft and
Zab. They are similar but not identical, and implementing one yourself is probably unwise: it is hard. Most decide a
*sequence* of values, making them [[total-order-broadcast|total order broadcast]] algorithms. Total order broadcast is
repeated rounds of consensus, one per delivered message:

- agreement: all nodes deliver the same messages in the same order;
- integrity: messages are not duplicated;
- validity: messages are not corrupted or invented;
- termination: messages are not lost.

VSR, Raft and Zab implement total order broadcast directly, which is more efficient than one value at a time; for
Paxos the optimisation is called Multi-Paxos.

**Single-leader replication and consensus.** [[leader-based-replication|Single-leader replication]] sends all writes through the leader in one
order, which looks like total order broadcast. Why did Chapter 5 not need consensus? Because of how the leader is
chosen. If operators pick it by hand, that is a "dictator" consensus: fine in practice, but it fails termination, since
progress after a leader failure needs humans. Automatic failover gets closer, but avoiding [[split-brain|split brain]] requires all
nodes to agree on the leader, which is consensus, and consensus algorithms are total order broadcast, which is like
single-leader replication, which needs a leader... To elect a leader you need a leader?

**[[epoch-number|Epoch numbering]] and quorums.** The protocols use a leader but do not guarantee it is unique.
Instead they guarantee a unique leader *within each epoch* (ballot number in Paxos, view number in VSR, term in Raft).
When the leader seems dead, nodes vote for a new one with an incremented epoch, so epochs are totally ordered; if two
leaders conflict (the old one was not dead after all), the higher epoch wins. Before deciding anything, a leader must
check that no higher-epoch leader exists. It cannot trust its own belief (section 8.5), so for every decision it sends
the proposal to the others and waits for a quorum, usually a majority, to accept. A node accepts only if it knows of no
higher epoch. So there are two votes: one to elect the leader and one on each proposal, and **the two quorums must
overlap**. If a proposal vote reveals no higher epoch, at least one voter took part in the latest election, so the
leader knows it is still the leader and can decide safely.

This resembles 2PC, but differs in the ways that matter: the leader is *elected* (2PC's coordinator is not), only a
*majority* must vote yes (2PC needs every participant), and there is a recovery process that brings nodes to a
consistent state after a new leader is elected, so safety always holds.

**Limitations of consensus.** Consensus brings concrete safety (agreement, integrity, validity) to a world where
everything is uncertain, while staying fault-tolerant as long as a majority works and is reachable. It provides total
order broadcast and so fault-tolerant linearizable atomic operations. But it has costs:

- Voting on proposals is a form of *[[synchronous-replication|synchronous replication]]*, whereas many databases choose [[asynchronous-replication|asynchronous replication]]
  for performance, accepting possible loss of committed data on failover.
- It needs a strict majority: 3 nodes to tolerate 1 failure, 5 to tolerate 2. During a network split only the
  majority side makes progress.
- Most algorithms assume a fixed set of voting nodes; dynamic membership extensions exist but are much less well
  understood.
- Timeouts detect failed leaders. With variable delays, especially across regions, transient issues trigger frequent
  elections, and the system can spend more time electing leaders than working (safety is unharmed).
- Some algorithms are sensitive to specific network problems. Raft, for example, has edge cases where one consistently
  unreliable link makes leadership bounce between two nodes, or keeps forcing the leader to resign, so the system
  never progresses. Robustness to unreliable networks was still an open research problem.

**Membership and [[coordination-service|coordination services]].** ZooKeeper and etcd look like key-value stores (read,
write, iterate keys), so why consensus? Application developers rarely use ZooKeeper directly; they rely on it through
HBase, Hadoop YARN, OpenStack Nova or Kafka. These services hold small amounts of data that fit in memory (still
written to disk), replicated with fault-tolerant total order broadcast. ZooKeeper is modelled on Google's Chubby lock
service and offers:

- **Linearizable atomic operations:** [[compare-and-set|compare-and-set]] implements a lock that only one of several concurrent clients
  gets, atomically and linearizably despite failures. Locks are usually [[lease|leases]] that expire if the client
  fails.
- **Total ordering of operations:** every operation gets a monotonically increasing transaction ID (`zxid`) and
  version (`cversion`), usable as [[fencing-token|fencing tokens]].
- **Failure detection:** clients keep long-lived sessions with heartbeats; a session survives brief interruptions or a
  ZooKeeper node failure, but is declared dead after the session timeout. Locks can be released automatically when
  the session dies (*ephemeral nodes*).
- **Change notifications:** clients can *watch* keys to learn when another client joins (it writes a key) or fails
  (its session times out and its ephemeral nodes vanish), instead of polling.

Only the linearizable atomic operations truly need consensus, but the combination is what makes these services so
useful.

**Allocating work to nodes.** Typical uses:

- choosing a leader or primary among several instances of a process, with takeover on failure (single-leader
  databases, job schedulers, other stateful systems);
- assigning partitions of a database, message streams, file storage or actor system to nodes, and moving them as
  nodes join, leave or fail ([[rebalancing|rebalancing]]).

Atomic operations, ephemeral nodes and notifications make this automatic, without human intervention. It is not easy,
even with libraries such as Apache Curator, but far better than implementing consensus from scratch, which has a poor
track record. ZooKeeper runs on a fixed small set of nodes (usually three or five) and votes among them while serving
many clients, so applications "outsource" consensus, operation ordering and failure detection. Its data changes slowly
("node 10.1.1.23 leads partition 7", on a timescale of minutes or hours); it is not for application runtime state that
changes millions of times a second (tools such as Apache BookKeeper exist for that).

**Service discovery.** ZooKeeper, etcd and Consul are often used to find the IP address of a service: in the cloud,
VMs come and go, so services register their endpoints on startup. But [[service-discovery|service discovery]] does not really need
consensus. DNS, the traditional answer, uses layers of caching, is not linearizable, and slightly stale answers are
usually fine; being reliably available matters more. Leader election does need consensus, so if the consensus system
already knows the leader, it can help others discover it. Some consensus systems offer read-only caching replicas that
receive the decision log asynchronously without voting, serving reads that need not be linearizable.

**[[membership-service|Membership services]].** ZooKeeper continues a line of research going back to the 1980s,
important for highly reliable systems such as air traffic control. A membership service decides which nodes are
currently live members. Failures cannot be detected reliably (Chapter 8), but coupling failure detection with
consensus lets nodes *agree* on who is alive. A node may still be wrongly declared dead, but agreement is valuable:
choosing the lowest-numbered member as leader only works if everyone agrees who the members are.

**Chapter summary.** Linearizability makes replicated data look like a single copy with atomic operations; it is easy
to understand but slow, especially with large network delays. [[happens-before|Causality]] orders events by cause and effect; it is a
weaker model where history branches and merges, with no coordination overhead and much less sensitivity to network
problems. But some things, such as a unique username, cannot be done with causal ordering alone (even with Lamport
timestamps), which led to consensus: deciding something so that all nodes agree and the decision is irrevocable. Many
problems are equivalent to consensus:

- linearizable compare-and-set registers;
- atomic transaction commit;
- total order broadcast;
- locks and leases;
- membership and coordination services;
- uniqueness constraints.

All are easy on one node or with all decisions vested in a single leader, which is how single-leader databases provide
linearizable operations, uniqueness constraints and a totally ordered log. When that leader fails or is unreachable,
there are three options:

1. **Wait** for it to recover, blocking meanwhile (many XA/JTA coordinators). This does not satisfy termination: it may
   block forever.
2. **Fail over manually:** a human picks a new leader ("consensus by act of God"), at human speed (many relational
   databases).
3. **Choose a new leader automatically**, which needs a consensus algorithm; use a proven one that handles adverse
   networks.

A single-leader database avoids consensus on every write but still needs it to maintain and change leadership: having
a leader "kicks the can down the road". Tools like ZooKeeper provide outsourced consensus, failure detection and
membership; they are not easy to use, but much better than writing your own algorithm to survive everything in Chapter
8. Not every system needs consensus: leaderless and multi-leader systems usually do without global consensus, and the
resulting conflicts may be acceptable if we learn to work with branching and merging histories. The theory, though
sometimes unrealistic, is invaluable for knowing what is and is not possible and for finding counterintuitive flaws.
This ends Part II (replication, partitioning, transactions, failure models, consistency and consensus); Part III turns
to building applications from heterogeneous building blocks.

## Diagram

Two votes with overlapping majorities (5 nodes): the election quorum and the proposal quorum share at least one node,
so a newer epoch cannot go unnoticed.

```mermaid
flowchart LR
  E["Epoch 7 election: nodes 1, 2, 3"] --> P["Proposal accepted: nodes 3, 4, 5"]
  P --> O{"Node 3 saw epoch > 7?"}
  O -->|no| D["Decided; node 1 still leads"]
  O -->|yes| S["Node 1 steps down"]
```

## Trade-offs

| | Two-phase commit | Fault-tolerant consensus (Raft, Paxos, Zab) |
| --- | --- | --- |
| Leader | Fixed coordinator, not elected | Elected per epoch |
| Votes needed | Every participant says yes | A majority accepts |
| Coordinator or leader failure | Blocks until it recovers | New leader elected; progress continues |
| Termination property | Not satisfied | Satisfied while a majority is up |
| Recovery | Coordinator reads its log | Defined recovery to a consistent state |

| When the leader fails | Terminates? | Speed | Who does it |
| --- | --- | --- | --- |
| Wait for recovery | No (may block forever) | Unbounded | Nobody |
| Manual failover | Needs humans | Human speed | Operators |
| Automatic election via consensus | Yes (majority up) | Fast, but false elections possible | The algorithm |

## In real systems

- etcd (Raft) backs Kubernetes' control plane; controllers use leases for leader election and watches instead of
  polling, the ZooKeeper feature set in modern form.
- Kafka replaced its ZooKeeper dependency with KRaft, a built-in Raft quorum for metadata, illustrating the
  "outsourced consensus" pattern moving in-house.
- Raft's PreVote and CheckQuorum extensions, now common in etcd and other implementations, address the
  leadership-bouncing edge cases described in the book.

## Pitfalls and misconceptions

- **"FLP means consensus is impossible in practice."** It applies to the asynchronous model without timeouts or
  randomness.
- **Running consensus across thousands of nodes.** Vote among three or five and serve many clients.
- **Using a coordination service for high-churn application state.** It is designed for small, slowly changing data.
- **Assuming service discovery needs linearizability.** Stale, cached answers (as in DNS) are usually fine.
- **Writing your own consensus algorithm.** Use a proven implementation.

## Interview angle

State the four consensus properties and which are safety vs liveness, explain why 2PC is not fault-tolerant consensus
(no termination when the coordinator dies), and describe how Raft-style algorithms use terms (epochs) and overlapping
majorities to elect leaders safely. Be ready to list what ZooKeeper or etcd give you (atomic operations, fencing
tokens, sessions with ephemeral nodes, watches) and the problems that reduce to consensus.

## Check yourself

<details><summary>Why does two-phase commit fail the termination property of consensus?</summary>If the coordinator crashes after participants vote yes, they must wait for it to recover. In the consensus model a crashed node may never return, so participants might wait forever.</details>

<details><summary>How do consensus algorithms avoid needing a leader to elect a leader?</summary>They guarantee a unique leader only within each epoch. Leaders must get a majority to accept every proposal, and because that majority overlaps with the latest election's majority, a leader learns of any newer epoch before deciding, and steps down if one exists.</details>

<details><summary>Which ZooKeeper features help with failure detection and dynamic membership?</summary>Sessions with heartbeats and a session timeout, ephemeral nodes that disappear when a session dies (releasing locks), and watches that notify clients of changes such as members joining or failing.</details>

## Read in the book

pp. 364–375 (Fault-Tolerant Consensus, Membership and Coordination Services, and the chapter summary).
