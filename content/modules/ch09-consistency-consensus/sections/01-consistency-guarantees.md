## Big idea

Fault-tolerant systems are easiest to build from general abstractions with clear guarantees, implemented once and
relied on everywhere, the way transactions hide crashes and concurrency. This chapter looks for such abstractions,
above all *consensus*: getting nodes to agree. First it needs a vocabulary of
[[consistency-model|consistency models]]. Most replicated databases promise only
[[eventual-consistency|eventual consistency]], which says nothing about *when* replicas converge. Stronger models are
easier to program against but cost performance and fault tolerance.

## Explanation

**Abstractions over faults.** After Chapter 8, one option is to let the whole service fail and show an error. If that
is unacceptable, faults must be tolerated, assuming everything from Chapter 8: packets lost, reordered, duplicated or
delayed; clocks approximate at best; nodes that pause or crash at any time. The best approach is the one used for
transactions: find general-purpose abstractions with useful guarantees, implement them once, and let applications rely
on them. A transaction lets an application pretend there are no crashes (atomicity), no concurrent users (isolation)
and perfect storage (durability), even though all of those happen.

**Consensus as an abstraction.** One of the most important is *consensus*, getting all nodes to agree on something,
which is surprisingly tricky with [[network-partition|network faults]] and process failures. With it, a single-leader database can elect a
new leader on failover and make sure all nodes agree there is exactly one, avoiding [[split-brain|split brain]] and
the data loss it causes. Before the algorithms (later in the chapter), we need the range of guarantees that a
distributed system can provide, and the limits of what is possible at all, which theory and practice have explored for
decades. The book sticks to informal intuitions rather than formal proofs.

**Eventual consistency is weak.** Look at two replicas at the same moment and you will probably see different data,
whatever the replication method, because writes reach nodes at different times. Most replicated databases provide at
least [[eventual-consistency|eventual consistency]]: stop writing, wait some unspecified time, and all reads return
the same value. *Convergence* would be a better name, since the replicas converge on one value (assuming network faults
are eventually repaired too). But it says nothing about *when*; until then a read could return anything or nothing.
Write a value and read it back, and you may not see it, because the read went to another replica.

- This is hard for developers because it is so unlike a variable in a single-threaded program, where you never read
  back an old value or fail. A database looks like a variable but has far more complicated semantics.
- With weak guarantees you must constantly remember their limits. Bugs are subtle and hard to catch in testing, since
  the application works most of the time; edge cases surface only during faults (a network interruption) or under
  high concurrency.

**Stronger models.** The chapter explores stronger [[consistency-model|consistency models]]. They are not free:
stronger guarantees can mean worse performance or less fault tolerance, but they are easier to use correctly. There is
some resemblance to the hierarchy of transaction isolation levels, but the concerns are mostly independent: isolation
is about race conditions between concurrent transactions, while distributed consistency is about coordinating the state
of replicas despite delays and faults. The chapter's three parts turn out to be deeply linked:

1. linearizability, one of the strongest models in common use, with its pros and cons;
2. ordering events, especially [[happens-before|causality]] and total order;
3. atomically committing a distributed transaction, which leads to solutions for consensus.

## Diagram

Where this chapter goes: three topics that build on one another.

```mermaid
flowchart LR
  E["Eventual consistency: replicas converge, someday"] --> L["Linearizability: act like one copy"]
  L --> O["Ordering: causality and total order"]
  O --> C["Atomic commit and consensus"]
```

## Trade-offs

| | Weak models (eventual consistency) | Strong models (linearizability, consensus) |
| --- | --- | --- |
| Programming | Hard: must remember the limits; subtle bugs | Easier: behaves like a single variable |
| Performance | Fast; no coordination | Slower; coordination on the critical path |
| Faults | Replicas keep working when cut off | Some nodes become unavailable when cut off |
| When bugs appear | Under faults and high concurrency | Fewer anomalies to reason about |

## In real systems

- DynamoDB and Cassandra default to eventually consistent reads and offer stronger reads as an explicit, costlier
  option (strongly consistent reads, `QUORUM` or `SERIAL` consistency levels).
- [[coordination-service|Coordination services]] such as etcd and ZooKeeper package consensus as a reusable abstraction so that applications do
  not implement it themselves.
- Jepsen analyses regularly find databases whose documented consistency guarantees fail under network faults, the
  "edge cases appear only under faults" point made concrete.

## Pitfalls and misconceptions

- **"Eventually consistent means consistent within a second or two."** The model gives no bound at all.
- **Testing on a healthy network.** Weak-consistency bugs appear under faults and concurrency.
- **Confusing consistency models with isolation levels.** Related vocabulary, mostly independent concerns.
- **Overloading the word "consistency".** ACID consistency, eventual consistency and consistency models are different
  ideas.

## Interview angle

Explain eventual consistency precisely (convergence with no time bound), why it is hard to program against, and the
general strategy of the chapter: build strong abstractions such as linearizable storage and consensus once, and let
applications rely on them, accepting their cost.

## Check yourself

<details><summary>What exactly does eventual consistency guarantee?</summary>If writes stop, then after some unspecified time all replicas converge and reads return the same value. It says nothing about when, and before convergence a read may return any value or none.</details>

<details><summary>How do distributed consistency models differ from transaction isolation levels?</summary>Isolation is about avoiding race conditions between concurrently executing transactions; distributed consistency is about keeping replicas in agreement even though messages are delayed and nodes fail. They overlap a little but are mostly independent.</details>

## Read in the book

pp. 321–324 (chapter introduction, Consistency Guarantees).
