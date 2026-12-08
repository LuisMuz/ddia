## Big idea

*Consensus* means getting nodes to agree, and it underlies leader election and [[atomic-commit|atomic commit]]:
making a transaction that spans several nodes commit everywhere or nowhere.
[[two-phase-commit|Two-phase commit (2PC)]] does this with a coordinator and a system of promises, but it *blocks*: if
the coordinator crashes after participants vote yes, they stay [[in-doubt-transaction|in doubt]], holding locks, until
it recovers. Heterogeneous [[xa-transactions|XA transactions]] make that operational pain worse, which is why
distributed transactions have a mixed reputation.

## Explanation

**Why consensus matters.** Consensus looks easy (get nodes to agree), and many broken systems have been built by
believing that. It comes late in the book because it is subtle; even researchers took decades to understand it. Two
places it is needed:

- **Leader election:** all nodes must agree on the leader. If a [[network-partition|network fault]] contests leadership, a bad failover can
  create [[split-brain|split brain]], with two leaders accepting writes and diverging.
- **[[atomic-commit|Atomic commit]]:** a transaction spanning nodes or partitions may fail on some and succeed on
  others. To keep ACID atomicity, all must agree to commit or all must abort. (Formally slightly different from
  consensus, since one "no" forces abort, but the two problems reduce to each other.)

**The impossibility of consensus.** The [[flp-result|FLP result]] (Fischer, Lynch and Paterson) proves that no
algorithm can always reach consensus if a node may crash. Yet consensus algorithms exist: FLP assumes the
*asynchronous* model, a deterministic algorithm with no clocks or timeouts. Allow timeouts or any way of suspecting
crashed nodes (even one that is sometimes wrong), or just random numbers, and consensus becomes solvable. FLP is
theoretically important, but practical systems usually reach consensus. 2PC is a kind of consensus algorithm, though
not a very good one; Zab ([[coordination-service|ZooKeeper]]) and Raft (etcd) are better ones (section 9.7).

**From single-node to distributed atomic commit.** Atomicity stops failed transactions from leaving half-finished
results, which matters especially for [[multi-object-transaction|multi-object transactions]] and secondary indexes that must match the primary
data. On one node the storage engine does it: write the data durably (for example to the write-ahead log), then append
a commit record. After a crash, the transaction counts as committed if and only if the commit record reached disk. The
deciding moment is when *one disk controller* finishes writing that record.

With several nodes (a multi-object transaction in a partitioned database, or a term-partitioned secondary index), just
sending "commit" to every node fails atomicity:

- some nodes detect a constraint violation or conflict and must abort while others commit;
- some commit requests are lost and those nodes abort after a timeout;
- some nodes crash before writing the commit record and roll back on recovery.

