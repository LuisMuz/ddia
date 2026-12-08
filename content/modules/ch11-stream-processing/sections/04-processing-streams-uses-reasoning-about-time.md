## Big idea

Once you have a stream, you can store it in a database, push it to people, or process it into new streams. A stream
processor works like a [[batch-processing|batch job]] that never ends: it reads inputs without modifying them and appends outputs, but it
cannot sort its whole input and cannot restart from the beginning after years of running. Its uses range from
[[complex-event-processing|complex event processing]] and analytics to maintaining materialized views. The hardest
part is time: [[event-time|event time]] and [[processing-time|processing time]] differ, events arrive late and out of
order, and you can never be sure a [[window|window]] is complete.

## Explanation

**Three things to do with a stream.**

1. Write its events to a database, cache or search index for others to query (the streaming version of batch outputs),
   which is a good way to keep a derived store in sync, especially if the stream consumer is its only writer.
2. Push events to people: email alerts, push notifications, a real-time dashboard.
3. Process input streams into output streams, possibly through several stages, before ending in option 1 or 2.

The code doing option 3 is an *operator* or *job*. Like Unix processes and MapReduce jobs, it reads inputs read-only
and writes outputs append-only, and partitioning, parallelization, mapping and filtering work as in Chapter 10. The
crucial difference is that a stream never ends. Sorting an unbounded input makes no sense, so
[[sort-merge-join|sort-merge joins]] are impossible, and fault tolerance must change: a failed task in a minutes-long
batch job can restart from scratch, but a stream job that has run for years cannot.

**Uses of stream processing.** Monitoring is the classic use: fraud detection that blocks a card whose usage pattern
suddenly changes, trading systems that act on price movements, factories that spot malfunctioning machines, and
military systems that watch for signs of attack. These need sophisticated pattern matching and correlation.

- *[[complex-event-processing|Complex event processing]]* (CEP), from the 1990s, searches streams for patterns of
  events, as a regular expression searches strings. Rules are written in a declarative language such as SQL or with a
  GUI; the engine keeps a state machine for matching and emits a *complex event* when a pattern is found. The roles of
  query and data are reversed: a database stores data and forgets queries, while a CEP engine stores queries long-term
  and lets events flow past them. Examples: Esper, IBM InfoSphere Streams, Apama, TIBCO StreamBase, SQLstream; Samza
  was adding SQL too.
- *Stream analytics* cares less about specific sequences and more about aggregates and statistics over many events:
  event rates per interval, rolling averages, and comparisons with earlier periods to spot trends or unusual values.
  These are computed over a fixed interval, a [[window|window]], such as queries per second over the last 5 minutes
  and their [[percentile|99th percentile]] latency; averaging over minutes smooths out second-to-second noise while
  staying timely. Analytics systems sometimes use probabilistic algorithms: [[bloom-filter|Bloom filters]] for set
  membership, [[hyperloglog|HyperLogLog]] for counting distinct items, and percentile estimators. They give approximate
  answers with far less memory, but [[stream-processing|stream processing]] is not inherently approximate; these are just optimizations.
  Frameworks include Apache Storm, Spark Streaming, Flink, Concord, Samza and Kafka Streams; hosted services include
  Google Cloud Dataflow and Azure Stream Analytics.
- *Maintaining materialized views.* Keeping caches, indexes and warehouses in sync with a database (via CDC), or
  deriving application state from an event log, are cases of maintaining a [[materialized-view|materialized view]].
  Unlike analytics, this needs all events since the beginning of time (minus those discarded by
  [[log-compaction|log compaction]]), a window stretching back forever, which runs against the assumptions of
  frameworks designed around short windows. Samza and Kafka Streams support it, building on Kafka's log compaction.
- *Search on streams.* Some applications search individual events with complex criteria such as full-text queries:
  media monitoring services match news feeds against stored queries about companies or topics, and real estate sites
  alert users when a matching property appears. Elasticsearch's *percolator* does this. Like CEP, it stores the queries
  and runs documents past them; with many queries, you can index the queries as well as the documents to narrow down
  which queries might match.
