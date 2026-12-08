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
