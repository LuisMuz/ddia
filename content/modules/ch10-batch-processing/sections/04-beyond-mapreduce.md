## Big idea

MapReduce is easy to understand but laborious to program and slow for many workloads, mainly because it writes every
intermediate result to the distributed filesystem ([[materialization|materialization]]). A
[[dataflow-engine|dataflow engine]] such as Spark, Tez or Flink treats a whole workflow as one job, sorts only where
needed, and passes data between operators in memory or on local disk, recomputing lost data from its lineage after a
fault. Graph algorithms that iterate until done fit the [[bulk-synchronous-parallel|Pregel (BSP) model]] better. And
declarative, relational-style APIs let an optimizer choose join algorithms and use columnar, vectorized execution, so
batch systems and MPP databases grow more alike.

## Explanation

**Why move beyond MapReduce.** MapReduce is a clear abstraction over a distributed filesystem: simple to understand,
not simple to use. Even joins must be written from scratch with the raw API. Higher-level tools (Pig, Hive, Cascading,
Crunch) hide that, but some problems are in the execution model itself and no abstraction layer fixes them. MapReduce
is very robust (it grinds through almost any volume on unreliable, shared clusters with frequent task kills), yet
other tools are sometimes orders of magnitude faster. Chapter 11's stream processing is another way to speed up batch
work.

**Materializing intermediate state.** Every MapReduce job is independent; its only contact with the world is its input
and output directories. That is right when the output is a dataset published for many teams to reuse by name, since
it keeps jobs loosely coupled. But often one job's output is read only by the next job of the same team. Those files
are just *intermediate state*, and workflows of 50 to 100 jobs create a lot of it. Writing it out in full is
[[materialization|materialization]] (the same word as in [[materialized-view|materialized views]]: compute eagerly and
store, rather than compute on demand). Unix pipes, by contrast, stream output to the next process through a small
buffer. Full materialization has three costs:

- A job can start only when *every* task of the jobs before it has finished. Skew and uneven load create
  [[straggler|stragglers]], and waiting for them slows the whole workflow. Piped processes all run at once.
- Mappers are often redundant: they read back what a reducer just wrote and prepare it for the next partitioning and
  sort. If reducer output were already partitioned and sorted correctly, reducers could be chained directly.
- Intermediate files are replicated across several nodes by the distributed filesystem, which is overkill for
  temporary data.

**Dataflow engines.** Spark, Tez and Flink handle an entire workflow as a single job and explicitly model how data
flows through its stages. Like MapReduce, they call a user function on one record at a time on one thread,
parallelize by partitioning, and copy one function's output over the network to the next. But the functions, called
*operators*, need not alternate between map and reduce. Operators can be connected in several ways:

- repartition and sort by key, like the shuffle, for sort-merge joins and grouping;
- partition several inputs the same way but skip sorting, for [[partitioned-hash-join|partitioned hash joins]], where
  order is irrelevant because building the hash table scrambles it anyway;
- send one operator's output to every partition of the next, for [[broadcast-hash-join|broadcast hash joins]].

Building on research systems such as Dryad and Nephele, this design has several advantages:

- Sorting and other expensive work happens only where needed, not by default between every stage.
- Unnecessary map tasks disappear, because a mapper's work (which does not change partitioning) can be folded into the
  preceding operator.
- With all joins and dependencies declared up front, the scheduler can optimize locality, for example running a
  consumer on the same machine as its producer so data passes through shared memory instead of the network.
- Intermediate state can stay in memory or on local disk instead of being replicated in HDFS. MapReduce already did
  this for mapper output; dataflow engines do it for all intermediate state.
- Operators can start as soon as their input is ready, without waiting for a whole stage.
- JVM processes are reused instead of started for every task.

They compute the same things as MapReduce workflows, usually much faster. Because operators generalize map and
reduce, Pig, Hive and Cascading workflows can switch from MapReduce to Tez or Spark with a configuration change. Tez is
a thin library that relies on YARN's shuffle service; Spark and Flink are large frameworks with their own networking,
scheduling and APIs.

