## Big idea

[[replication|Replication]] keeps copies of the same data on several networked machines, to stay close to users,
survive failures and serve more reads. Copying data that never changes is trivial; all the difficulty is in
replicating *changes*. The most common answer is [[leader-based-replication|leader-based replication]]: one
[[leader]] accepts writes and streams them to [[follower|followers]]. The hard parts are deciding how long the leader
waits for followers, adding new followers, and surviving a leader crash through [[failover]].

## Explanation

**Part II: data on many machines.** Part I assumed one machine. You distribute a database for *scalability* (more
data or load than one machine can handle), *fault tolerance* (keep working when a machine, network or datacenter
fails) and *latency* (serve users from a nearby datacenter). There are three ways to scale up:

- **[[shared-memory-architecture|Shared-memory]]** (vertical scaling): one bigger machine. Cost grows faster than
  linearly, twice the hardware does not handle twice the load, and it lives in one place. Even here memory is closer
  to some CPUs than others (NUMA), so work still has to be partitioned.
- **[[shared-disk-architecture|Shared-disk]]**: independent machines sharing an array of disks over a fast network
  (NAS, SAN). Used for some warehouses, but locking and contention limit it.
- **[[shared-nothing-architecture|Shared-nothing]]** (horizontal scaling): each *node* uses its own CPUs, RAM and
  disks, and coordinates in software over an ordinary network. It needs no special hardware and can span regions,
  which cloud machines make affordable even for small companies.

Part II focuses on shared-nothing, not because it is always best, but because it demands the most care from
developers: the database cannot hide distribution from you, it adds complexity, and sometimes a single-threaded
program beats a 100-core cluster. Data is spread in two complementary ways: **replication** (copies of the same data
on several nodes, this chapter) and **partitioning** or sharding (splitting data into subsets on different nodes,
Chapter 6). They are usually combined.

**Why replicate?** To keep data geographically close to users (lower latency), to keep working when parts fail
(higher availability), and to scale out reads (higher read throughput). This chapter assumes every node can hold the
whole dataset. The three common algorithms are single-leader, multi-leader and leaderless replication; almost every
distributed database uses one of them. The principles date from the 1970s, because networks have not fundamentally
changed, but mainstream use of distributed databases is recent, so ideas such as eventual consistency are often
misunderstood (section 5.2).

**Leaders and followers.** Each node holding a copy is a *replica*. Every write must reach every replica, and the
most common way to arrange that is [[leader-based-replication|leader-based replication]] (also called active/passive
or master–slave):

1. One replica is the [[leader]] (master, primary). All writes go to it, and it writes them to its local storage
   first.
2. The others are [[follower|followers]] (read replicas, secondaries, hot standbys). The leader sends each change to
   them as a *replication log* or change stream, and each follower applies the writes in the same order. (Naming
   varies: in PostgreSQL a hot standby serves reads, while a warm standby only applies changes.)
3. Reads can go to the leader or any follower, but followers are read-only for clients.

It is built into PostgreSQL (since 9.0), MySQL, Oracle Data Guard and SQL Server AlwaysOn, used by MongoDB, RethinkDB
and Espresso, by message brokers such as Kafka and RabbitMQ's highly available queues, and, in similar form, by
replicated block devices such as DRBD.

**Synchronous or asynchronous?** When a user updates their profile picture, the leader forwards the change to its
followers. With [[synchronous-replication|synchronous replication]], the leader waits until the follower confirms
before reporting success and making the write visible. With [[asynchronous-replication|asynchronous replication]], it
sends the change and does not wait. Replication is usually fast (under a second), but nothing guarantees it:
followers can lag by minutes when recovering from a failure, near capacity, or during network problems.

- *Synchronous:* the follower is guaranteed to be up to date, so the data survives if the leader dies. But if that
  follower is down or slow, the leader must block *all* writes. Making every follower synchronous would let any single
  outage halt the system.
- *Semi-synchronous:* in practice, "synchronous" means one synchronous follower and the rest asynchronous. If the
  synchronous one fails, another is promoted, so at least two nodes always hold the latest data.
- *Fully asynchronous:* the leader keeps accepting writes even if every follower falls behind, but if it fails
  unrecoverably, writes it already confirmed to clients can be lost. Durability is weakened, yet this setup is common,
  especially with many or far-away followers.

