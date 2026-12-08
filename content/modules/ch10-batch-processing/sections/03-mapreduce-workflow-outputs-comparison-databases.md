## Big idea

A batch workflow is neither OLTP nor an analytic report: its output is usually another data structure, such as a
search index or a read-only database, built as fresh immutable files and swapped in whole. Treating inputs as immutable
and avoiding side effects buys [[human-fault-tolerance|human fault tolerance]]: if a bug corrupts the output, fix the
code and rerun. Compared with MPP databases, Hadoop accepts any data format and any processing model, and it retries
individual tasks because it was designed for clusters where low-priority work is often
[[preemption|preempted]].

## Explanation

**What the output is for.** [[oltp|OLTP]] queries look up a few records by key to show a user; analytic queries scan
many records and produce a report for an analyst. Batch processing is closer to analytics because it scans large
inputs, but a MapReduce workflow is not a SQL query, and its output is usually not a report.

**Building search indexes.** Google's original use of MapReduce was building its search index, as a workflow of 5 to 10
jobs (Google later moved away from it, but Hadoop remained a good way to build Lucene and Solr indexes). A full-text
index maps each keyword to a [[postings-list|postings list]] of document IDs (plus ranking, spelling and synonym data in
practice). For a fixed document set, mappers split the documents into partitions, one reducer writes the index
for each partition, and the resulting files land in the distributed filesystem; such document-partitioned indexes parallelize very
well. The files are read-only, so they are immutable once written.

- When documents change, you can rerun the whole workflow and replace the old index files wholesale. That is expensive
  if little changed, but very easy to reason about: documents in, indexes out.
- Or you can index incrementally, as Lucene does by writing new segments and merging them in the background (Chapter 11
  covers incremental processing).

**Key-value stores as output.** Batch jobs also build machine learning systems (spam filters, anomaly detection, image
recognition) and recommendations (people you may know, related products). The result is typically a database queried
by the web application, by user ID or product ID, and that application runs outside the Hadoop cluster.

- Writing to the production database from inside mappers or reducers, one record at a time, is a bad idea. A network
  request per record is orders of magnitude slower than batch throughput, even with batching. Many tasks writing at
  batch rates can overwhelm the database and hurt its queries, causing problems elsewhere. And it breaks MapReduce's
  all-or-nothing guarantee: a successful job's output normally reflects every task running exactly once, even with
  retries, and a failed job leaves no output, but external writes are visible side effects, exposed to partial jobs,
  task retries and speculative execution.
- Better: build a brand-new database *inside* the job, write it as files to the output directory, and bulk-load the
  immutable files into read-only servers. Voldemort, Terrapin, ElephantDB and HBase bulk loading support this. It suits
  MapReduce, because extracting a key and sorting by it is most of the work of building an index, and read-only files
  need simple structures (no [[write-ahead-log|write-ahead log]]).
- Voldemort keeps serving the old files while the new ones are copied to local disk, then atomically switches to them.
  If anything goes wrong, it switches back, since the old files are still there and unchanged.

**The philosophy of batch outputs.** Like Unix tools, a job reads its input, leaves it unchanged, completely replaces
any previous output, and has no other side effects. That is good for performance and much better for maintenance:

- *Recoverable bugs.* If buggy code produces bad output, roll back the code and rerun, or switch back to the old output
  kept in another directory. A database with read-write transactions cannot do that: rolling back the code does not
  repair data it already wrote. Recovering from buggy code is called [[human-fault-tolerance|human fault tolerance]].
- *Faster development.* Minimizing irreversibility makes mistakes cheap, so teams can move faster.
- *Safe retries.* A failed map or reduce task is rescheduled on the same input. A bug keeps failing and eventually fails
  the job; a transient fault is tolerated. Retrying is safe only because inputs are immutable and failed tasks' output is
  discarded.
- *Reuse.* The same files feed many jobs, including monitoring jobs that compare an output with the previous run's.
- *Logic separate from wiring.* Jobs do not hard-code their input and output directories, so one team can write a job
  that does one thing well while others decide where and when to run it.

Unlike Unix's untyped text, Hadoop usually avoids low-value parsing with structured formats such as [[avro|Avro]] and
Parquet ([[column-oriented-storage|column-oriented]]), which give efficient schema-based encoding and schema evolution.

**Hadoop versus MPP databases.** Hadoop is roughly a distributed Unix: HDFS is the filesystem and MapReduce an odd
process that always runs `sort` between map and reduce. The parallel join and processing algorithms were not new:
[[mpp|MPP]] databases such as Gamma, Teradata and Tandem NonStop SQL had them over a decade earlier. The difference is
that MPP databases run analytic SQL on a cluster, whereas MapReduce plus a distributed filesystem is closer to a
general-purpose operating system that runs arbitrary programs.

- *Diversity of storage.* Databases make you fit data to a model; files are just bytes in any model and encoding: rows,
  text, images, video, sensor readings, feature vectors, genomes. Hadoop made it possible to dump data first and decide
  how to process it later, while MPP databases need careful up-front modelling and import into a proprietary format. In
  practice, making data available quickly, even in a raw and awkward form, is often worth more than designing the ideal
  model first. Collecting raw data from across an organization in one place enables joins between previously separate
  datasets, like a [[data-warehouse|data warehouse]] but faster to fill; this is the [[data-lake|data lake]] (or
  enterprise data hub). Interpreting the data becomes the consumer's job ([[schema-on-read|schema-on-read]]), which
  helps when producers and consumers are different teams, and since there may be no single ideal model, raw data allows
  several views: the *sushi principle*, "raw data is better". Hadoop is often used for [[etl|ETL]]: dump raw data,
  clean and transform it with MapReduce, and load it into an MPP warehouse. Modelling still happens, but as a separate
  step from collection.
