## Big idea

[[batch-processing|Batch jobs]] assume [[bounded-data|bounded]] input, but most data never stops arriving. Instead of chopping it into daily
or hourly chunks, [[stream-processing|stream processing]] handles each [[event|event]] shortly after it happens. Events
travel from producers to consumers through messaging systems, and the key design questions are what happens when
consumers fall behind and what happens when nodes crash. Traditional [[message-broker|message brokers]] delete messages
once they are acknowledged; [[log-based-message-broker|log-based brokers]] such as Kafka keep them in a partitioned,
append-only log, so consumers can replay history, just as batch jobs can rerun over files.

## Explanation

**Why streams.** Chapter 10's input was bounded, so a job knew when it had read everything (a sort must see its last
record before emitting its first). Real data is unbounded: users produced data yesterday, today and tomorrow, and the
dataset is never complete. Batch systems therefore cut it into fixed slices, such as a day's data processed each night,
which means output lags a day behind. Processing smaller slices more often, and finally every event as it happens, is
stream processing. "Stream" means data made available incrementally over time, as in Unix stdin and stdout, lazy lists,
file input streams, TCP connections or audio and video delivery. This chapter treats event streams as the unbounded
counterpart of batch data: how they are transmitted, how they relate to databases, and how they are processed.

**Events, producers and topics.** In streaming, a record is an [[event|event]]: a small, self-contained, immutable
object describing something that happened at some time, usually with a [[time-of-day-clock|time-of-day]] timestamp. It
may be a user action (a page view, a purchase), a machine measurement (a temperature reading, CPU use), or one line of
a web server log. It is encoded as text, JSON or a binary format (Chapter 4), so it can be stored or sent over the
network. A *producer* (publisher, sender) generates an event once, and potentially many *consumers* (subscribers,
recipients) process it. Related events are grouped into a [[topic|topic]] or stream, as a filename groups related
records.

**Why not just poll a database?** A producer could write events to a datastore and consumers could poll for new ones,
which is essentially what a daily batch job does. But for low delays, frequent polling is expensive: the more often you
poll, the fewer requests find anything new. Consumers should be *notified* instead. Databases support this poorly
(triggers are limited and were something of an afterthought), so specialized tools exist for delivering event
notifications.

**Messaging systems.** A messaging system pushes each event to consumers. A Unix pipe or TCP connection is the simplest
one, but connects exactly one sender to one receiver; messaging systems let many producers write to a topic and many
consumers read it, the [[publish-subscribe|publish/subscribe]] model. Systems differ widely, and two questions sort
them out:

1. *What if producers are faster than consumers?* The system can drop messages, buffer them in a queue, or apply
   [[backpressure|backpressure]] (flow control), blocking the producer, as Unix pipes and TCP do with their small
   buffers. If it buffers, ask what happens as the queue grows: does it crash when memory runs out, or spill to disk,
   and how does that affect performance?
2. *What if nodes crash or go offline?* Durability takes disk writes and/or replication, which cost something. If
   occasional loss is acceptable, the same hardware gives higher throughput and lower latency.

Whether loss is acceptable depends on the application. Periodic sensor readings and metrics can miss a data point
(though heavy loss can silently make metrics wrong), but counting events needs reliable delivery, since every lost
message is a wrong count. Batch processing offered a strong guarantee (failed tasks are retried and their partial output
discarded, so the result is as if nothing failed); later in the chapter we look for similar guarantees in streaming.

**Direct messaging.** Some systems connect producers and consumers without an intermediary:

- UDP multicast carries low-latency financial feeds such as stock prices; application-level protocols recover lost
  packets, so the producer must remember what it sent.
- Brokerless libraries such as ZeroMQ and nanomsg implement publish/subscribe over TCP or IP multicast.
- StatsD and Brubeck collect metrics over unreliable UDP, so counters are at best approximate.
- *Webhooks*: a service registers a callback URL with another service, which makes an HTTP request to it whenever an
  event occurs.

These work in their niche but require the application to accept possible loss, and they tolerate few faults: they
assume producers and consumers are always online. An offline consumer misses messages, and if a producer that was
retrying crashes, its retry buffer is lost.

**Message brokers.** The common alternative is a [[message-broker|message broker]] (message queue): essentially a
database optimized for message streams, running as a server that producers write to and consumers read from. Clients
can come and go, and durability becomes the broker's problem (some keep messages only in memory, others write them to
disk). Faced with slow consumers, brokers usually queue without limit rather than drop or apply backpressure.
Consumers are therefore asynchronous: a producer waits only for the broker to confirm it has buffered the message, and
delivery happens later, usually within a fraction of a second, but much later if there is a backlog.

**Brokers compared with databases.** Some brokers even take part in two-phase commit via XA or JTA, but there are
practical differences:

