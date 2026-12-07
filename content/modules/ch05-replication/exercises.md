# Exercises

## Exercise 1: Watch replication lag happen

**Goal:** run a real leader and follower, create [[replication-lag|lag]], and reproduce the anomalies from section 5.2.

**Steps:**

1. With Docker, start a PostgreSQL primary and one streaming replica (asynchronous by default). Create a `comments`
   table.
2. In a loop, insert a row on the primary and immediately read it back from the replica. Count how often it is
   missing. Then slow the replica down (`pg_wal_replay_pause()`, or add network delay with `tc netem`) and count again.
3. Measure lag in two ways: compare `pg_current_wal_lsn()` on the primary with `pg_last_wal_replay_lsn()` on the
   replica, and compare `now()` with `pg_last_xact_replay_timestamp()`.
4. Implement [[read-after-write-consistency|read-your-writes]]: after each insert, remember the primary's LSN, and only
   read from the replica once its replay LSN has passed it (otherwise read from the primary).
5. Add a second replica with different lag, alternate reads between them, and show a
   [[monotonic-reads|monotonic reads]] violation. Fix it by pinning each simulated user to one replica.
6. Turn on synchronous replication (`synchronous_standby_names`), stop the replica, and try to write.

**Hints:** the Bitnami PostgreSQL images or the official image with a `pg_basebackup` step both work. Compare LSNs
with `pg_wal_lsn_diff()`.

<details><summary>Solution outline</summary>

- With a healthy replica the missing-read rate is small but non-zero; with replay paused it approaches 100%.
- The LSN-based check removes the anomaly without sending every read to the primary.
- Alternating between replicas with different lag makes comments appear and disappear; per-user pinning fixes it.
- With a synchronous standby down, commits hang: the cost of
  [[synchronous-replication|synchronous replication]].

</details>

## Exercise 2: Two leaders, one calendar

**Goal:** feel [[write-conflict|write conflicts]] and compare [[conflict-resolution|resolution strategies]].

**Steps:**

1. In Python, model two replicas of a calendar, each a dict from event ID to `{title, time, attendees}`, plus a list
   of outgoing changes. Each replica accepts local writes immediately (a leader).
2. Write a `sync(a, b)` that exchanges pending changes. While "offline", rename the same event differently on each
   replica, and add an attendee on one while deleting the event on the other.
3. Resolve with [[last-write-wins|last write wins]] (wall-clock timestamps). Then make one replica's clock 5 minutes
   fast and repeat. Which edits are lost?
4. Resolve instead by keeping all conflicting versions ("siblings") and returning them on read; write a small merge
   that unions attendees and asks the "user" (stdin) to pick a title.
5. Replace attendees with an add-wins set CRDT (track adds and removes with unique tags) and check that adding and
   removing different attendees concurrently converges on both replicas.

**Hints:** give each change an `(origin, counter)` ID so syncing is idempotent. For the CRDT, a removal deletes only
the tags it has seen, so a concurrent add with a new tag survives.

<details><summary>Solution outline</summary>

- LWW converges, but one rename is silently lost, and with a skewed clock the "later" write can be the earlier one.
- Keeping siblings loses nothing but pushes work onto the application or the user.
- The set CRDT merges concurrent adds and removes deterministically, so both replicas end with the same attendees,
  with no lost additions.
- Delete-vs-edit is the hardest case: decide explicitly whether an edit resurrects a deleted event.

</details>

## Exercise 3: A leaderless store with quorums and version vectors

**Goal:** build a small [[leaderless-replication|Dynamo-style]] store and see where [[quorum|quorums]] help and where
they do not.

**Steps:**

1. Simulate *n* = 3 replicas as Python objects with a `down` flag and a random delay. `put(key, value)` sends to all
   replicas and succeeds after *w* acks; `get(key)` waits for *r* replies and returns the value with the highest
   version.
2. Run 10,000 random reads and writes with *w* = *r* = 2 while replicas go up and down. Count stale reads. Repeat with
   *w* = *r* = 1 and with *w* = 3, *r* = 1, and record both staleness and failed operations.
3. Add [[read-repair|read repair]] to `get`, then a background [[anti-entropy|anti-entropy]] task. Compare how long a
   rarely read key stays stale with each.
4. Add a [[sloppy-quorum|sloppy quorum]] with two extra "neighbour" nodes and [[hinted-handoff|hinted handoff]]. Show a
   read that misses a successful write during a partition.
5. Replace the single version with [[version-vector|version vectors]] (a dict replica → counter). Let two clients
   write the same key through different replicas and keep [[siblings]]; merge them with a union plus tombstones.

**Hints:** use `random.seed` so runs are reproducible. Comparing version vectors: A ≤ B if every counter in A is ≤ the
one in B; if neither ≤ the other, they are concurrent.

<details><summary>Solution outline</summary>

- *w* = *r* = 2 rarely reads stale data but fails when two replicas are down; *w* = *r* = 1 is always available but
  often stale; *w* = 3 makes every write fail while any replica is down.
- Read repair fixes hot keys quickly but leaves cold keys stale until anti-entropy runs.
- With a sloppy quorum, writes succeed during partitions, but reads from home nodes miss them until handoff.
- Version vectors detect the concurrent writes, so nothing is lost; without tombstones, union merges resurrect removed
  items.

</details>
