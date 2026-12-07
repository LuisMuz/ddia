# Exercises

## Exercise 1: Catch a non-linearizable history

**Goal:** record real histories of a replicated [[register|register]], check them for
[[linearizability|linearizability]], and see how strict quorums and partitions break it.

**Steps:**

1. Simulate three replicas in Python (asyncio), each storing `(value, version)`. A writer sends `write(x, v)` to all
   replicas with random per-message delays; readers query *r* = 2 replicas and return the highest-version value.
   Record every operation as `(client, op, value, start_time, end_time)`.
2. Write a brute-force linearizability checker for a single register: search for an ordering of operations that
   respects real time (if A ended before B started, A comes first) and in which every read returns the latest
   preceding write. Keep histories small (10–12 operations).
3. With *w* = 3, *r* = 2 and large delay variance, run many trials until the checker finds a violation. Draw it as a
   timeline: reader A sees the new value, then reader B, starting later, sees the old one.
4. Add synchronous read repair (the reader writes the newest value back to its quorum before returning) and a
   read-before-write step for writers. Re-run and confirm that violations disappear, then measure the added latency.
5. Optional: run a three-node etcd cluster in Docker, use `iptables` or `docker network disconnect` to isolate one
   node, and show that it refuses linearizable reads (`etcdctl get --consistency=l`) while serializable reads
   (`--consistency=s`) still return possibly stale data: the [[cap-theorem|CAP]] choice in practice.

**Hints:** time-stamp with `time.monotonic()` in one process so the "global clock" assumption holds. Porcupine (Go)
and Knossos (Clojure) are production checkers if you want to compare.

<details><summary>Solution outline</summary>

- Without synchronous read repair, w + r > n still yields stale reads after a newer value was already returned.
- Synchronous read repair plus read-before-write removes the anomaly for reads and writes, at the cost of extra round
  trips; compare-and-set would still need consensus.
- The isolated etcd member cannot serve linearizable reads (it cannot confirm it has the latest data without a
  majority), but serializable reads stay available and may be stale.

</details>

## Exercise 2: Lamport clocks and a log-based username service

**Goal:** see why [[lamport-timestamp|Lamport timestamps]] order events but cannot make immediate decisions, and
build uniqueness on [[total-order-broadcast|total order broadcast]] instead.

**Steps:**

1. Simulate three nodes and two clients exchanging messages with random delays. Give each node a Lamport clock
   (`counter = max(counter, received) + 1`) and log every event as `(timestamp, node, description)`.
2. Create causal chains (a client reads from node 2, then writes to node 1) and check that each effect has a larger
   timestamp than its cause. Then add concurrent writes and show that the timestamps order them but cannot tell you
   they were concurrent. Add a version vector alongside to detect concurrency.
3. Implement "lowest timestamp wins" for username claims. Have two clients claim the same name on different nodes
   at once and show that each node, deciding immediately, may accept its own claim.
4. Replace it with a log: a single sequencer process (or a Kafka topic with one partition) that appends claims in
   order. Each node reads the log and accepts a claim only once its own claim is delivered and is the first for that
   name. Show that all nodes agree.
5. Serve reads from each node's local state and demonstrate a stale read (sequential, not linearizable). Fix it by
   sequencing reads through the log.

**Hints:** with Kafka, `kafka-console-producer` and `kafka-console-consumer` on a one-partition topic are enough. A
`asyncio.Queue` with a single consumer that fans out to node queues also works as a toy sequencer.

<details><summary>Solution outline</summary>

- Lamport timestamps respect every causal chain, but concurrent writes get an arbitrary order, and only version
  vectors reveal the concurrency.
- Deciding uniqueness immediately from timestamps lets two nodes both accept the name; waiting for all nodes would
  block on any failure.
- With a log, every node sees the same first claim, so decisions agree. The sequencer is now the single point of
  failure: making it fault-tolerant is consensus (section 9.7).
- Local reads lag the log; reading through the log makes them linearizable at the cost of a round trip.

</details>

## Exercise 3: Strand a two-phase commit, then let Raft elect a leader

**Goal:** experience an [[in-doubt-transaction|in-doubt transaction]] holding locks under
[[two-phase-commit|two-phase commit]], and compare it with a [[consensus|consensus]] system that keeps making
progress.

**Steps:**

1. Start two PostgreSQL containers with `max_prepared_transactions = 10`. Write a tiny Python coordinator: begin a
   transaction on each database (move 100 from an account on db1 to one on db2), run `PREPARE TRANSACTION 'tx42'` on
   both, append "commit tx42" to a local log file, then run `COMMIT PREPARED 'tx42'` on each.
2. Kill the coordinator right after it commits on db2 but before db1. On db1, inspect `pg_prepared_xacts` and try to
   update the locked row from another session: it blocks. Restart db1 and show that the prepared transaction and its
   locks survive.
3. Write the recovery routine: read the coordinator log and finish `tx42` on db1 with `COMMIT PREPARED`. Then delete
   the log and act as the administrator: decide the outcome by inspecting both databases.
4. Start a three-node etcd cluster. Use `etcdctl elect` (or a small client using an election API) so that three
   "workers" compete for leadership. Kill the leader's etcd node and the leader process and watch a new leader take over.
   Watch the Raft term (`etcdctl endpoint status -w table`) increase with each election.
5. Partition one etcd member (`docker network disconnect`) and show that the two-node majority keeps accepting writes
   while the isolated member cannot. Reconnect it and confirm it catches up.

**Hints:** use `psycopg` with autocommit off; `PREPARE TRANSACTION` ends the session's transaction, and any session
can later run `COMMIT PREPARED`. etcd's term appears as `RAFT TERM` in `endpoint status`.

<details><summary>Solution outline</summary>

- After the coordinator crash, db1's prepared transaction keeps its row locks, even across a restart, until someone
  commits or rolls it back: 2PC blocks.
- With the log, recovery is mechanical. Without it, the administrator must infer the outcome from the other
  participant (db2 committed, so commit db1).
- etcd elects a new leader with a higher term within a few election timeouts; the majority side of a partition keeps
  working, the minority cannot write, and safety is never violated.

</details>