- *Message passing and RPC* are related but usually not called stream processing. Actor frameworks manage concurrency
  and distributed execution, whereas stream processing manages data. An actor's message usually goes to one recipient and is
  then gone, while an event log is kept and read by many subscribers. Actors can communicate in any pattern, including cycles,
  whereas stream processors usually form acyclic pipelines with each stream derived from well-defined inputs. There is
  overlap: Storm's distributed RPC interleaves user queries with stream events and aggregates the results. Streams can
  be processed with actor frameworks, but many do not guarantee delivery after crashes, so they are not fault-tolerant
  without extra retry logic.

**Reasoning about time.** Analytics needs windows such as "the average over the last five minutes", and that phrase is
surprisingly slippery. A batch job looks at the timestamp inside each event; the clock of the machine running it is
irrelevant (a year of history may be processed in minutes), and using event timestamps keeps the job deterministic.
Many stream frameworks instead window by the processing machine's local clock, its [[processing-time|processing time]].
That is simple and fine when events are processed almost as soon as they occur, but it breaks down with any significant
processing lag.

**Event time versus processing time.** Processing can be delayed by queueing, network faults, contention in the broker
or processor, a consumer restart, or replaying old events after a fault or a bug fix. Delays also reorder events: a
user's first request, handled by server A, may reach the broker after their second, handled by server B. The book's
analogy is the Star Wars films: released as episodes IV, V, VI (1977–1983), then I, II, III (1999–2005) and VII (2015).
The episode number is the [[event-time|event time]]; the date you watched it is the processing time. Humans cope with
the discontinuity; stream algorithms must be written to. Confusing the two produces bad data: if a processor counting
requests per second is down for a minute during a redeploy and then works through the backlog, windowing by processing
time shows a sudden spike, although the real request rate was steady.

**Knowing when you are ready.** With event-time windows you never know for sure that you have all the events for a
window. Counting requests per minute, you have events for minute 37, but most new events now fall in minutes 38 and
39: when do you close minute 37 and emit its count? A timeout after a quiet period is possible, but some events may
still be buffered on another machine or delayed by a network interruption. These
[[straggler-event|straggler events]] arrive after the window was declared complete. Two options:

1. Ignore them, since they are usually few, but count dropped events as a metric and alert if the number grows.
2. Publish a *correction*: an updated value for the window including the stragglers, possibly retracting the earlier
   output.

A special message can sometimes say "no more events with timestamps earlier than *t*" so consumers can close windows,
but with many producers on different machines, each with its own threshold, consumers must track each producer
separately, and adding or removing producers gets tricky.

**Whose clock?** Events can be buffered at many points. A mobile app used offline buffers events on the device and
sends them hours or days later, so consumers see extremely late stragglers. The meaningful timestamp is when the user
acted, by the device's clock, but users' clocks are untrustworthy, accidentally or deliberately wrong. The server's
receive time is reliable but less meaningful. The fix is to log three timestamps:

- when the event occurred, by the device clock;
- when it was sent to the server, by the device clock;
- when the server received it, by the server clock.