- Databases keep data until it is explicitly deleted; most brokers delete a message once it has been delivered, so they
  are not long-term storage.
- Brokers assume short queues and a small working set. If consumers are slow and messages pile up (perhaps spilling to
  disk), each message takes longer and throughput can drop.
- Databases offer secondary indexes and search; brokers offer subscriptions to topics matching a pattern. Both let a
  client select the data it wants.
- A database query returns a point-in-time snapshot and does not tell you when the result changes; a broker supports
  no arbitrary queries, but notifies you when new data arrives.

This traditional view is captured by the JMS and AMQP standards and implemented by RabbitMQ, ActiveMQ, HornetQ, Qpid,
TIBCO EMS, IBM MQ, Azure Service Bus and Google Cloud Pub/Sub.

**Multiple consumers.** Two patterns, which can be combined:

- *Load balancing*: each message goes to one consumer, so consumers share the work; useful when messages are expensive
  and you want to add consumers to parallelize (several clients on one AMQP queue; a JMS shared subscription).
- *Fan-out*: each message goes to every consumer, so independent consumers each "tune in" to the same broadcast, like
  several batch jobs reading the same file (JMS topic subscriptions; AMQP exchange bindings).
- Combined: several [[consumer-group|consumer groups]] each receive every message, while within a group each message
  goes to one member.

**Acknowledgments and redelivery.** A consumer may crash after receiving a message but before (fully) processing it.
So consumers send an [[acknowledgment|acknowledgment]] when they finish, and only then does the broker remove the
message. If the connection closes or times out without one, the broker redelivers the message to another consumer. (The
message may in fact have been processed and only the acknowledgment lost; handling that needs atomic commit.) Combined
with load balancing, redelivery reorders messages: if consumer 2 crashes while processing m3 and consumer 1 is busy
with m4, m3 is redelivered to consumer 1, which processes m4, m3, m5. Brokers try to preserve order (JMS and AMQP
require it), but load balancing plus redelivery inevitably breaks it. A separate queue per consumer avoids this. Order
does not matter for independent messages, but it does when messages depend causally on each other.

**Partitioned logs.** A network packet or a request is transient, and even brokers that write messages to disk delete
them soon after delivery. Databases and files are the opposite: data stays until someone deletes it. That difference
matters for [[derived-data|derived data]]. Batch jobs can be rerun freely because their input is read-only, but with AMQP/JMS-style
messaging, receiving is destructive: acknowledging deletes the message, so rerunning a consumer will not give the same
result, and a new consumer sees only messages sent after it subscribed. Log-based message brokers combine durable
storage with low-latency notification.

- *Logs as message storage.* A log is an [[append-only-log|append-only]] sequence of records on disk, as in
  log-structured storage, write-ahead logs and replication logs. A producer appends a message; a consumer reads
  sequentially and, at the end, waits to be notified of new messages, much like `tail -f`.
- *Partitioning.* To exceed one disk's throughput, a topic is split into partitions hosted on different machines, each
  an independent log. Within a partition the broker gives each message a monotonically increasing *offset*, so messages
  in a partition are totally ordered; there is no order across partitions.
- Apache Kafka, Amazon Kinesis Streams and Twitter's DistributedLog work this way (Google Cloud Pub/Sub has a similar
  architecture but a JMS-style API). Though every message is written to disk, partitioning across machines gives
  millions of messages per second, and replication gives fault tolerance.

**Logs compared with traditional messaging.** Fan-out is trivial: consumers read the log independently, and reading
deletes nothing. For load balancing, the broker assigns whole *partitions* to the members of a consumer group, and each
member reads its partitions sequentially on a single thread. This coarse-grained scheme has downsides: a topic can have
at most as many consumers sharing the work as it has partitions, and one slow message delays everything behind it in
its partition ([[head-of-line-blocking|head-of-line blocking]]). So JMS/AMQP brokers suit expensive messages that you
want to parallelize one by one when order matters little; logs suit high-throughput streams of quick messages where
order matters.

**Consumer offsets.** Because a partition is read in order, the broker need not track an acknowledgment per message.
Everything below a consumer's [[consumer-offset|offset]] has been processed, and everything above has not, so the broker
just records offsets periodically. Less bookkeeping and more batching and pipelining raise throughput. The offset is
like the log sequence number a follower uses to resume replication after a disconnect: the broker acts as leader and
the consumer as follower. If a consumer fails, another member of its group takes over its partitions from the last
recorded offset, so messages processed after that offset but not yet recorded are processed twice (dealt with later in
the chapter).

**Disk space usage.** An append-only log would fill the disk, so it is split into segments, and old segments are deleted
or archived. A consumer that falls so far behind that its offset points to a deleted segment misses messages: the log
is a bounded, circular (ring) buffer, but a very large one on disk. Back of the envelope with 2017 hardware: a 6 TB drive
written sequentially at 150 MB/s fills in about 11 hours, and the ratio holds across many drives and machines. Since
deployments rarely write at full bandwidth, logs typically hold days or weeks of messages. Throughput stays roughly
constant however long you retain messages, because every message is written to disk anyway, unlike in-memory brokers,
which slow down sharply once they start spilling to disk.

