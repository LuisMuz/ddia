# Exercises

## Exercise 1: Two kinds of broker, side by side

**Goal:** compare an AMQP-style [[message-broker|message broker]] with a
[[log-based-message-broker|log-based broker]]: load balancing, [[acknowledgment|acknowledgments]] and redelivery,
ordering, [[consumer-offset|offsets]], lag, and replay.

**Steps:**

1. Start RabbitMQ and a single-node Kafka (KRaft mode) with Docker. Write small Python producers and consumers with
   `pika` and `confluent-kafka`.
2. RabbitMQ: publish messages m1 to m20 to one queue with two consumers and manual acknowledgments
   (`basic_qos(prefetch_count=1)`). Kill one consumer in the middle of a message (exit before acknowledging). Log the
   order in which the survivor processes messages and find the reordering.
3. Kafka: create a topic with 3 partitions and produce keyed messages (`user-1` to `user-6`). Run a consumer group with
   2 consumers, then 3, then 4, and note which consumer owns which partition (the fourth stays idle). Check that order
   per key is preserved.
4. Stop one Kafka consumer, keep producing, and watch its lag with `kafka-consumer-groups.sh --describe`. Restart it
   and see it catch up from its committed offset. Commit offsets only every 10 messages, kill the consumer, and count
   the messages it processes twice.
5. Replay: start a new consumer group with `auto.offset.reset=earliest`, or reset an existing group with
   `--reset-offsets --to-datetime`, and reprocess yesterday's messages into a new output file while the original
   consumer keeps running.
6. Set `retention.ms` to 60 seconds and `segment.ms` to 10 seconds on a test topic, pause a consumer for two minutes,
   and show that it has lost the expired messages.

**Hints:** Kafka's log-start offset (`kafka-get-offsets.sh` or `GetOffsetShell` with `--time -2`) shows where the
retained log begins. RabbitMQ marks redelivered messages with a `redelivered` flag, which helps when you log the order.

<details><summary>Solution outline</summary>

- RabbitMQ redelivers the unacknowledged message to the surviving consumer after it has processed later ones, so order
  breaks.
- Kafka assigns whole partitions: parallelism is capped by the partition count, and order holds within each partition.
- A consumer that restarts resumes at its last committed offset, so anything processed after that commit runs again
  (at-least-once delivery).
- Replay is just a new offset, and expired segments are gone for any consumer that has not read them.

</details>

## Exercise 2: Replace dual writes with change data capture, then event-source a cart

**Goal:** reproduce the [[dual-writes|dual-write]] race, replace it with
[[change-data-capture|change data capture]] and [[log-compaction|log compaction]], and build an
[[event-sourcing|event-sourced]] cart with several derived views ([[cqrs|CQRS]]).

**Steps:**

1. With Docker, run PostgreSQL (`wal_level=logical`) and a small search store: OpenSearch, or a second PostgreSQL table
   used as the "index". Write a dual-write updater: set the database, sleep a random 0–50 ms, then set the index. Run two
   updaters concurrently on the same keys and count the keys where the database and the index disagree.
2. Add Kafka Connect with the Debezium PostgreSQL connector. Point it at the products table, consume the change topic,
   and apply the changes to the index in order. Re-run the concurrent writers (now only writing to PostgreSQL) and
   confirm that the index converges to the database.
3. Delete the index and rebuild it. Once from the connector's initial snapshot, and once by setting the change topic to
   `cleanup.policy=compact` and reading it from offset 0. Compare the topic's size before and after compaction, and
   check that deleted rows disappear (tombstones).
4. Event-source a shopping cart: append `ItemAdded`, `ItemRemoved` and `CheckedOut` events to a Kafka topic partitioned
   by cart ID. Validate commands first (no removing an item that is not in the cart, no checkout of an empty cart).
5. Build two projections from the same topic: the current cart contents, and "items most often removed before
   checkout". Introduce a bug in the first projection, notice the bad state, fix the code, and rebuild the projection
   from offset 0.
6. Measure read-your-writes lag: after appending an event, how long until the cart view reflects it? Try one fix, such
   as having the client wait until the view's applied offset reaches the event's offset.

**Hints:** Debezium needs a replication slot and a publication; its example Docker Compose files are a quick start.
Use the cart ID as the message key so that a cart's events stay ordered in one partition.

<details><summary>Solution outline</summary>

- Dual writes leave a noticeable fraction of hot keys permanently different. With CDC, the index applies changes in
  commit order and converges.
- Both rebuilds give the same index. The compacted topic keeps one record per live key, and tombstones remove deleted
  ones after the retention delay.
- The event log keeps removals that a mutable cart table would lose. A fixed projection is rebuilt by replay, and
  the read-your-writes lag is the consumer's processing delay, which waiting on the offset hides.

</details>

## Exercise 3: Event-time windows, a stream join and exactly-once

**Goal:** see [[processing-time|processing-time]] artefacts, window by [[event-time|event time]] with
[[straggler-event|stragglers]], build a [[stream-stream-join|stream-stream join]] and a
[[stream-table-join|stream-table join]], and make an external write effectively once.

**Steps:**

1. Write a Python producer that emits `request` events at a steady 100 per second into Kafka, each carrying its event
   timestamp. Delay 2% of events by 10–90 seconds before sending (simulated offline devices).
2. Write a consumer that counts events per one-minute [[tumbling-window|tumbling window]] by processing time. Stop it
   for two minutes, restart it, and plot the counts: find the false spike. Rewrite it to window by event time and
   compare.
3. Decide when to close an event-time window: emit each minute's count 30 seconds after the window ends, then either
   count the stragglers that arrive later or publish corrections. Plot how many stragglers each policy loses.
4. Add `search` and `click` topics keyed by session ID. Join a click with a search when they are at most 10 minutes
   apart, keeping both sides in dictionaries with expiry. Emit "clicked" results and, when a search expires
   unmatched, "not clicked" results. Compute a click-through rate.
5. Add a `profiles` topic produced by a CDC-like process (compacted, keyed by user ID). Keep a local dictionary built
   from it and enrich each click with the user's country (stream-table join). Change a profile and watch later clicks
   pick up the new value.
6. Write per-country click counts to PostgreSQL. First use `UPDATE ... SET n = n + 1` and commit Kafka offsets only every
   100 messages; kill the consumer and show double counting. Then store the last applied offset per partition in the
   same transaction as the counts, and skip events already applied. Kill it again and show that the counts are exact.

**Hints:** use `confluent-kafka` with `enable.auto.commit=false`. Read timestamps from the message value, not from
`message.timestamp()`, to keep event time explicit. For a framework version, Flink's or Kafka Streams' windowed joins
and exactly-once settings do the same things.

<details><summary>Solution outline</summary>

- Processing-time counts show a dip and then a spike around the restart. Event-time counts stay flat except for the
  late events.
- A longer grace period loses fewer stragglers but delays results. Corrections keep totals exact at the cost of
  rewriting earlier output.
- The search-click join needs state on both sides and an expiry to report searches with no clicks. The enrichment
  uses whatever profile version was current when each click was processed.
- Plain increments plus a lagging offset commit double-count after a crash. Storing the offset with the counts in one
  transaction makes the write idempotent and the result effectively-once.

</details>
