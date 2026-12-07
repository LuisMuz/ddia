# Exercises

## Exercise 1: How much data moves?

**Goal:** measure what each [[rebalancing|rebalancing]] strategy costs when the cluster grows, and see
[[skew|skew]] and [[hot-spot|hot spots]] appear.

**Steps:**

1. In Python, generate 1,000,000 keys: half random user IDs and half sequential timestamps. Use a stable hash such as
   `hashlib.md5`, not the built-in `hash()` (it is randomised per process for strings, the book's warning about
   language hashes).
2. Place the keys with `hash mod N` for N = 10, then N = 11. Count the fraction of keys that change node.
3. Use a fixed number of partitions (1,000, each owning a range of hashes) assigned to 10 nodes. Add an 11th node that
   steals partitions evenly from the others. Count the keys that move and check the load per node.
4. Implement [[key-range-partitioning|key-range]] partitions with [[dynamic-partitioning|dynamic splitting]] at a
   maximum partition size. Insert the timestamp keys in order and plot writes per partition over time. Then lead the
   key with a random "sensor ID" and repeat.
5. Simulate a celebrity key receiving 20% of all writes. Show the hot partition, then split the key with a two-digit
   random suffix and measure write spread and the extra reads needed.

**Hints:** `int(hashlib.md5(k.encode()).hexdigest(), 16) % 2**32` gives a stable 32-bit hash. Use `bisect` on the
sorted partition boundaries to find a key's partition.

<details><summary>Solution outline</summary>

- mod N moves about 10/11 (≈ 91%) of keys when going from 10 to 11 nodes.
- With 1,000 fixed partitions, only about 1/11 (≈ 9%) of the data moves: the new node's fair share.
- Sequential timestamps send every write to the newest range partition; a sensor-ID prefix spreads them.
- The hot key overloads one partition regardless of hashing; a 100-way split spreads its writes, but each read of that
  key needs 100 lookups.

</details>

## Exercise 2: Local vs global secondary indexes

**Goal:** compare the read and write costs of [[local-index|local]] and [[global-index|global]] indexes, including
[[scatter-gather|scatter/gather]] tail latency.

**Steps:**

1. Model 8 partitions of car listings partitioned by listing ID; each listing has `color` and `make`.
2. Build a local index: each partition maps `color` and `make` values to its own listing IDs. Answer "red Fords" by
   querying all partitions in parallel. Give each partition a random latency (e.g. lognormal, with an occasional 10×
   slow one) and record the query latency as the maximum.
3. Build a global index partitioned by term (hash of `color:red`, `make:ford`). Answer the same query by contacting
   only the partitions for those two terms and intersecting the ID lists.
4. Count partitions touched per write in each design. Then make global index updates asynchronous with a delay and
   measure how often a search right after an insert misses the new listing.
5. Compare p50 and p99 query latency as you raise the partition count from 8 to 64.

**Hints:** use `random.lognormvariate` for latencies and `statistics.quantiles` for percentiles.

<details><summary>Solution outline</summary>

- Local index: one partition per write, but every query touches all partitions, and p99 grows with the partition
  count because the slowest partition decides ([[tail-latency-amplification|tail latency amplification]]).
- Global index: a query touches one partition per term, so its latency barely changes with the partition count, but a
  write touches up to one index partition per indexed field.
- Asynchronous index updates cause read-after-write misses proportional to the update delay.

</details>
