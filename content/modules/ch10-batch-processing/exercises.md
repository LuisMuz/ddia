# Exercises

## Exercise 1: Sort versus hash on a log too big for memory

**Goal:** see why [[batch-processing|batch]] aggregation by sorting scales past memory while an in-memory hash table
does not, and practise the [[unix-philosophy|Unix]] habits of composable, inspectable pipelines.

**Steps:**

1. Write a small generator that prints synthetic nginx-style access-log lines: client IP, timestamp, request line,
   status, size, referrer and user agent. Make two files of a few GB each: one with 1,000 distinct URLs, and one with
   tens of millions of distinct URLs (append a random ID to each path).
2. Find the top five URLs with the pipeline `awk '{print $7}' | sort | uniq -c | sort -r -n | head -n 5`. Time it on
   both files. Then cut the pipeline after each stage and pipe it into `head` or `less` to check its output.
3. Write the same report as a Python script with a `dict` of counters (or `collections.Counter`). Time it on both
   files while watching memory (`/usr/bin/time -v` reports the maximum resident set size).
4. Limit the memory available: run the script under `ulimit -v` or in a container with a small `--memory`, and give
   `sort` a small buffer (`sort -S 200M`). Watch `sort` write temporary files (`-T` sets the directory) while the
   script fails or slows down badly.
5. Extend the pipeline without changing any existing stage: drop CSS and image requests, then count by client IP
   instead of URL. Add a stage of your own, such as a script that turns the user agent into a browser family. It should
   read stdin and write stdout.

**Hints:** set `LC_ALL=C` for byte-order sorting, which is much faster. `sort --parallel=N` uses several cores.
Compare `sort | uniq -c` with `awk '{c[$7]++} END {for (u in c) print c[u], u}'`, which is the hash-table approach
inside awk.

<details><summary>Solution outline</summary>

- With 1,000 distinct URLs, the hash table is tiny and usually faster than sorting every line.
- With tens of millions of distinct URLs, the working set grows with the number of distinct keys. The script runs out of
  memory, while `sort` spills sorted runs to disk and merges them, so the pipeline finishes, limited mainly by disk
  reads.
- Each stage could be inspected and swapped without touching the others, because they share one interface (lines of
  text on stdin and stdout).

</details>

## Exercise 2: A mini MapReduce with joins, a hot key and versioned outputs

**Goal:** build the moving parts of [[mapreduce|MapReduce]] yourself: [[mapper|mappers]], the [[shuffle|shuffle]]
and [[reducer|reducers]]. Use them to compare a [[sort-merge-join|sort-merge join]] with a
[[broadcast-hash-join|broadcast hash join]], fix [[skew|skew]] from a hot key, and publish outputs in a way that
supports [[human-fault-tolerance|human fault tolerance]].

**Steps:**

1. Generate `users.csv` (user ID and date of birth, about 1 million rows) and `events/` (several files of
   `user_id,timestamp,url`, about 50 million rows in total). Give one user 20% of all events: that user is the hot key.
2. Write a framework in Python with `multiprocessing`. Run one map task per input file. Partition the mapper output by
   `hash(key) % R` into sorted spill files on local disk. Then run *R* reduce tasks, each merging its sorted files
   (`heapq.merge`) and calling `reduce(key, values_iterator)`. Write each reducer's output to `out/<job>/part-<r>`.
3. Implement the reduce-side join: tag records as `user` or `event`, and use a composite sort key `(user_id, tag,
   timestamp)` so the user record comes first (the secondary sort). Output `(url, age)`. A second job computes the age
   distribution per URL.
4. Implement a broadcast hash join as a map-only job: each mapper loads `users.csv` into a dict and scans its events
   file. Compare running time and peak memory with step 3. Then make `users.csv` too large for memory and watch it fail.