**Fault tolerance by recomputation.** Materialized intermediate state is durable, so a failed MapReduce task simply
reruns on its stored input. Dataflow engines avoid writing to HDFS, so if a machine fails they *recompute* the lost
data from what is still available: an earlier stage if possible, otherwise the original input on HDFS. That requires
tracking how each piece of data was produced (which input partitions and which operators). Spark does this with
[[resilient-distributed-dataset|resilient distributed datasets]] (RDDs), which record lineage; Flink checkpoints
operator state so it can resume an operator after a fault.

- *Determinism matters.* If lost data was already sent downstream and the recomputation produces something different,
  downstream operators face contradictions; the usual fix is to kill and rerun them too, which can cascade. So make
  operators deterministic. Nondeterminism creeps in easily: hash-table iteration order, random numbers (use a fixed
  seed), the system clock, and external data sources.
- *Recomputation is not always cheaper.* If intermediate data is much smaller than its source, or very expensive to
  compute, materializing it to files is the better choice.

**Pipes, sorting and durable outputs.** Back to the Unix analogy: MapReduce writes each command's output to a
temporary file, whereas dataflow engines look like pipes. Flink in particular is built around
[[pipelined-execution|pipelined execution]], passing output on incrementally without waiting for the input to end. A
sort cannot pipeline, since the last input record might be the first output record, so sorting operators must
accumulate state, but much of a workflow can still be pipelined. A finished job's output must still be durable, so
inputs and final outputs usually remain materialized datasets on HDFS: immutable inputs, outputs replaced whole. The
gain is not writing every intermediate step there too.

**Graphs and iterative processing.** Chapter 2 discussed graphs for OLTP-style queries that find a few vertices.
Batch graph processing analyses a whole graph, for recommendation engines or ranking; [[pagerank|PageRank]], which
estimates a web page's importance from the pages linking to it, is the famous example. (Do not confuse this with the
DAG of operators in a dataflow engine: there the *flow* is a graph, while the data is relational-style tuples; in
graph processing the *data* is a graph.) Many graph algorithms follow one edge at a time, joining a vertex with its
neighbours to propagate information, and repeat until no edges remain or a metric converges, like the
[[transitive-closure|transitive closure]] that found every place within North America in Chapter 2. A graph can be
stored as vertex and edge files, but plain MapReduce makes a single pass. So an external scheduler runs one batch step,
checks the completion condition (nothing left to follow, or the change below a threshold), and runs another round if
needed. MapReduce makes this very inefficient: every round reads the whole input and writes a whole new output, even if
little of the graph changed.

**The Pregel model.** The [[bulk-synchronous-parallel|bulk synchronous parallel]] (BSP) model, popularized by Google's
Pregel paper and implemented by Apache Giraph, Spark's GraphX and Flink's Gelly, is built for this. In MapReduce,
mappers in effect send messages to a reducer call by key; in Pregel, a [[vertex|vertex]] sends messages to other
vertices, usually along [[edge|edges]]. Each iteration (a *superstep*), a function is called for each vertex with all
messages sent to it, much like a reducer call. Unlike MapReduce, a vertex keeps its state in memory between iterations,
so it handles only new messages, and parts of the graph with no messages do no work. It resembles the
[[actor-model|actor model]], with each vertex an actor, except that vertex state and messages are fault-tolerant and
durable, and communication proceeds in fixed rounds: every message sent in one iteration is delivered in the next.

- *Fault tolerance.* Communicating only by messages lets them be batched, with less waiting. The only wait is between
  iterations, since all of one round's messages must be delivered before the next begins. Even though the network may
  drop, duplicate or delay messages, Pregel delivers each message exactly once at its destination in the next
  iteration. It checkpoints all vertex state to durable storage at the end of iterations; after a failure the simplest
  recovery is rolling the whole computation back to the last checkpoint, or, if the algorithm is deterministic and
  messages are logged, recovering just the lost partition.
- *Parallel execution.* Vertices address messages by vertex ID and do not know where they run; the framework decides
  placement and routing ("thinking like a vertex"). Ideally vertices that talk a lot would share a machine, but finding
  such a partitioning is hard, so graphs are usually partitioned by arbitrary vertex ID. The result is heavy
  cross-machine traffic: messages are often bigger than the graph itself, which slows distributed graph algorithms.
