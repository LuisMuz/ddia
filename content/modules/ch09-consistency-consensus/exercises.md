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
