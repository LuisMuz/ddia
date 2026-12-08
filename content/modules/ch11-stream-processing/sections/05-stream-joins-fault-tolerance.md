## Big idea

Stream joins are like batch joins, except that new events can arrive at any time, so every join keeps state from one
input and queries it with events from the other. A [[stream-stream-join|stream-stream join]] matches related events
within a time window, a [[stream-table-join|stream-table join]] enriches events from a local copy of a table kept up to
date by CDC, and a [[table-table-join|table-table join]] maintains a materialized view of two tables. Because the order
of events across streams is not fixed, joins can be nondeterministic. For fault tolerance, a stream processor cannot
wait for its input to end, so [[exactly-once-semantics|exactly-once semantics]] comes from
[[microbatching|microbatching]] or [[checkpointing|checkpointing]], plus atomic commit or idempotent writes for effects
outside the framework.

## Explanation

**Stream-stream joins (window joins).** To compute click-through rates for search results, you join search events
(query and results) with click events, matched by session ID. The click may never come, may come seconds or weeks
later, or may arrive *before* the search because of network delays. So you pick a window, for example joining a click
with a search at most an hour apart. Embedding the search details in the click event is not equivalent: it misses
searches with no clicks, and those are needed for an accurate click-through rate. The processor keeps state, say all
events of the last hour indexed by session ID. Each search or click is added to its index, and the other index is
checked for a match: on a match it emits "this result was clicked", and when a search expires unmatched it emits "these
results were not clicked".

**Stream-table joins (stream enrichment).** The batch example of joining activity events with user profiles becomes a
continuous job: for each activity event, look up the user ID and add profile data, *enriching* the event.

- Querying a remote database per event is slow and can overload it, as in batch.
- Better, keep a local copy of the database in the processor, an in-memory hash table or an on-disk index, much like a
  [[broadcast-hash-join|map-side hash join]].
- Unlike a [[batch-processing|batch job]]'s point-in-time snapshot, the processor runs for a long time while the database changes, so the
  local copy must be kept current, by subscribing to the profile database's changelog with
  [[change-data-capture|change data capture]]. It is really a join of two streams: activity events and profile updates.
- The difference from a stream-stream join: for the table changelog, the window reaches back to the beginning of time,
  with newer versions overwriting older ones, while the event stream may need no window at all.

**Table-table joins (materialized view maintenance).** Twitter's home timeline is a per-user "inbox" cache, so reading a
timeline is one lookup. Keeping it current needs event processing:

- a new tweet by user *u* is added to the timeline of every follower of *u*;
- a deleted tweet is removed from all timelines;
- when *u1* follows *u2*, recent tweets by *u2* are added to *u1*'s timeline, and when *u1* unfollows, they are removed.

The processor consumes streams of tweets (sent and deleted) and follows (followed and unfollowed), and keeps a database
of each user's followers to know which timelines to update. In effect it maintains a materialized view of a query that
joins the tweets and follows tables and groups tweets by follower. The timelines are a cache of that query's result,
updated whenever either table changes. (If a stream is the derivative of a table, the change to a join follows the
product rule: (u·v)′ = u′v + uv′. Every tweet change is joined with the current followers, and every follower change
with the current tweets.)

**Time dependence of joins.** All three joins keep state from one input and query it with the other, and the order of
the events that maintain that state matters (follow then unfollow is not unfollow then follow). A partitioned log
preserves order within a partition, but not across partitions or streams. So if a user updates their profile around the
time of some activity events, which events join with the old profile and which with the new? If you sell things, the
tax rate depends on country, product and date of sale, and when [[reprocessing|reprocessing]] old sales you want the rate *at the time of
sale*, not today's. If the interleaving of streams is not determined, the join is nondeterministic: rerunning the job on
the same input may give a different result. Data warehouses call this a
[[slowly-changing-dimension|slowly changing dimension]] (SCD). The usual fix is to give each version of the joined
record its own identifier (a new ID whenever the tax rate changes) and put that ID in the invoice. The join becomes
deterministic, but log compaction is no longer possible, since every version must be kept.