5. Measure the time of each reduce task in step 3 to make the hot key visible. Fix the hot key in two ways: sample to
   find it, then send its events to *k* random reducers and replicate its user record to all of them; and, for the
   counting job, aggregate in two stages (random reducers first, then a combining job).
6. Publish job outputs to `out/<job>/v<N>/` and repoint a `current` symlink with an atomic rename
   (`os.replace` on a temporary link). Deploy a buggy reducer, notice the bad output, and roll back by repointing the
   link. Kill a map task partway through and check that rerunning only that task gives identical output.

**Hints:** Python's built-in `hash` of strings is randomized per process, so set `PYTHONHASHSEED=0` or use `zlib.crc32`
for partitioning. Keep tasks deterministic (no wall-clock time or randomness in their output) so retries are safe. For
the random spreading in step 5, seed the choice per record.

<details><summary>Solution outline</summary>

- The reduce-side join works whatever the input sizes and holds one user record at a time, but it pays for the sort,
  the spill files and the merge. The broadcast join is much faster while the users fit in memory, and fails when they
  do not.
- Without the fix, one reducer takes most of the time and the job waits for it. Spreading the hot key cuts the longest
  task at the cost of replicating the user record. Two-stage aggregation turns one huge group into several small ones.
- Because inputs are never modified and outputs are new directories, a retried task reproduces its output exactly, and
  a bad release is undone by switching a symlink, not by repairing data.

</details>

## Exercise 3: Materialize, pipeline, recompute, and run PageRank as supersteps

**Goal:** feel the difference between [[materialization|materialized]] MapReduce-style stages and a
[[dataflow-engine|dataflow engine]], see why recomputation needs deterministic operators, and implement
[[pagerank|PageRank]] in the [[bulk-synchronous-parallel|Pregel]] style.

**Steps:**

1. Install PySpark locally (`pip install pyspark`, Java 17 or later). Take the events and users data from Exercise 2.
   Write the age-by-URL workflow twice: as three stages that each write Parquet output and are read back by the next,
   and as one DataFrame job. Compare running time and the stages in the Spark UI (`http://localhost:4040`).
2. Run `explain()` on the single-job version. Find the join strategy (`BroadcastHashJoin` or `SortMergeJoin`), then
   change `spark.sql.autoBroadcastJoinThreshold` or add a `broadcast()` hint and watch the plan and the timing change.
3. Add a sampling step with `rand()` and no seed, cache nothing, and force recomputation (for example by unpersisting and
   recounting, or by killing the local executor mid-job). Compare the results of two computations of the same stage.
   Then use `rand(seed=42)` or a hash of the user ID and show that the results become stable.
4. Download a small public web graph (for example a SNAP dataset with a few hundred thousand edges). Implement PageRank
   as supersteps in plain Python: each vertex keeps its rank in memory, sends `rank / out_degree` along its out-edges,
   and updates to `0.15 / N + 0.85 * sum(incoming)`. Stop when the total change falls below a threshold.
5. Implement the same algorithm on Spark (DataFrames or GraphFrames) and compare running times and the number of
   iterations with the single-threaded version. Record how many bytes are shuffled per iteration in the Spark UI.

**Hints:** use `spark.sparkContext.setCheckpointDir` and `checkpoint()` to cut a long iterative lineage. In step 4, count
the vertices that sent no messages in each superstep, since that is the work Pregel skips. Keep the graph small enough
to run on a laptop.

<details><summary>Solution outline</summary>

- The materialized version writes and re-reads every intermediate dataset and runs its stages strictly one after
  another. The single job skips those writes, can fold stages together, and is usually several times faster.
- The optimizer broadcasts the small users table under the threshold and falls back to a sort-merge join above it.
- Unseeded sampling changes on recomputation, so totals drift; with a seed or a hash-based sample they are identical.
- On a graph that fits in memory, single-threaded PageRank is often as fast as or faster than local Spark, because
  each Spark iteration shuffles messages and adds per-iteration overhead. The COST argument, made concrete.

</details>
