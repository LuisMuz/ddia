## Big idea

Real applications combine several datastores, indexes, caches and analytics systems, so Part III asks how to integrate
them. The key distinction is between a [[system-of-record|system of record]], which holds the authoritative copy of
each fact, and [[derived-data|derived data]] such as caches, indexes and materialized views, which can always be
rebuilt from it. [[batch-processing|Batch processing]] is the first tool for deriving data: take a large, fixed input,
run a job over it, and write new output. Its design ideas come straight from Unix: small tools that do one thing,
composed through a uniform interface, never modifying their input.

## Explanation

**Derived data (Part III introduction).** Parts I and II assumed a single database. In practice no single database
serves every access pattern, so applications use several stores and move data between them. Integrating them is one of
the most important jobs in a non-trivial application, and vendors who claim one product covers every need tend to skip
it.

- A [[system-of-record|system of record]] (source of truth) holds the authoritative version of the data. New data is
  written there first, each fact is represented once (usually normalized), and if another system disagrees, the
  system of record is right by definition.
- A [[derived-data|derived data]] system holds data computed from another system: a cache, an index, a
  [[materialized-view|materialized view]], denormalized values, or a recommendation model built from usage logs. If you
  lose it, you can recompute it from the source. It is redundant, but it is often essential for fast reads, and one
  source can feed several derived views of the same data.
- Whether a database is one or the other depends on how you use it, not on the product. Being explicit about which data
  derives from which makes the dataflow (inputs, outputs and dependencies) clear, and that clarity is the running theme
  of Part III.

**Three kinds of systems.** Request/response is so common that it is easy to forget the alternatives.

- *Services (online systems)* wait for a request and answer as fast as possible; response time and availability are
  the main measures.
- *[[batch-processing|Batch processing]] systems (offline)* take a large input, run a job, and produce output. Jobs take
  minutes to days, nobody waits on them, and they usually run on a schedule; the main measure is
  [[throughput|throughput]].
- *[[stream-processing|Stream processing]] systems (near-real-time)* sit between the two: like batch jobs they consume
  inputs and produce outputs rather than answering requests, but they act on events shortly after they happen instead of
  on a fixed dataset, so their latency is lower. Chapter 11 builds them on the ideas of this chapter.

Batch processing is old: punch-card tabulators counted the 1890 US Census, and [[mapreduce|MapReduce]] (published by
Google in 2004) closely resembles the IBM card sorters of the 1940s and 1950s. MapReduce is lower level than the
parallel engines built for data warehouses years earlier, but it reached a new scale on commodity hardware. Its
importance was already declining in 2017, yet it still shows clearly why and how batch processing is useful.

**Simple log analysis.** Suppose a web server appends one line per request to an access log, in the nginx default
format (client address, time, request line, status, size, referrer, user agent). To find the five most requested pages,
a shell pipeline is enough: read the file, print the seventh whitespace-separated field (the URL) with `awk`, `sort`
the URLs so repeats sit next to each other, count adjacent duplicates with `uniq -c`, sort numerically in reverse with
`sort -r -n`, and keep the first five lines with `head -n 5`. It processes gigabytes in seconds and is easy to change:
filter out CSS files, or print field 1 to rank client IPs instead. Many analyses take minutes with `awk`, `sed`, `grep`,
`sort`, `uniq` and `xargs`, and they run surprisingly fast.

**Sorting versus an in-memory hash table.** The same report could be a short script that keeps a hash table from URL to
counter, then sorts the table. The difference is in how they execute on large inputs:

- The hash table's *working set* (the memory the job needs random access to) grows with the number of *distinct* URLs,
  not with the number of log lines. For most small and mid-sized sites it fits easily in memory, even on a laptop.
- If the working set is larger than memory, sorting wins because it uses disks well: sort chunks in memory, write them
  out as sorted segment files, and merge the segments, the same idea as [[sstable|SSTables]] and
  [[lsm-tree|LSM-trees]]. Merging is sequential I/O, which disks handle well. GNU `sort` spills to disk and uses several
  cores automatically, so the pipeline scales to large inputs; the bottleneck becomes reading the file.

**The Unix philosophy.** That pipelines work so well is by design. Doug McIlroy, who invented pipes, described them in
1964 as a way to connect programs like segments of a garden hose. The [[unix-philosophy|Unix philosophy]], as written
down in 1978, says: make each program do one thing well; expect every program's output to become another, as yet
unknown, program's input (so avoid clutter, rigid columns, binary formats and interactive input); build and try
software early and throw away clumsy parts; and build tools to lighten a task even if you discard them afterwards.
Automation, rapid prototyping and incremental change read like today's Agile and DevOps. `sort` is a good example: it
is a better sort than most standard libraries (it spills to disk and uses threads), yet it is barely useful alone and
becomes powerful only next to tools such as `uniq`.

