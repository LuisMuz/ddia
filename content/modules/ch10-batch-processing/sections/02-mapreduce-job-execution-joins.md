## Big idea

[[mapreduce|MapReduce]] is Unix tools spread across thousands of machines. A job reads files from a
[[distributed-filesystem|distributed filesystem]], a [[mapper|mapper]] extracts a key and value from each record, the
framework sorts and groups everything by key (the [[shuffle|shuffle]]), and a [[reducer|reducer]] processes all values
for one key at a time. Because the key decides where a value goes, the same mechanism implements grouping and joins
over whole datasets without indexes or network lookups. When you know more about how the inputs are laid out, joins
can skip the sort entirely and run in the mappers.

## Explanation

**Distributed filesystems.** Like a Unix process, a MapReduce job takes inputs and produces outputs without modifying
the input or causing other side effects. Output files are written once, sequentially. Instead of stdin and stdout, jobs
read and write a distributed filesystem: HDFS in Hadoop (an open source reimplementation of the Google File System),
or alternatives such as GlusterFS and QFS. Object stores such as Amazon S3 and Azure Blob Storage are similar, except
that HDFS can schedule computation on the machine holding the data, whereas object stores keep storage and compute
apart.

- HDFS is [[shared-nothing-architecture|shared-nothing]]: a daemon on each machine serves its local disks over an
  ordinary datacentre network, and a central *NameNode* tracks which blocks live where, so all the disks form one large
  filesystem. Shared-disk storage (NAS, SAN), by contrast, needs a central appliance and often special hardware.
- To survive machine and disk failures, blocks are replicated, either as full copies (as in Chapter 5) or with
  [[erasure-coding|erasure coding]] such as Reed–Solomon, which recovers lost data with less storage overhead. It is
  like RAID, but across machines over a normal network. Erasure coding gives up locality, because reading a file means
  combining data from several machines.
- HDFS scaled to tens of thousands of machines and hundreds of petabytes, because commodity hardware and open source
  software made storage much cheaper than dedicated appliances.

**A job in four steps.** MapReduce follows the shape of the log-analysis pipeline:

1. Read the input files and split them into records (one log line each).
2. Call the [[mapper|mapper]] on each record to extract a key and value (the URL, with an empty value), like
   `awk '{print $7}'`.
3. Sort all key-value pairs by key, like the first `sort`.
4. Call the [[reducer|reducer]] on the sorted pairs; equal keys are adjacent, so it can combine them without much state,
   like `uniq -c`.

You write only steps 2 and 4; an input format parser does step 1, and the sort in step 3 is implicit. A mapper is
called once per input record, may emit any number of key-value pairs, and keeps no state between records. The reducer
receives a key and an iterator over all values with that key. A second sort, such as ranking URLs by count, needs a
second job that reads the first job's output. So the mapper prepares data for sorting and the reducer processes sorted
data.

**Distributed execution.** The difference from a Unix pipeline is that MapReduce parallelizes across machines without
you writing any parallel code, because mappers and reducers handle one record at a time and never choose where data
comes from or goes.

- Parallelism comes from [[partitioning|partitioning]]: each file or block in the input directory is a separate
  partition handled by its own map task. The scheduler tries to run each map task on a machine holding a replica of its
  block, if that machine has spare CPU and memory. This is *putting the computation near the data*
  ([[data-locality|data locality]]), and it saves copying input over the network. The framework copies the job's code
  (for example, JAR files) to those machines first.
- The number of reduce tasks is chosen by the job author. Each mapper partitions its output by a hash of the key
  ([[hash-partitioning|hash partitioning]]), so all pairs with one key reach the same reducer, and writes each
  partition as a sorted file on its local disk, much as an SSTable is built.
- When a mapper finishes, reducers fetch their partition's sorted files from it. Partitioning by reducer, sorting, and
  copying the partitions is the [[shuffle|shuffle]], a misleading name, since nothing is random.
- Each reducer merges the sorted files it received, keeping the order, so records with equal keys from different
  mappers end up adjacent. It is called once per key with an iterator, which may cover more records than fit in memory,
  and it writes its output to the distributed filesystem, usually with one replica on its own disk and the others
  elsewhere.

**Workflows.** One job can count page views per URL but cannot also rank them, so jobs are chained into
*workflows*: one job writes a directory and the next reads it. Hadoop itself knows nothing of this; they are
independent jobs wired by directory name. That is less like a Unix pipe (a small in-memory buffer) and more like writing
each command's output to a temporary file. A job's output only counts once the job succeeds (partial output of a failed
job is discarded), so a job can start only when the jobs producing its inputs have finished. Workflow schedulers such as
Oozie, Azkaban, Luigi, Airflow and Pinball manage these dependencies; workflows of 50 to 100 jobs are common for
recommendation systems, and different teams often read each other's outputs. Higher-level tools (Pig, Hive, Cascading,
Crunch, FlumeJava) generate and wire multi-stage workflows automatically.