**When consumers cannot keep up.** In the drop, buffer or backpressure taxonomy, a log is buffering with a large but
fixed-size buffer. A consumer that falls behind the retention window loses the oldest messages, so monitor consumer lag
and alert; the buffer is big enough for an operator to fix the consumer in time. Only the lagging consumer is affected,
which is a big operational advantage: you can consume a production log for development, testing or debugging without
disturbing production. A stopped consumer uses no resources except its stored offset, whereas a traditional broker keeps
accumulating messages for an abandoned queue until someone deletes it.

**Replaying old messages.** Consuming from a log is read-only, like reading a file. The only side effect, besides the
consumer's output, is the offset moving forward, and the consumer controls it: start a copy with yesterday's offsets,
write the output elsewhere, and reprocess a day of messages, as many times as you like with different code. That makes
log-based messaging like batch processing (derived data cleanly separated from input by a repeatable transformation),
which encourages experimentation, eases recovery from bugs, and makes logs a good way to integrate dataflows across an
organization.

## Diagram

A log-based broker: producers append to partitions, and each consumer group tracks its own offset in each partition.

```mermaid
flowchart LR
  P["Producers"] -- "append" --> T0["Partition 0: offsets 0..812"]
  P -- "append" --> T1["Partition 1: offsets 0..790"]
  T0 -- "read from offset 805" --> GA["Consumer group A"]
  T1 -- "read from offset 790" --> GA
  T0 -- "replay from offset 0" --> GB["Consumer group B"]
```

## Trade-offs

| | AMQP/JMS-style broker | Log-based broker (Kafka, Kinesis) |
| --- | --- | --- |
| After delivery | Message deleted on acknowledgment | Message kept until its segment expires |
| Load balancing | Per message, to any consumer | Per partition, one consumer each |
| Ordering | Lost when load balancing meets redelivery | Total order within a partition |
| Progress tracking | Acknowledgment per message | One offset per partition |
| Slow consumer | Queue grows; broker may slow down | Only that consumer lags; may miss expired data |
| Replay | Not possible | Reset the offset |
| Best for | Expensive, independent messages | High-throughput, order-sensitive streams |

## In real systems

- Kafka consumer groups assign each partition to one consumer in the group, and committed offsets are stored in an
  internal topic; `kafka-consumer-groups.sh --describe` shows each consumer's lag.
- Kafka's retention is set per topic by time or size (`retention.ms`, `retention.bytes`), and tiered storage (early access in 3.6, production-ready
  in 3.9) moves old segments to object storage, lengthening the replay window.
- RabbitMQ queues with several consumers load-balance messages, and unacknowledged messages are requeued when a
  consumer's channel closes; RabbitMQ Streams add an append-only, replayable log type.
- Stripe webhooks deliver events by HTTP POST to a registered URL and retry failed deliveries with exponential backoff
  for up to three days, so receivers must tolerate duplicates.

## Pitfalls and misconceptions

- **Assuming message order survives load balancing.** Redelivery after a consumer crash reorders messages.
- **Using a traditional broker as storage.** Messages vanish once acknowledged, and long queues hurt throughput.
- **More consumers than partitions.** Extra consumers in a group sit idle; add partitions to scale.
- **Ignoring consumer lag.** A consumer that falls past the retention window silently loses messages.
- **Treating UDP metrics as exact counts.** Lost packets make StatsD-style counters approximate.

## Interview angle

Compare a JMS/AMQP broker with Kafka: deletion versus retention, per-message versus per-partition load balancing,
acknowledgments versus offsets, ordering, and replay. Explain the drop, buffer or backpressure choice, why a slow Kafka
consumer does not hurt others, and the "disk as a huge ring buffer" calculation.

## Check yourself

<details><summary>Why does load balancing combined with redelivery reorder messages?</summary>If a consumer crashes while processing a message, the broker redelivers it to another consumer, which may already have processed later messages, so the redelivered one is handled after them.</details>

<details><summary>Why can a log-based broker track progress with one number per partition?</summary>Each partition is consumed sequentially, so every message below the consumer's offset has been processed and every message above it has not. The broker only needs to record the offset periodically, not an acknowledgment for each message.</details>

<details><summary>What happens to a Kafka consumer that falls far behind, and who else is affected?</summary>If its offset points into a segment that has already been deleted, it misses those messages. Only that consumer is affected; others keep reading normally, which is why consumer lag should be monitored.</details>

## Read in the book

pp. 439–451 (chapter introduction, Transmitting Event Streams: Messaging Systems, Partitioned Logs).