Researchers keep looking for replication that loses nothing yet stays fast and available. *Chain replication*, a
synchronous variant, is used in Microsoft Azure Storage. Replica consistency is closely tied to *consensus*
(Chapter 9).

**Setting up new followers.** Copying data files is not enough, because writes keep changing them during the copy,
and locking the database would defeat high availability. Instead:

1. Take a consistent snapshot of the leader without locking everything (also needed for backups; sometimes a
   third-party tool such as innobackupex for MySQL).
2. Copy the snapshot to the new node.
3. The follower asks the leader for every change since the snapshot. This needs the snapshot's exact position in the
   replication log: the *log sequence number* in PostgreSQL, the *binlog coordinates* in MySQL.
4. Once it has applied that backlog, it has *caught up* and follows the live stream.

Some databases automate this; others need an arcane manual procedure.

**Handling node outages.** Nodes fail unexpectedly but also go down for planned maintenance such as kernel patches,
and rebooting them one at a time without downtime is a big operational win.

- **Follower failure: catch-up recovery.** Each follower keeps a log of changes received. After a crash or network
  break it knows the last transaction it processed, requests everything since, and catches up.
- **Leader failure: [[failover]].** A follower is promoted, clients send writes to it, and the other followers follow
  it. Failover can be manual or automatic. Automatic failover has three steps:
  1. *Decide the leader has failed.* There is no foolproof test, so systems use a timeout (say 30 seconds without a
     response).
  2. *Choose a new leader*, by an election among the remaining replicas or by a previously elected controller node.
     The best candidate is the most up-to-date replica. Getting all nodes to agree is a consensus problem (Chapter 9).
  3. *Reconfigure* clients to write to the new leader, and make sure the old leader, if it returns, steps down
     instead of still believing it leads.

Failover is full of traps:

- With asynchronous replication, the new leader may miss some of the old leader's writes. If the old leader
  returns, its unreplicated writes usually get discarded, breaking clients' durability expectations.
- Discarding writes is worse when other systems depend on them. At GitHub, an out-of-date MySQL follower was promoted;
  its auto-increment counter lagged, so it reused primary keys that were also stored in Redis, and some private data
  was shown to the wrong users.
- Two nodes may both believe they are leader: [[split-brain|split brain]]. If both accept writes without conflict
  resolution, data is lost or corrupted. Some systems shut one node down when two leaders appear (fencing, or
  "STONITH"), but a careless mechanism can shut down both.
- The timeout is a dilemma. Long means slow recovery; short means needless failovers on a load spike or network
  glitch, which make an already struggling system worse.

So some teams fail over manually even when automation exists. Node failures, unreliable networks, and the trade-offs
between consistency, durability, availability and latency are the core problems of distributed systems (Chapters 8
and 9).

**How the replication log works.**

- **[[statement-based-replication|Statement-based replication]].** The leader ships each `INSERT`, `UPDATE` and
  `DELETE`, and followers re-execute it. It breaks on nondeterministic functions (`NOW()`, `RAND()`); on statements
  that depend on existing data or auto-increment, which must run in exactly the same order (awkward with concurrent
  transactions); and on side effects from triggers, [[stored-procedure|stored procedures]] and user-defined functions. The leader can
  replace nondeterministic calls with fixed values, but edge cases abound. MySQL used it before 5.1 and still may for
  compactness, switching to row-based logging for nondeterministic statements. VoltDB makes it safe by requiring
  deterministic transactions.
- **[[wal-shipping|Write-ahead log shipping]].** Storage engines already append every write to a log (the main storage
  of an LSM-tree, the [[write-ahead-log|write-ahead log]] of a B-tree). The leader sends that same log to followers,
  which build identical data structures. PostgreSQL and Oracle do this. But the log describes which bytes changed in
  which disk blocks, tying replication to the storage format. If versions cannot be mixed, you cannot upgrade
  followers first and then fail over to them for a zero-downtime upgrade.