The third minus the second estimates the offset between the device and server clocks (if network delay is negligible
for the accuracy you need). Apply that offset to the first to estimate when the event really happened (assuming the
device's offset did not change in between). Batch processing has exactly the same problem; streams just make the
passage of time more visible.

**Types of windows.** Once the timestamp is settled, windows define the periods for aggregation (counts, averages):

- *[[tumbling-window|Tumbling window]]*: fixed length, each event in exactly one window, for example one window for
  10:03:00–10:03:59 and the next for 10:04:00–10:04:59. Round each timestamp down to the minute.
- *[[hopping-window|Hopping window]]*: fixed length but overlapping, for smoothing: a 5-minute window with a 1-minute hop
  covers 10:03:00–10:07:59, then 10:04:00–10:08:59, and so on. Compute 1-minute tumbling windows and combine adjacent
  ones.
- *[[sliding-window|Sliding window]]*: all events within some interval of each other. A 5-minute sliding window
  includes events at 10:03:39 and 10:08:12, which tumbling and hopping windows with fixed boundaries would separate.
  Keep a time-sorted buffer and evict events as they expire.
- *[[session-window|Session window]]*: no fixed length; groups a user's events that occur close together and ends
  after a period of inactivity, say 30 minutes. This is [[sessionization|sessionization]], common in web analytics.

## Diagram

Windowing by processing time invents a spike: a consumer that is down for a minute and then catches up appears to see
a burst of traffic.

```mermaid
flowchart LR
  E["Events at a steady rate (event time)"] --> B["Consumer down 1 minute: backlog builds"]
  B --> C["Catch-up: backlog processed quickly"]
  C --> PT["Processing-time count: false spike"]
  C --> ET["Event-time count: steady"]
```

## Trade-offs

| Window | Length | Overlap | Typical use |
| --- | --- | --- | --- |
| Tumbling | Fixed | None; each event in one window | Counts per minute or hour |
| Hopping | Fixed | Overlapping by the hop size | Smoothed rolling metrics |
| Sliding | Fixed interval between events | Continuous | "Within 5 minutes of each other" rules |
| Session | Variable, ends after inactivity | None per user | Web sessions, user journeys |

| | Event time | Processing time |
| --- | --- | --- |
| Meaning | When it happened | When the processor saw it |
| Deterministic on replay | Yes | No |
| Difficulty | Late and out-of-order events; when is a window done? | Simple |
| Distortion | None from processing delays | Spikes and gaps from lag, restarts and replays |

## In real systems

- Apache Flink and Apache Beam (the model behind Google Cloud Dataflow) window by event time and use *watermarks*,
  estimates that no events older than a timestamp are still to come, with allowed lateness for stragglers.
- Kafka Streams offers tumbling, hopping, sliding and session windows, and a grace period after which late records are
  dropped.
- Redis, Presto/Trino and many analytics databases provide HyperLogLog functions (for example `PFADD` and `PFCOUNT`, or
  `approx_distinct`) for counting distinct items in little memory.
- Elasticsearch's percolate query stores queries as documents and matches incoming documents against them.

## Pitfalls and misconceptions

- **Windowing by processing time and trusting the result.** Restarts, backlogs and replays create artificial spikes and
  dips.
- **"Stream processing is approximate."** Only the probabilistic optimizations are; exact processing is possible.
- **Trusting device clocks.** Correct them with the sent and received timestamps, or use server time.
- **Never closing a window.** You must decide when to emit, and how to handle stragglers: drop and count them, or
  publish corrections.
- **Using a short-window analytics framework to maintain a materialized view.** Views need all history, not a window.

## Interview angle

Explain event time versus processing time with an example of the distortion, how a system decides a window is
complete (timeouts, watermarks, corrections), and the four window types with a use for each. Be ready to describe CEP's
"stored queries, streaming data" inversion and when an approximate algorithm such as HyperLogLog is appropriate.

## Check yourself

<details><summary>Why does windowing by processing time distort a request-rate metric after a restart?</summary>Events that queued up while the processor was down are all processed shortly after it comes back, so they land in a few processing-time windows and look like a spike, although they happened at a steady rate in event time.</details>

<details><summary>What can you do with events that arrive after their window has been emitted?</summary>Either drop them, while counting and alerting on how many are dropped, or publish a corrected result for the window that includes them, possibly retracting the earlier output.</details>

<details><summary>How do the three timestamps fix an untrustworthy device clock?</summary>The server's receive time minus the device's send time estimates the device clock's offset, assuming network delay is small. Applying that offset to the device's event time gives an estimate of when the event really happened.</details>

## Read in the book

pp. 464–472 (Processing Streams, Uses of Stream Processing, Reasoning About Time).