- *Diversity of processing models.* MPP databases are monolithic and tightly integrated (storage layout, planning,
  scheduling, execution), so they excel at the queries they were built for, and SQL makes them accessible to analysts
  and tools such as Tableau. But machine learning, recommendations, search ranking and image analysis need code, not
  just queries. MapReduce let engineers run their own code over large data; Hive built a SQL engine on top of it, and,
  when MapReduce proved too limiting, other processing models were built on Hadoop too, which a closed MPP database
  would not have allowed. All of them share one cluster and the same files, so no data has to be moved into specialized
  systems; HBase (random-access OLTP) and Impala (MPP-style analytics) both use HDFS without using MapReduce.
- *Designing for frequent faults.* Batch jobs can tolerate failures better than online systems, since nobody is waiting
  and the job can rerun. Most MPP databases abort a whole query when a node crashes and rerun it, which is acceptable
  for queries of seconds or minutes, and they keep as much as possible in memory (hash joins, for example). MapReduce
  instead retries individual tasks and eagerly writes to disk, partly for fault tolerance and partly assuming data will
  not fit in memory. That suits large, long jobs likely to see at least one task failure, where restarting everything
  would waste work.

**Why tasks fail so often.** Hardware failures are not frequent enough to justify that overhead. The reason is Google's
mixed-use datacentres: online services and batch jobs share machines, each task has an enforced resource allocation and
a priority, and higher-priority tasks can [[preemption|preempt]] (kill) lower-priority ones to take their resources.
Priority also sets the price teams pay. Overcommitting low-priority resources improves utilization, and batch jobs pick
up the scraps. At Google, an hour-long MapReduce task had about a 5% chance of being preempted, more than ten times the
rate of hardware failures and reboots. With 100 tasks of 10 minutes each, the chance that at least one is killed is over
50%. So MapReduce tolerates frequent termination because freely killing processes improves cluster utilization, not
because hardware is fragile. Open source schedulers used preemption less: YARN's CapacityScheduler could preempt to
balance queues, but in 2017 general priority preemption was not supported in YARN, Mesos or Kubernetes. Where tasks are
rarely killed, MapReduce's design choices make less sense, which motivates the alternatives in the next section.

## Diagram

Batch output as immutable files: build a new version, switch readers to it atomically, and keep the old one for
rollback.

```mermaid
flowchart LR
  I["Immutable input"] --> J["Batch job"] --> N["New output files v2"]
  N --> S["Read-only server switches to v2"]
  O["Old output v1, kept"] -. "roll back" .-> S
```

## Trade-offs

| | MPP database | Hadoop (MapReduce + HDFS) |
| --- | --- | --- |
| Data | Modelled and imported up front | Any bytes, dumped raw, interpreted later |
| Processing | SQL, highly optimized for its query types | Arbitrary code; SQL and other engines on top |
| Faults | Abort and rerun the whole query | Retry individual tasks |
| Memory | Keep as much as possible in memory | Write eagerly to disk |
| Best for | Queries of seconds to minutes | Long, large jobs on shared clusters |

## In real systems

- HBase bulk loading writes HFiles directly from a job and hands them to region servers, bypassing the write path that
  normal puts take.
- Data lakes on object storage (S3 with Parquet files, queried by Spark, Trino or Athena) carry on the "dump raw data
  now, model it later" approach that Hadoop started.
- Many teams keep dated output directories or table snapshots, so a bad run can be rolled back by repointing readers to
  the previous version.
- Kubernetes later gained pod priority and preemption (stable in version 1.14, 2019), so the shared-cluster pattern
  MapReduce was designed for is now common outside Google.

## Pitfalls and misconceptions

- **Writing to production databases from inside a batch job.** It is slow, overloads the database, and leaks partial
  results from failed or retried tasks.
- **Overwriting output in place.** You lose the old version you would roll back to.
- **"MapReduce invented parallel joins."** MPP databases had them more than a decade earlier; the novelty was generality
  and openness.
- **"Task-level retries exist because commodity hardware fails constantly."** They exist mainly because of preemption
  on shared clusters.
- **A data lake without any modelling.** Interpretation moves to consumers, but someone still has to do it.

## Interview angle

Explain why a batch job should build immutable output files and swap them in rather than write to a live database, and
what human fault tolerance means. Compare Hadoop with MPP databases along storage, processing and fault handling, and
explain the preemption argument for task-level recovery, including the "100 tasks of 10 minutes" arithmetic.

## Check yourself

<details><summary>Why is writing to a production database from inside a mapper a bad idea?</summary>Per-record network requests are far slower than batch throughput, many parallel tasks can overload the database and hurt its other users, and external writes break the all-or-nothing guarantee: results from failed, retried or speculative tasks become visible.</details>

<details><summary>What is human fault tolerance in batch processing?</summary>The ability to recover from buggy code: because inputs are immutable and outputs are replaced wholesale, you can roll back the code and rerun the job, or switch back to the previous output, and the data is correct again.</details>

<details><summary>Why does MapReduce retry individual tasks rather than whole jobs?</summary>It was designed for shared clusters where low-priority batch tasks are often preempted by higher-priority work. With many long tasks, at least one is likely to be killed, so rerunning only that task avoids wasting the rest of the job.</details>

## Read in the book

pp. 411–419 (The Output of Batch Workflows, Comparing Hadoop to Distributed Databases).