- **[[logical-log|Logical (row-based) log replication]].** A separate log describes changes per row: all column values
  for an insert, enough to identify the row for a delete (the primary key, or all old values without one), and the
  row identity plus new values for an update. A multi-row transaction emits several records and then a commit record.
  MySQL's binlog in row-based mode works like this. Decoupled from storage internals, it can stay backward
  compatible across versions or even storage engines. Being easy to parse, it also feeds external systems such as
  warehouses, caches and custom indexes: [[change-data-capture|change data capture]] (Chapter 11).
- **[[trigger-based-replication|Trigger-based replication]].** When you need flexibility, such as replicating only a
  subset of data, replicating to a different kind of database, or custom conflict resolution, move replication into the
  application. Tools like Oracle GoldenGate read the database log for you, or a trigger can record each change in a
  separate table for an external process to copy (Databus for Oracle, Bucardo for PostgreSQL). It costs more and is
  more fragile than built-in replication, but it is flexible.

## Diagram

Leader-based replication with one synchronous and one asynchronous follower.

```mermaid
sequenceDiagram
  participant C as Client
  participant L as Leader
  participant F1 as Follower 1 (sync)
  participant F2 as Follower 2 (async)
  C->>L: update profile picture
  L->>F1: replicate change
  L-)F2: replicate change
  F1-->>L: confirmed
  L-->>C: success
  Note over F2: applies the change later (lag)
```

## Trade-offs

| Choice | Gains | Costs |
| --- | --- | --- |
| Synchronous followers | Confirmed writes exist on at least two nodes | A slow or failed follower blocks all writes |
| Asynchronous followers | Leader never waits; works far away | Confirmed writes can be lost on leader failure; lag |
| Automatic failover | Fast recovery without a human | Wrong timeouts, split brain, lost writes |
| Statement-based log | Compact | Nondeterminism, ordering and side effects break it |
| WAL shipping | Exact copy, no extra log | Tied to storage format; upgrades may need downtime |
| Logical (row) log | Version-independent; feeds change data capture | A second log to write |
| Trigger-based | Flexible: subsets, other databases, custom logic | Overhead and fragility |

## In real systems

- PostgreSQL added built-in *logical* replication in version 10 (2017) alongside physical WAL shipping, and MySQL's
  default binlog format became row-based in 5.7.
- Many projects have moved from "master/slave" to "primary/replica" or "source/replica" wording; the mechanics are the
  same.
- Managed databases (Amazon RDS, Cloud SQL) offer read replicas and automatic failover, but they still document a
  possible loss of the last writes when replication is asynchronous.

## Pitfalls and misconceptions

- **"Asynchronous replication is durable once acknowledged."** Not if the leader dies before the followers receive the
  write.
- **"Make every follower synchronous for safety."** Any single slow node would stop all writes.
- **Copying data files to make a new follower.** You need a consistent snapshot plus its exact log position.
- **Trusting automatic failover blindly.** Split brain, discarded writes and false alarms from short timeouts are real.
- **Replicating with SQL statements naively.** `NOW()`, `RAND()` and triggers give different results on each replica.

## Interview angle

Asked how a database stays available when a node dies, walk through leader-based replication: writes to the
leader, the replication log, synchronous vs asynchronous followers (and semi-synchronous as the usual compromise),
then failover and what goes wrong (lost writes, split brain, timeouts). Knowing the log formats and that logical logs
power change data capture shows depth.

## Check yourself

<details><summary>Why is fully synchronous replication to every follower impractical?</summary>The leader must wait for every follower before confirming a write, so if any single follower crashes or slows down, all writes stop. In practice one follower is synchronous and the rest are asynchronous (semi-synchronous).</details>

<details><summary>Name three things that can go wrong during automatic failover.</summary>Any three of: unreplicated writes from the old leader are lost or discarded; reused keys cause inconsistency with other systems (the GitHub incident); split brain with two leaders accepting writes; a timeout that is too short triggers needless failovers under load, while one too long delays recovery.</details>

<details><summary>Why is logical (row-based) replication often preferred over WAL shipping?</summary>The WAL describes byte changes in disk blocks, tying replication to one storage format and version. A logical log describes row changes, so leader and followers can run different versions (enabling zero-downtime upgrades), and external systems can parse it for change data capture.</details>

## Read in the book

pp. 145–148 (Part II introduction: Distributed Data) and pp. 151–161 (chapter opening, Leaders and Followers,
through Implementation of Replication Logs).
