# Exercises

## Exercise 1: Break the network and tune a failure detector

**Goal:** see how [[network-congestion|queueing delay]] and packet loss confuse [[timeout|timeouts]], and compare a
fixed timeout with a [[phi-accrual-failure-detector|Phi Accrual detector]].

**Steps:**

1. With Docker, run three containers: two "nodes" that send heartbeats over UDP or HTTP every 100 ms to a "monitor".
2. Use `tc qdisc add dev eth0 root netem delay 20ms 15ms distribution normal loss 1%` inside one node to add variable
   delay and loss. Record heartbeat inter-arrival times for 10 minutes and plot the distribution (p50, p99, max).
3. Implement a fixed-timeout detector (declare dead after 300 ms of silence) and count false "dead" verdicts. Then
   briefly add a 2-second `netem` delay spike and count again.
4. Implement Phi Accrual: keep a sliding window of inter-arrival times, model them as a normal distribution, compute
   φ = −log10(P(no heartbeat for this long)) and suspect the node when φ > 8. Compare false positives and detection
   time when you really `docker stop` a node.
5. Make a "slow but alive" node by running a CPU hog in it. Show that the fixed detector declares it dead and discuss
   what would happen if its work were moved to the other node.

**Hints:** use a monotonic clock (`time.monotonic()`) for every measurement. `scipy.stats.norm.sf` or `math.erfc` gives
the tail probability for φ.

<details><summary>Solution outline</summary>

- Inter-arrival times have a long tail; the 300 ms fixed timeout produces false positives during spikes.
- Phi Accrual adapts to the observed jitter: fewer false positives under normal variance, while detection of a real
  stop is still quick.
- The CPU-starved node looks dead to a short timeout although it is alive: moving its load elsewhere is how
  [[cascading-failure|cascading failures]] start.

</details>

## Exercise 2: Clocks that lie

**Goal:** observe the difference between [[time-of-day-clock|time-of-day]] and [[monotonic-clock|monotonic]] clocks,
and watch [[last-write-wins|last write wins]] drop data when clocks [[clock-drift|drift]].

**Steps:**

1. On Linux, run `chronyc tracking` (or `timedatectl timesync-status`) and note the estimated offset and error.
2. In Python, measure a 1-second sleep with `time.time()` and with `time.monotonic()`. In a container with the
   `SYS_TIME` capability (or using `libfaketime`), step the wall clock back 5 seconds during the sleep and compare.
3. Simulate three replicas with LWW using each replica's clock, adding a configurable offset per replica (for example
   +0 ms, −30 ms, +5 ms). Have clients perform sequential read-modify-write increments via different replicas and
   count lost increments as the offset grows.
4. Replace timestamps with a [[logical-clock|logical clock]] (Lamport counter: `max(local, received) + 1`) and show
   that causally ordered increments are no longer lost. Then show that truly concurrent increments still need merging
   (siblings or a counter CRDT).
5. Implement a toy [[truetime|TrueTime]]: `now()` returns `[t − ε, t + ε]`. Implement commit-wait (sleep 2ε before
   acknowledging) and check that timestamps of causally dependent transactions never invert.

**Hints:** keep the replicas in one process with an artificial per-replica clock function so the experiment is
deterministic. `random.seed` makes runs repeatable.

<details><summary>Solution outline</summary>

- The wall-clock measurement goes negative or wrong when the clock is stepped; the monotonic one does not.
- With a replica 30 ms behind, increments made through it shortly after others are silently discarded by LWW.
- Lamport timestamps preserve causal order, so sequential increments survive; concurrent ones still conflict.
- Commit-wait with 2ε guarantees non-overlapping intervals; a larger ε directly increases write latency, which is why
  Spanner invests in GPS and atomic clocks.

</details>

## Exercise 3: Break a lock with a pause, then fence it

**Goal:** reproduce the [[process-pause|paused]] [[lease|lease]] holder bug and fix it with
[[fencing-token|fencing tokens]].

**Steps:**

1. Run etcd (or ZooKeeper) in Docker. Write a client that acquires a lease-based lock (an etcd lease with a 5-second
   TTL), then appends a line to a shared "file" held by a tiny HTTP storage service you write.
2. Start two clients. In client 1, after it checks that it holds the lock, simulate a pause: `kill -STOP <pid>` for 10
   seconds, then `kill -CONT <pid>`. Show that client 2 acquires the lock meanwhile and that both clients write: the
   file is "corrupted".
3. Add fencing: send the lock's etcd revision (the key's `create_revision` or `mod_revision`) as the token with every
   write. The storage service keeps the highest token seen and rejects lower ones. Repeat step 2 and show the paused
   client's write is rejected.
4. Write the properties as tests: uniqueness (no two grants share a token) and monotonic sequence. Then add a
   [[liveness-property|liveness]] check with a timeout: a client that does not crash eventually gets the lock. Kill
   the etcd leader in a three-node cluster and observe which property can be temporarily unmet.
5. Bonus: make one client "lie" by sending a huge fake token. Discuss why fencing does not defend against
   [[byzantine-fault|Byzantine]] clients, and what the storage service could do instead (authenticate tokens).

**Hints:** `etcdctl lease grant 5` and `etcdctl put --lease=<id>` are enough for a crude lock; the official
`etcd3` Python client or Go's `concurrency.Mutex` give you the revision directly.

<details><summary>Solution outline</summary>

- Without fencing, client 1 resumes believing it holds the lock and its write lands after client 2's: the classic
  HBase-style corruption.
- With fencing, storage sees token 34 before 33 and rejects 33; the check had to be in the resource.
- Losing the etcd leader blocks lock acquisition briefly (liveness), but uniqueness and ordering (safety) never break.
- A forged high token wins under fencing alone: fencing guards against honest mistakes, not malicious nodes.

</details>