**Fault tolerance.** A failed MapReduce task restarts on another machine and its output is discarded, which works because
inputs are immutable, each task writes its own output file, and output becomes visible only when the task succeeds. The
result looks as if every record was processed exactly once (none skipped, none twice), even though some were processed
more than once internally. This is [[exactly-once-semantics|exactly-once semantics]], better called *effectively-once*.
Streams need the same, but waiting for a task to finish before making its output visible is impossible: a stream never
finishes.

**Microbatching and checkpointing.**

- *[[microbatching|Microbatching]]* (Spark Streaming) splits the stream into small blocks, typically about one second,
  and treats each as a miniature batch job. Smaller batches cost more scheduling and coordination; larger ones delay
  results. It implicitly gives a tumbling window equal to the batch size, by processing time, so longer windows must
  carry state from batch to batch.
- *[[checkpointing|Checkpointing]]* (Apache Flink) periodically writes rolling checkpoints of operator state to durable
  storage. A crashed operator restarts from its latest checkpoint and discards output produced since. Checkpoints are
  triggered by *barriers* in the stream, like microbatch boundaries but without imposing a window size.

Within the framework, both give exactly-once semantics like batch processing. But once output leaves the framework
(writes to a database, messages to an external broker, emails), the framework cannot discard a failed batch's output,
so restarting a task makes those side effects happen twice.

**Atomic commit revisited.** For exactly-once behaviour, all outputs and side effects of processing an event must take
effect if and only if processing succeeds: messages sent downstream or to external systems (emails, push
notifications), database writes, operator state changes, and the acknowledgment of the input (moving the consumer
offset forward). They must happen atomically, which is the problem of [[atomic-commit|atomic commit]] and exactly-once
message processing from Chapter 9. Traditional XA has serious problems, but restricted environments can do it
efficiently: Google Cloud Dataflow and VoltDB do, and Kafka was planning to (it added transactions in 2017). Unlike XA,
these keep transactions internal to the framework, covering its own state and messaging rather than heterogeneous
systems, and amortize the cost by processing several input messages per transaction.

**Idempotence.** Another way to make retries safe is [[idempotence|idempotence]]: an operation that has the same effect
whether performed once or many times. Setting a key to a fixed value is idempotent; incrementing a counter is not.
Extra metadata can make an operation idempotent: store the Kafka offset of the message that caused the last write
alongside the value in the external database, and skip updates that were already applied. Storm's Trident manages state
this way. Idempotence assumes that a restarted task replays the same messages in the same order (a log-based broker
does), that processing is deterministic, and that no other node updates the same value concurrently. During failover,
[[fencing-token|fencing]] may be needed to stop a node thought dead but still alive. With those caveats, it gives
exactly-once semantics with little overhead.

**Rebuilding state after a failure.** Any stateful operator (windowed counters, averages and histograms, or tables and
indexes for joins) must recover its state.

- Keep the state in a replicated remote datastore, at the cost of a remote query per message, which is slow.
- Keep it local and replicate it periodically: Flink snapshots operator state to durable storage such as [[distributed-filesystem|HDFS]]; Samza and
  Kafka Streams send state changes to a dedicated log-compacted Kafka topic, like CDC; VoltDB processes each input on
  several nodes redundantly.
- Sometimes do not replicate at all: rebuild short-window aggregates by replaying that window's input events, or rebuild
  a CDC-maintained local copy of a database from the log-compacted change stream.

Which is best depends on the infrastructure (in some systems network latency is lower than disk latency, and network
bandwidth rivals disk bandwidth), and the balance shifts as hardware evolves.

**Chapter summary.** [[stream-processing|Stream processing]] is batch processing done continuously on unbounded input, with brokers and event
logs as the streaming equivalent of a filesystem. AMQP/JMS brokers assign individual messages to consumers and delete
them on acknowledgment, which suits task queues and asynchronous RPC where order and rereading do not matter.
Log-based brokers assign whole partitions to consumers, preserve order, track offsets, and retain messages for replay,
which suits processors that derive state or streams. Streams come from user activity, sensors and data feeds, and
database writes are streams too, captured through CDC or event sourcing, with log compaction keeping a full copy. That
lets you keep search indexes, caches and analytics continually up to date, and build new views by consuming the log
from the beginning. Stream processing serves CEP, windowed analytics and materialized views; it must handle event versus
processing time and stragglers; it has stream-stream, stream-table and table-table joins; and it achieves exactly-once
semantics with finer-grained recovery: microbatching, checkpointing, transactions or idempotent writes.

