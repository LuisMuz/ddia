## Big idea

Reading from asynchronous followers scales reads, but followers lag behind the leader, so readers can see stale data.
"Eventually" the replicas agree: [[eventual-consistency|eventual consistency]] promises nothing about *when*. Three
anomalies matter in practice, each with a named guarantee that prevents it:
[[read-after-write-consistency|read-your-writes]], [[monotonic-reads|monotonic reads]] and
[[consistent-prefix-reads|consistent prefix reads]]. Do not pretend asynchronous replication is synchronous; design
for lag of minutes.

## Explanation

**Read scaling needs asynchronous followers.** Web workloads are mostly reads. With leader-based replication, writes go
through the leader but reads can go to any follower, so adding followers adds read capacity and puts replicas near
users. That only works asynchronously: synchronous replication to many followers would let any single failure block
all writes, and the more nodes, the likelier one is down.

**Eventual consistency.** A lagging follower returns outdated data, so the same query can give different answers on
the leader and a follower. If writes stopped, the followers would catch up, hence
[[eventual-consistency|eventual consistency]]. The term (coined by Terry et al., popularised by Werner Vogels) became a
NoSQL battle cry, but an asynchronously replicated relational database behaves the same way. "Eventually" is
deliberately vague: [[replication-lag|replication lag]] is usually a fraction of a second, but near capacity or during
network trouble it can reach seconds or minutes. Then the inconsistencies become real application problems.

**Anomaly 1: reading your own writes.** A user submits a comment (written to the leader), reloads, and the page is
served by a follower that has not received it yet. To the user, their data was lost. The fix is
[[read-after-write-consistency|read-after-write consistency]] (read-your-writes): a user always sees their *own*
updates after reloading, with no promise about other users' updates. Ways to implement it with a leader:

- Read anything the user may have modified from the leader, and the rest from followers. This works when you know
  without querying what a user can edit: on a social network, read your own profile from the leader and others' from
  followers.
- If users can edit almost anything, that would send most reads to the leader. Use other criteria instead: read from
  the leader for one minute after the user's last update, or avoid followers more than a minute behind.
- The client remembers the timestamp of its latest write, and the system serves its reads only from a replica that has
  caught up to it (otherwise another replica, or wait). The timestamp can be logical (such as a log sequence number) or
  a clock time, which then makes clock synchronisation critical (Chapter 8).
- With replicas in several datacenters, requests that must go to the leader have to be routed to the leader's
  datacenter.

*Across devices* (desktop browser and phone) it gets harder. The "last write" metadata must be centralised, because
one device does not know what the other did, and the devices may be routed to different datacenters (home broadband
vs mobile network), so you may need to send all of a user's devices to the same datacenter.

**Anomaly 2: time going backward.** A user refreshes and each request goes to a random replica. The first read, from a
fresh follower, shows a new comment; the second, from a laggier one, does not. The comment appears, then vanishes.
[[monotonic-reads|Monotonic reads]] prevent this: once a user has seen newer data, they never see older data in later
reads. It is weaker than [[linearizability|strong consistency]] but stronger than eventual consistency. A simple implementation sends each
user's reads to the same replica, for example chosen by a hash of the user ID, rerouting only if that replica fails.

**Anomaly 3: answers before questions.** Mr. Poons asks how far into the future Mrs. Cake can see; she answers "about
ten seconds". An observer whose copy of her words arrives through a fast path and his through a slow one sees the answer
before the question, a violation of causality. [[consistent-prefix-reads|Consistent prefix reads]] guarantee that
writes made in a certain order are read in that order. If the database applied all writes in one order this could
not happen, but partitioned databases (Chapter 6) often have no global ordering, so a reader can see some partitions
older and some newer. Solutions: write causally related data to the same partition (not always efficient), or track
causal dependencies explicitly (section 5.5).

**Living with lag.** Ask how the application behaves if lag grows to minutes or hours. If that is unacceptable,
provide a stronger guarantee such as read-after-write. Pretending asynchronous replication is synchronous causes
trouble later. Applications *can* add guarantees themselves (for example by reading some things from the leader), but
that code is complex and easy to get wrong. Ideally developers could trust the database to "do the right thing",
which is why transactions exist. Many distributed databases dropped transactions as too costly for performance and
availability, claiming eventual consistency is inevitable at scale. That is partly true but too simple; Chapters 7 and
9 and Part III build a more nuanced view.

## Diagram

Reading your own writes from a lagging follower: the user's update seems to vanish.

```mermaid
sequenceDiagram
  participant U as User
  participant L as Leader
  participant F as Follower (lagging)
  U->>L: insert comment
  L-->>U: ok
  L-)F: replicate (delayed)
  U->>F: reload page
  F-->>U: comment missing
  Note over U,F: read-after-write consistency would route this read to an up-to-date replica
```

## Trade-offs

| Guarantee | Prevents | Typical implementation | Cost |
| --- | --- | --- | --- |
| Eventual consistency | Permanent divergence only | Asynchronous followers | Arbitrary staleness |
| Read-after-write | Your own update seeming lost | Read own data from the leader; or wait for a replica past your last write | More load on the leader; cross-device metadata |
| Monotonic reads | Data disappearing on refresh | Pin each user to one replica | Rerouting when that replica fails; uneven load |
| Consistent prefix reads | Effects seen before causes | Causally related writes on one partition; dependency tracking | Limits on partitioning; tracking overhead |

## In real systems

- Many web frameworks let you route reads to replicas but "stick" a user to the primary for a short time after they
  write, the time-window approach to read-your-writes.
- MongoDB's causally consistent sessions carry the position of a client's last operation so later reads wait for a
  secondary that has applied it. In PostgreSQL you can build the same thing by comparing a replica's
  `pg_last_wal_replay_lsn()` with the log position of the user's last write: the logical-timestamp approach.
- Dashboards that alert on replica lag exist because "eventually" can stretch to minutes under load.

## Pitfalls and misconceptions

- **"Eventual consistency means a second or so."** There is no bound; lag can reach minutes under load or network
  trouble.
- **"Only NoSQL is eventually consistent."** Asynchronous followers of a relational database behave the same way.
- **Load-balancing reads randomly across replicas.** Users see data appear and disappear (non-monotonic reads).
- **Read-your-writes per device only.** A user editing on a laptop and checking on a phone can still miss their
  change.
- **Fixing lag ad hoc in application code.** It is subtle and error-prone; prefer guarantees from the database.

## Interview angle

When you propose read replicas to scale reads, expect "what about stale reads?" Name the anomalies and the guarantee
for each (read-your-writes, monotonic reads, consistent prefix), give a concrete implementation (read own profile
from the leader, pin users to a replica, logical timestamps), and mention cross-device and cross-datacenter wrinkles.

## Check yourself

<details><summary>What does read-after-write consistency guarantee, and what does it not?</summary>A user always sees their own updates after making them (for example after reloading the page). It promises nothing about seeing other users' updates promptly.</details>

<details><summary>How can monotonic reads be violated, and how is it usually fixed?</summary>Successive reads go to different replicas with different lag, so a newer value is followed by an older one. Routing each user's reads to the same replica (for example by hashing the user ID) prevents it.</details>

<details><summary>Why are consistent prefix reads mainly a problem in partitioned databases?</summary>A single database that applies writes in one order always shows a consistent prefix. With independent partitions there is no global order, so a reader can see a later write from one partition before an earlier, causally related write from another.</details>

## Read in the book

pp. 161–168 (Problems with Replication Lag: Reading Your Own Writes, Monotonic Reads, Consistent Prefix Reads,
Solutions for Replication Lag).