And a commit must be *irrevocable*: once committed, data is visible and other transactions may rely on it (the basis
of [[read-committed|read committed]]), so it cannot be retracted. (A later *compensating transaction* can undo effects, but that is a
separate transaction, and cross-transaction correctness becomes the application's problem.) So a node may commit only
when it is sure all the others will too. Most NoSQL stores do not support distributed transactions; various clustered
relational systems do.

**[[two-phase-commit|Two-phase commit]].** A classic algorithm, used inside some databases and exposed to applications
as XA transactions (Java's JTA) or WS-AtomicTransaction. (Do not confuse it with [[two-phase-locking|two-phase locking]]: 2PC gives atomic
commit, 2PL gives [[serializability|serializable isolation]].) It adds a *coordinator* (transaction manager), often a library inside the
application process (a Java EE container) but sometimes a separate service: Narayana, JOTM, BTM, MSDTC. The databases
are *participants*. Phase 1: the coordinator sends *prepare* to every participant. Phase 2: if all say yes, it sends
*commit*; if any says no, *abort*. It is like a wedding: the officiant asks each partner, and only after two "I do"s
pronounces them married.

**A system of promises.** Why does this work when one-phase commit does not, given that messages can be lost either
way? In detail:

1. The application gets a globally unique transaction ID from the coordinator.
2. It runs a single-node transaction on each participant, tagged with that ID. If anything goes wrong now, anyone can
   abort.
3. When ready, the coordinator sends prepare (with the ID) to all participants; if any request fails or times out, it
   sends abort to all.
4. A participant that receives prepare makes sure it can commit *under all circumstances*: data on disk (a crash,
   power failure or full disk is no excuse later) and constraints checked. Voting yes means promising to commit if
   asked. It surrenders the right to abort without yet committing.
5. With all votes in, the coordinator decides (commit only if all said yes) and writes the decision to its
   transaction log on disk: the **commit point**.
6. It sends the decision to all participants and retries forever until each succeeds. A participant that crashed
   meanwhile commits when it recovers; having voted yes, it cannot refuse.

Two points of no return make it atomic: a yes vote is a promise to be able to commit, and the coordinator's decision is
irrevocable. Single-node commit merges both into writing one commit record. (If you faint right after "I do", you are
still married; when you wake you can ask the officiant about your transaction ID or wait for the next retry.)

**Coordinator failure.** Participant or network failures are handled: prepare failures cause abort, commit or abort
failures are retried. But if the coordinator crashes *after* a participant voted yes, the participant cannot abort
unilaterally and can only wait: the transaction is [[in-doubt-transaction|in doubt]] (uncertain). Suppose the
coordinator decided commit and database 2 received it, but the coordinator crashed before telling database 1. A timeout
does not help: aborting would diverge from database 2, and committing might diverge from another participant that
aborted. Participants could in principle talk among themselves, but that is not part of 2PC. 2PC completes only when the
coordinator recovers and reads its log; transactions without a commit record there are aborted. So the commit point is
really a single-node atomic commit on the coordinator.

**Three-phase commit.** 2PC is a *blocking* atomic commit protocol. Nonblocking protocols exist in theory:
three-phase commit (3PC) avoids getting stuck, but it assumes bounded network delay and response times, so with
unbounded delays and pauses it cannot guarantee atomicity. Nonblocking atomic commit needs a *perfect failure detector*,
and timeouts are not one. So 2PC is still used despite the coordinator problem.

**Distributed transactions in practice.** They are seen as an important safety guarantee, but also blamed for
operational problems, poor performance and overpromising; many cloud services skip them. MySQL distributed
transactions were reported over ten times slower than single-node ones, largely from extra `fsync` calls for crash
recovery and extra round trips. Two kinds are often conflated:

- **Database-internal:** all participants run the same distributed database (VoltDB, MySQL Cluster's NDB), so it can
  use any protocol and optimisations. These often work well.
- **Heterogeneous:** different technologies, such as two vendors' databases or a database and a message broker. Much
  harder.

**Exactly-once message processing.** Heterogeneous transactions are powerful: acknowledge a queue message if and only
if the database transaction processing it commits, atomically. If either fails, both abort and the broker can safely
redeliver, so the message is effectively processed exactly once despite retries. But every affected system must speak
the same atomic commit protocol: if processing sends an email and the mail server does not support 2PC, a retry can
send it twice. (Chapter 11 returns to this.)

**[[xa-transactions|XA transactions]].** X/Open XA (1991) is the standard for 2PC across heterogeneous systems,
supported by PostgreSQL, MySQL, DB2, SQL Server, Oracle, ActiveMQ, HornetQ, MSMQ and IBM MQ. It is not a network
protocol but a C API for talking to a coordinator (JTA in Java, via JDBC and JMS drivers). The driver asks the XA API
whether an operation belongs to a distributed transaction and exposes callbacks for prepare, commit and abort. The
coordinator is usually a library in the application process, logging decisions to *local disk*. If the application
server dies, so does the coordinator: participants stay in doubt until that server restarts and the library reads its
log. The database cannot contact the coordinator directly; everything goes through the client library.

**Holding locks while in doubt.** Why care? Locks. Transactions hold exclusive locks on rows they modified (to prevent
[[dirty-write|dirty writes]]), and shared locks on rows read under 2PL, until commit or abort. An in-doubt transaction keeps them: if
the coordinator takes 20 minutes to restart, the locks are held 20 minutes; if its log is lost, forever, or until an
administrator intervenes. Other transactions touching those rows block (perhaps even for reads), so large parts of the
application can become unavailable.

**Recovering from coordinator failure.** In practice *orphaned* in-doubt transactions happen, for example when a bug
loses or corrupts the coordinator log. They sit forever holding locks, and rebooting the databases does not help,
because correct 2PC must keep an in-doubt transaction's locks across restarts. An administrator must check each
participant, see whether any has committed or aborted, and apply the same outcome to the rest, likely under pressure
during an outage. Many XA implementations offer *heuristic decisions*, letting a participant decide unilaterally; here
"heuristic" is a euphemism for *probably breaking atomicity*, meant only for catastrophes.

**Limitations.** The coordinator is itself a database of transaction outcomes and needs the same care:

- Unreplicated on one machine, it is a single point of failure for the whole system, and many implementations are not
  highly available by default.
- Embedded in a stateless application server, it makes that server stateful: its logs become as crucial as the
  databases.
- As a lowest common denominator, XA cannot detect deadlocks across systems and does not work with SSI, since both
  would need cross-system protocols.
- Even database-internal 2PC needs *all* participants to respond, so any broken part fails the transaction:
  distributed transactions *amplify failures*, the opposite of fault tolerance.

There are other ways to keep several systems consistent without heterogeneous distributed transactions (Chapters 11
and 12).

## Diagram

The dangerous window in 2PC: the coordinator crashes after deciding, and database 1 is left in doubt, holding its
locks.

```mermaid
sequenceDiagram
  participant C as Coordinator
  participant D1 as Database 1
  participant D2 as Database 2
  C->>D1: prepare
  C->>D2: prepare
  D1-->>C: yes (promise to commit)
  D2-->>C: yes (promise to commit)
  Note over C: writes "commit" to its log: commit point
  C->>D2: commit
  D2-->>C: ok
  Note over C: crashes before telling database 1
  Note over D1: in doubt: cannot commit or abort alone, keeps holding locks
```

## Trade-offs

| | One-phase "send commit to all" | Two-phase commit | Three-phase commit |
| --- | --- | --- | --- |
| Atomic? | No: some commit, some abort | Yes | Only with bounded delays |
| Blocks on coordinator crash? | n/a | Yes: in-doubt participants hold locks | No, in theory |
| Needs perfect failure detector? | No | No | Yes |
| Used in practice | No | Yes (XA, database-internal) | Rarely |

| | Database-internal distributed transactions | Heterogeneous (XA) transactions |
| --- | --- | --- |
| Participants | Same software | Different vendors and technologies |
| Optimisations | Any protocol; distributed SSI possible | Lowest common denominator: no cross-system deadlock detection, no SSI |
| Coordinator | Part of the database, often replicated | Often a library in the app server, logging to local disk |
| Reputation | Often works well | Operationally painful |

## In real systems

- PostgreSQL exposes 2PC directly with `PREPARE TRANSACTION`, `COMMIT PREPARED` and `ROLLBACK PREPARED`; prepared
  transactions survive restarts and hold their locks, so the documentation warns against leaving them around.
- Spanner and CockroachDB run 2PC across partitions, but each participant and the coordinator is itself a
  consensus-replicated group, so a crashed coordinator does not leave transactions in doubt for long.
- Microservice architectures usually avoid XA and use sagas (compensating transactions) or the transactional outbox
  pattern, accepting weaker atomicity for availability.

## Pitfalls and misconceptions

- **Confusing 2PC with 2PL.** Atomic commit vs serializable isolation.
- **Unilaterally aborting an in-doubt transaction after a timeout.** Another participant may already have committed.
- **Treating the coordinator as stateless glue.** Its log is as important as any database.
- **Using heuristic decisions routinely.** They break atomicity by design.
- **Assuming exactly-once across systems that do not all support 2PC.** Emails and external calls can repeat.

## Interview angle

Expect "how does two-phase commit work, and what goes wrong?". Walk through the promises (a yes vote and the commit
point), then the coordinator crash that leaves participants in doubt holding locks, why 3PC does not save you
(unbounded delays), and why XA is operationally painful. Mention that modern systems replicate the coordinator with
consensus, or avoid cross-system transactions with sagas or outboxes.

## Check yourself

<details><summary>What are the two "points of no return" in 2PC?</summary>A participant's yes vote, which promises it can and will commit if asked, and the coordinator's decision once written to its log (the commit point), which is irrevocable and retried until every participant applies it.</details>

<details><summary>Why can't an in-doubt participant just abort after a timeout?</summary>The coordinator may already have decided to commit, and other participants may have committed. Aborting unilaterally would break atomicity, so the participant must wait for the coordinator.</details>

<details><summary>Why do in-doubt transactions make large parts of an application unavailable?</summary>They keep holding row locks until the outcome is known, even across database restarts, so other transactions touching those rows block, possibly for as long as the coordinator is down or forever if its log is lost.</details>

## Read in the book

pp. 352–364 (Distributed Transactions and Consensus, Atomic Commit and Two-Phase Commit, Distributed Transactions in
Practice).