**Joins in batch jobs.** A record often refers to another: a foreign key, a document reference, a graph edge. Code
that needs both sides needs a [[join|join]], and denormalization reduces joins but rarely removes them. A database
looks up a few records through an index; MapReduce has no indexes and reads every input file completely, a full table
scan. That would be absurd for fetching a few records, but in analytics you usually aggregate over most of the data, and
scanning in parallel is reasonable. A batch join therefore means resolving *every* occurrence of an association across
the dataset at once (the book's joins are equi-joins, matching on equal values).

- *Example.* Activity events (clickstream data) carry only a user ID; profiles with dates of birth live in a users
  database, as in a [[star-schema|star schema]] where the events are the fact table and users a dimension. To find which
  pages are popular with which age group, the two must be joined.
- Querying the remote user database for each event would be slow (throughput bound by round trips, caches only as good
  as the key distribution), could overwhelm the database, and would make the job nondeterministic because the database
  keeps changing. Batch throughput needs the work to be local to one machine.
- Better: copy the user database into the distributed filesystem (for example, through an [[etl|ETL]] process from a
  backup) and let MapReduce bring matching records together.

**Reduce-side sort-merge joins.** In a [[reduce-side-join|reduce-side join]], one set of mappers reads the events
(key: user ID, value: event) and another reads the users (key: user ID, value: date of birth). Partitioning and sorting
put a user's record and all of their events next to each other in one reducer's input. With a
[[secondary-sort|secondary sort]], the reducer sees the user record first and then the events in timestamp order. It
holds the date of birth in a local variable and emits (URL, viewer age) for each event; later jobs can compute age
distributions per URL. Only one user record is in memory at a time and there are no network requests. This is a
[[sort-merge-join|sort-merge join]]: mapper output is sorted by key, and reducers merge the sorted lists from both
sides.

**Bringing related data together.** You can read the mappers as sending messages: the key is the destination address,
and every pair with that key is delivered to the same reducer call. MapReduce thereby separates the network
communication (getting data to the right machine) from the application logic (processing it once there), unlike
application code that queries a database deep inside its logic. Since the framework handles all communication, it also
hides [[partial-failure|partial failures]]: a failed task is simply retried.

**GROUP BY and sessionization.** Grouping uses the same pattern: make the mappers emit the grouping key, and each group
arrives at one reducer, which can count it, sum a field, or keep the top *k*. Grouping and joining look almost the same
in MapReduce. [[sessionization|Sessionization]] groups all events of one user session (keyed by a session cookie or
user ID) to reconstruct what the user did, for example to evaluate an A/B test; it is needed because a user's events are
scattered across many web servers' logs.

**Handling skew.** "All records with a key go to one place" fails when one key has huge amounts of data: a celebrity
with millions of followers is a *linchpin object* or *hot key*. One reducer then does far more work than the rest
([[skew|skew]], or a [[hot-spot|hot spot]]), and since a job is done only when its slowest task is, later jobs wait for
it.

- Pig's *skewed join* first runs a sampling job to find hot keys. In the real join, records for a hot key go to one of
  several reducers chosen at random, and the other input's records for that key are replicated to all of them. Work
  spreads out at the cost of copying one side (the same trick as randomizing hot keys in a partitioned database).
- Crunch's *sharded join* is similar but needs the hot keys named explicitly.
- Hive records hot keys in table metadata, stores their records in separate files, and joins them with a map-side join.
- For grouping with a hot key, aggregate in two stages: the first job sends records to random reducers that each
  pre-aggregate a subset, and a second job combines the partial results into one value per key.

**Map-side joins.** Reduce-side joins assume nothing about the inputs, since the mappers prepare everything, but
sorting, copying to reducers and merging are expensive, and data may hit disk several times. If you *can* assume
things about the inputs, a [[map-side-join|map-side join]] uses a cut-down job with no reducers and no sorting: each
mapper reads one input block and writes one output file.

- *[[broadcast-hash-join|Broadcast hash join]].* When joining a large dataset with one small enough for memory, each
  mapper first loads the small input (say, the users) into a hash table, then scans its block of the large input (the
  events) and looks up each user ID. "Broadcast" because every mapper reads the whole small input; "hash" for the hash
  table. Pig calls it a replicated join and Hive a MapJoin; Cascading, Crunch and Impala use it too. Instead of memory,
  the small input can sit in a read-only index on local disk, kept fast by the page cache.
- *[[partitioned-hash-join|Partitioned hash join]].* If both inputs are partitioned the same way (same number of
  partitions, same key, same hash function), say by the last digit of the user ID, mapper 3 loads only the users ending
  in 3 and scans only the events for those users. Each hash table is smaller. This holds naturally when earlier jobs
  produced the inputs with that grouping. Hive calls these *bucketed map joins*.
- *[[map-side-merge-join|Map-side merge join]].* If both inputs are partitioned the same way *and* sorted by the key,
  memory no longer matters: a mapper reads both files in key order and matches records, exactly as a reducer would.
  The previous job could have done the join in its reduce phase, but a separate map-only job makes sense when the sorted,
  partitioned datasets serve other purposes too.

**Joins and the shape of the output.** A reduce-side join's output is partitioned and sorted by the join key; a
map-side join's output is partitioned and sorted like its large input, since there is one map task per block of it.
Map-side joins also need you to know the physical layout of the data (number of partitions and the keys used for
partitioning and sorting), not just its format and directory. Hadoop keeps that metadata in HCatalog and the Hive
metastore.

## Diagram

A reduce-side sort-merge join: mappers key both inputs by user ID, the shuffle brings matching keys together, and the
reducer merges them.

```mermaid
flowchart LR
  E["Activity events"] --> ME["Mapper: key = user ID"]
  U["User profiles"] --> MU["Mapper: key = user ID"]
  ME --> SH["Shuffle: partition by hash of key, sort"]
  MU --> SH
  SH --> R["Reducer: profile first, then events"]
  R --> O["URL, viewer age"]
```

## Trade-offs

| Join | Assumes about the inputs | Cost |
| --- | --- | --- |
| Reduce-side sort-merge | Nothing | Sort, shuffle and merge; data may hit disk several times |
| Broadcast hash | One input fits in each mapper's memory (or local index) | Every mapper reads the whole small input |
| Partitioned hash | Both inputs partitioned identically by the join key | Only one partition of each input per mapper |
| Map-side merge | Partitioned identically and sorted by the key | Sequential merge; no memory limit |

## In real systems

- Hadoop MapReduce mappers and reducers are Java classes; Hadoop Streaming lets any executable that reads stdin and
  writes stdout act as one, which is the Unix connection made literal. MongoDB and CouchDB used JavaScript map and
  reduce functions.
- Apache Airflow, Luigi and Oozie schedule workflows by dependencies between jobs, and a downstream job starts only
  after its inputs are complete.
- Spark SQL and Hive pick between broadcast and shuffle (sort-merge) joins based on table sizes, and Hive's bucketed
  tables enable partitioned map joins.
- HDFS supports erasure coding policies such as Reed–Solomon (6,3), which store data with 50% overhead instead of the
  200% of three full replicas.

## Pitfalls and misconceptions

- **"The shuffle randomizes data."** It partitions by key hash and sorts; nothing is random.
- **Calling a remote database from inside a mapper.** It is slow, can overload the database, and makes the job
  nondeterministic.
- **Ignoring hot keys.** A single celebrity key can make one reducer the bottleneck of the whole workflow.
- **Using a map-side join without checking the layout.** Different partition counts or hash functions silently break
  partitioned joins.

## Interview angle

Walk through a MapReduce job end to end: block-sized map tasks placed near their data, hash partitioning of mapper
output, local sorting, the shuffle, merging and the reducer call per key. Then compare join strategies: when you would
use a sort-merge join, a broadcast hash join or a partitioned join, and how you would handle a skewed key.

## Check yourself

<details><summary>Why does a reduce-side join need no network requests from the reducer?</summary>The mappers key both inputs by the join key, and partitioning and sorting deliver all records for that key, from both sides, to one reducer call. The reducer only merges what it was given.</details>

<details><summary>When can you use a broadcast hash join?</summary>When one input is small enough for every mapper to load it entirely into an in-memory hash table (or a local read-only index). Each mapper then scans its block of the large input and looks up matches.</details>

<details><summary>How can you spread the work for a hot key?</summary>Send its records to several randomly chosen reducers and replicate the other input's matching records to all of them (Pig's skewed join), or aggregate in two stages: random reducers first, then a second job that combines the partial results.</details>

## Read in the book

pp. 397–411 (MapReduce and Distributed Filesystems, MapReduce Job Execution, Reduce-Side Joins and Grouping, Map-Side
Joins).