## Diagram

A stream-table join: the processor keeps a local copy of the profiles table, updated from its change stream, and uses
it to enrich each activity event.

```mermaid
flowchart LR
  P["Profile changes (CDC)"] --> T[("Local profile table")]
  A["Activity events"] --> J["Join: look up user ID"]
  T --> J
  J --> O["Enriched events"]
```

## Trade-offs

| Join | Inputs | State kept | Example |
| --- | --- | --- | --- |
| Stream-stream | Two event streams | Events within a time window, by key | Search to click within one hour |
| Stream-table | Events plus a table changelog | Latest version of every row | Enrich clicks with user profiles |
| Table-table | Two table changelogs | Latest state of both tables | Twitter home timelines |

| Fault-tolerance technique | How | Limitation |
| --- | --- | --- |
| Microbatching | Small batches of about a second | Latency; implicit processing-time windows |
| Checkpointing | Barriers trigger state snapshots | External side effects can repeat |
| Atomic commit | Outputs, state and offsets committed together | Must stay inside one framework |
| Idempotent writes | Record the offset with the value; skip repeats | Needs deterministic replay and fencing |

## In real systems

- Kafka has offered idempotent producers and transactions since version 0.11 (2017). Kafka Streams'
  `processing.guarantee=exactly_once_v2` commits output records, state store changelogs and consumer offsets in one
  transaction.
- Flink's checkpoints use barriers that flow with the data; two-phase-commit sinks (such as its Kafka sink) make
  external output exactly-once, and savepoints let you upgrade a job without losing state.
- Spark Structured Streaming runs microbatches by default; its sinks achieve exactly-once by being idempotent or
  transactional together with replayable sources.
- Kafka Streams KTable-KStream joins are stream-table joins, with the table rebuilt from a compacted changelog topic
  after a failure.

## Pitfalls and misconceptions

- **"Exactly-once means each message is processed once."** It means the visible effect is as if it were;
  internally, retries still happen.
- **Sending emails or calling external APIs from a checkpointed operator.** A restart repeats them unless they are
  idempotent or transactional.
- **Joining against "current" state when reprocessing history.** Use versioned records (a slowly changing dimension)
  if results must match the time of the event.
- **Embedding the search in the click instead of joining.** You lose the searches with no clicks.
- **Assuming the order between two streams is fixed.** Only order within a partition is guaranteed, so cross-stream
  joins can be nondeterministic.

## Interview angle

Describe the three stream join types with an example each and what state they keep. Then explain exactly-once
semantics: why it is really "effectively once", how microbatching and checkpointing provide it inside the framework,
and how transactions or idempotent writes (storing the offset with the value) extend it to external systems, plus the
assumptions idempotence needs.

## Check yourself

<details><summary>What state does each type of stream join keep?</summary>A stream-stream join keeps recent events from both sides within the window, indexed by key. A stream-table join keeps the latest version of every table row, from the changelog. A table-table join keeps the latest state of both tables, so each change on one side can be joined with the other side's current state.</details>

<details><summary>Why are checkpoints not enough for exactly-once when an operator sends emails?</summary>A restart from the last checkpoint discards the framework's internal output since then, but an email already sent cannot be discarded, so it would be sent again. External effects need atomic commit with the rest of the output, or idempotence.</details>

<details><summary>How can you make writes to an external database idempotent when consuming from Kafka?</summary>Store, with each value, the offset of the message that last updated it, and skip any message whose offset has already been applied. This relies on replay in the same order, deterministic processing, and no concurrent writers (with fencing during failover).</details>

## Read in the book

pp. 472–481 (Stream Joins, Fault Tolerance, chapter Summary).