- *When to stay on one machine.* If the graph fits in one computer's memory, a single-machine, perhaps single-threaded,
  algorithm will likely beat a distributed batch job. If it fits on one machine's disks, frameworks such as GraphChi
  are viable. Only beyond that is a distributed approach like Pregel unavoidable, and parallelizing graph algorithms
  efficiently was still a research area.

**High-level APIs and languages.** Running batch jobs on petabytes and clusters of over 10,000 machines became more or
less a solved problem, so attention moved to the programming model, efficiency, and the range of problems covered.
Hive, Pig, Cascading and Crunch spared people hand-written MapReduce and could move to Tez without code changes; Spark
and Flink have their own dataflow APIs inspired by FlumeJava. These APIs use relational-style building blocks (join on
a field, group by key, filter, aggregate), implemented internally with this chapter's join and grouping algorithms.
They need less code, and they allow interactive use: write analysis incrementally in a shell and run it often to see
what it does, much in the spirit of the Unix philosophy. They also make execution more efficient.

**Toward declarative queries.** When joins are expressed as relational operators instead of code, the framework can
inspect the inputs and pick the join algorithm. Hive, Spark and Flink have cost-based
[[query-optimizer|query optimizers]] that choose algorithms and reorder joins to minimize intermediate state, so you
no longer need to remember every join algorithm: the application states which joins it needs
([[declarative-query-language|declaratively]]), and the optimizer decides how.

- Unlike SQL, though, MapReduce and its successors are built on callbacks that can run arbitrary code, which opens up
  ecosystems of libraries for parsing, natural language, image analysis and statistics. That freedom has long set them
  apart from MPP databases, whose user-defined functions are awkward and poorly integrated with package managers such
  as Maven, npm and RubyGems.
- Declarative features help beyond joins. Calling a function per record just to filter or select fields costs a lot
  of CPU; expressed declaratively, the optimizer can read only the needed columns from
  [[column-oriented-storage|column-oriented storage]], and Hive, Spark DataFrames and Impala use
  [[vectorized-processing|vectorized execution]]: tight, cache-friendly inner loops without function calls. Spark
  generates JVM bytecode and Impala uses LLVM to generate native code for those loops.
- So batch frameworks begin to look like MPP databases, with comparable performance, while keeping the flexibility to
  run arbitrary code over arbitrary formats.

**Specialization for different domains.** Reusable building blocks are emerging beyond business reporting:
machine learning libraries such as Mahout (on MapReduce, Spark and Flink) and MADlib (inside the MPP database Apache
HAWQ); spatial algorithms such as k-nearest neighbours for similarity search; and approximate string matching for
genome analysis. As batch engines gain declarative operators and MPP databases become more programmable, the two
converge: in the end they are all systems for storing and processing data.

**Chapter summary.** The Unix principles (immutable inputs, outputs meant as some unknown program's input, and small
tools composed to solve big problems) carry over into MapReduce and dataflow engines. The uniform interface is files
and pipes in Unix, the distributed filesystem in MapReduce, and pipe-like transport plus HDFS for inputs and final
outputs in dataflow engines. Distributed batch frameworks must solve two problems:

- *Partitioning:* bring related data (records with the same key) to the same place; dataflow engines avoid sorting
  unless it is required.
- *Fault tolerance:* MapReduce writes to disk often, making single-task recovery easy but slowing failure-free runs;
  dataflow engines keep more in memory and recompute more after a failure, which deterministic operators keep
  manageable.

The join algorithms (sort-merge, broadcast hash, partitioned hash) are also used inside MPP databases and dataflow
engines. Because callbacks are assumed stateless, with no side effects beyond their designated output, the framework
can retry tasks safely and discard failed output (if several attempts of a task succeed, only one becomes visible), so
the final output is as if no faults had occurred, a far stronger guarantee than typical online services offer. The
defining feature of a batch job is that it derives output from [[bounded-data|bounded]] input: a fixed-size set of files
or a snapshot, so the job knows when it has read everything and eventually completes. Chapter 11 turns to unbounded
streams, where a job is never complete.