**What makes Unix tools composable.**

- *A uniform interface.* Every program reads and writes a file descriptor, an ordered sequence of bytes. That one
  abstraction covers files, pipes, sockets, devices and TCP connections. By convention most tools treat the bytes as
  ASCII text with `\n` as the record separator (the ASCII record separator `0x1E` would arguably have been better, but
  agreeing on one is what matters). Splitting a record into fields is vaguer: whitespace, tabs, commas, and options
  galore, so `{print $7}` is not very readable. Still, few systems compose this well: you cannot easily pipe your email
  and shopping history through an analysis tool into a spreadsheet, and even databases with the same data model rarely
  make it easy to move data between them.
- *Separation of logic and wiring.* Programs read stdin and write stdout, and the shell user decides where those
  connect. A pipe joins one process's stdout to the next one's stdin through a small in-memory buffer, without writing
  the whole stream to disk. The program does not know or care where data comes from or goes (loose coupling, late
  binding, inversion of control), so your own tools, such as one that maps IPs to countries, plug in beside the system's.
  The limits: programs with several inputs or outputs are awkward, and you cannot pipe into a network connection; once
  a program opens its own files or connections, the shell loses that flexibility.
- *Transparency and experimentation.* Inputs are treated as immutable, so you can rerun commands as often as you like
  without damage. You can cut the pipeline at any stage and pipe into `less` to inspect it, or write a stage's output to
  a file and restart from there.

Unix tools are blunt compared with a query optimizer, but superb for experimenting. Their biggest limitation is that
they run on one machine, which is where Hadoop comes in.

## Diagram

The log-analysis pipeline: each tool does one job and passes plain text to the next.

```mermaid
flowchart LR
  L["access.log"] --> A["awk: URL field"] --> S["sort"] --> U["uniq -c: count"] --> R["sort -r -n"] --> H["head -n 5"]
```

## Trade-offs

| | Unix pipeline (sort, then count) | Script with an in-memory hash table |
| --- | --- | --- |
| Memory | Small; sort spills to disk | Grows with the number of distinct keys |
| Very large inputs | Scales: merge-sort is sequential I/O | Fails or swaps if keys do not fit in RAM |
| Readability | Terse, field numbers such as `$7` | More explicit, a matter of taste |
| Changing the analysis | Swap or add a stage | Edit the program |
| Scale | One machine | One machine |

## In real systems

- GNU Coreutils `sort` handles larger-than-memory inputs by spilling sorted runs to temporary files and merging them,
  and it can sort on several threads (`--parallel`).
- Typical systems of record are an OLTP database or an event log; derived systems include Elasticsearch indexes, Redis
  caches and warehouse tables, all of which can be rebuilt from the source.
- Command-line pipelines remain a common first step in data work before a job moves to a cluster, because they make
  each intermediate result easy to inspect.

## Pitfalls and misconceptions

- **"Derived data is waste."** It duplicates facts on purpose, for read performance and different views; the danger is
  only in not knowing which copy is authoritative.
- **"A database is either a system of record or a derived store."** The role depends on how you use it.
- **Assuming the hash-table version is always faster.** It is, until the distinct keys stop fitting in memory.
- **Mutating inputs in place.** You lose the ability to rerun and debug safely.

## Interview angle

Be ready to define system of record versus derived data and why the distinction clarifies architecture, to contrast
online, batch and stream systems by their performance measure, and to explain why sort-based aggregation scales past
memory while hash-based aggregation does not. Naming the Unix ideas MapReduce borrows (uniform interface, separating
logic from wiring, immutable inputs) sets up the next section.

## Check yourself

<details><summary>What makes a dataset derived rather than a system of record?</summary>It is computed from data held elsewhere and can be recreated from that source if lost, like a cache, index or materialized view. The system of record holds the authoritative copy and wins any disagreement.</details>

<details><summary>When does sorting beat an in-memory hash table for counting?</summary>When the working set, the number of distinct keys and their counters, is larger than available memory. Sorting can spill sorted runs to disk and merge them with sequential I/O, while the hash table needs random access to all keys in memory.</details>

<details><summary>Which two Unix properties let programs written by different people be combined freely?</summary>A uniform interface (every program reads and writes a byte stream, usually newline-separated text) and the separation of logic from wiring (programs use stdin and stdout, and the shell decides how they connect).</details>

## Read in the book

pp. 385–388 (Part III introduction, Systems of Record and Derived Data) and pp. 389–397 (chapter introduction, Batch
Processing with Unix Tools).