## Diagram

The same three-stage workflow in MapReduce (every intermediate result replicated to HDFS) and in a dataflow engine
(intermediate data streamed between operators).

```mermaid
flowchart TB
  subgraph MR["MapReduce"]
    direction LR
    A1["Job 1"] --> F1[("HDFS")] --> A2["Job 2"] --> F2[("HDFS")] --> A3["Job 3"]
  end
  subgraph DF["Dataflow engine"]
    direction LR
    B1["Op 1"] -- "memory" --> B2["Op 2"] -- "local disk" --> B3["Op 3"]
  end
```

## Trade-offs

| | MapReduce (materialize everything) | Dataflow engine (Spark, Tez, Flink) | Pregel / BSP |
| --- | --- | --- | --- |
| Intermediate state | Replicated files in HDFS | Memory or local disk | Vertex state in memory, checkpointed |
| Sorting | Between every map and reduce | Only where needed | Not needed: messages by vertex ID |
| Start of next stage | After every task finishes | As soon as input is ready | After each superstep |
| Fault recovery | Rerun the failed task from files | Recompute from lineage or checkpoints | Roll back to a checkpoint |
| Best for | Huge jobs on preemptible clusters | Most multi-stage batch workflows | Iterative graph algorithms |

## In real systems

- Spark's DataFrame and SQL APIs go through the Catalyst optimizer. It picks broadcast or sort-merge joins
  automatically (tables under `spark.sql.autoBroadcastJoinThreshold`, 10 MB by default, are broadcast), and adaptive
  query execution, on by default since Spark 3.2, can split skewed partitions at run time.
- Hive on Tez and Pig on Tez run the same scripts as on MapReduce with a configuration change.
- Flink runs batch jobs as pipelined dataflows over the same engine it uses for streams.
- Spark GraphX and Flink Gelly offer Pregel-style APIs, while many teams run graph algorithms on a single large machine
  (for example with NetworkX or igraph) when the graph fits.

## Pitfalls and misconceptions

- **"A dataflow engine's DAG makes it a graph processor."** The DAG describes the operators; the data is still tuples.
- **Nondeterministic operators.** Unseeded randomness, hash-table iteration order or wall-clock time make
  recomputation produce different data and can force downstream operators to rerun.
- **Always recomputing.** When intermediate data is small or very expensive to compute, materialize (checkpoint or
  cache) it.
- **Distributing a graph that fits on one machine.** Message overhead can make the cluster slower than one thread.
- **Calling a user function just to filter or project.** Declarative filters and selections let the optimizer use
  columnar reads and vectorized execution.

## Interview angle

Explain why materializing intermediate state slows MapReduce workflows and how dataflow engines avoid it, then how they
recover from failures (lineage and recomputation, checkpoints) and why that needs deterministic operators. Be ready to
describe Pregel supersteps for PageRank, to argue when a single machine beats a cluster for graphs, and to explain why
declarative DataFrame or SQL APIs usually run faster than equivalent hand-written callbacks.

## Check yourself

<details><summary>Name three costs of fully materializing intermediate state in MapReduce.</summary>Each job waits for every task of the previous job, including stragglers; redundant mappers re-read and re-prepare what reducers just wrote; and intermediate files are replicated across several nodes, which temporary data does not need.</details>

<details><summary>How does Spark recover lost intermediate data without HDFS, and why must operators be deterministic?</summary>It recomputes the lost partitions from their lineage (the RDD records which inputs and operators produced them), starting from an earlier stage or the original input. If a recomputation produced different data than was already sent downstream, the downstream operators would also have to be killed and rerun.</details>

<details><summary>How does the Pregel model differ from running an iterative graph algorithm as repeated MapReduce jobs?</summary>Vertices keep their state in memory between supersteps and process only new messages, so parts of the graph with nothing to do cost nothing; repeated MapReduce jobs read the whole graph and write a whole new output every round.</details>

## Read in the book

pp. 419–431 (Beyond MapReduce: Materialization of Intermediate State, Graphs and Iterative Processing, High-Level APIs
and Languages; chapter Summary).
