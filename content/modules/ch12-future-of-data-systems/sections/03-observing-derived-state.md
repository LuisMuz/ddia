## Big idea

Data travels along a [[write-path|write path]], computed eagerly as it arrives, and a [[read-path|read path]], computed
only when someone asks. Derived datasets such as indexes, caches and materialized views are where the two meet, and
choosing them means shifting work between writing and reading. Pushing state changes all the way to clients extends
the write path to the user's screen, so [[offline-first|offline-first]] apps become subscribers to a stream. Treating
reads as events too turns serving a request into a stream join and records what users saw.

## Explanation

**Write path and read path.** Dataflow systems create derived datasets (search indexes, materialized views, predictive
models) and keep them current. Call that the [[write-path|write path]]: written information passes through batch and
stream stages until every derived dataset includes it. You build a derived dataset to query it later; that is the
[[read-path|read path]]: read from the [[derived-data|derived data]], perhaps process it further, and build the response. Together they
cover data's whole journey from collection to consumption. The write path is precomputed eagerly, whether or not anyone
asks (like eager evaluation); the read path runs only on request (like lazy evaluation). The derived dataset is where
they meet, and it embodies a trade-off between work at write time and work at read time.

**Materialized views and caching.** A full-text index shows the trade-off:

- With an index, writes update the entries for every term in a document, and reads look up each query word and combine
  the results with Boolean AND and OR (synonyms).
- Without an index, writes do nothing extra, but every read scans all documents like `grep`, which is very expensive
  for many documents.
- Precomputing results for every possible query would make reads trivial, but the set of possible queries is infinite
  (or, for a finite corpus, exponential in the number of terms).
- A middle ground: precompute results only for the most common queries and serve the rest from the index. That is a
  cache of common queries, or a [[materialized-view|materialized view]], since it must be updated when new documents
  match.

So caches, indexes and materialized views simply move the boundary between the read path and the write path: more work
when writing, to save work when reading. That was the point of Twitter's home timelines in Chapter 1, where the boundary
was even drawn differently for celebrities ([[fan-out|fan-out]] on write versus on read). After 500 pages, the book
comes full circle.

**Stateful, offline-capable clients.** The client/server model, with stateless clients and servers that own the data,
is so common we forget alternatives. Browsers were stateless and useless offline, but single-page apps now keep
client-side UI state and persistent local storage, and mobile apps store much state on the device and need no round
trip for most interactions. Hence renewed interest in [[offline-first|offline-first]] applications that work against a
local database and sync with servers in the background when connected, a big advantage on slow, unreliable mobile
networks. Then device state is a cache of server state: the pixels on screen are a materialized view of the client's
model objects, which are a local replica of state in a remote datacentre.

**Pushing state changes to clients.** A loaded web page does not learn about later server changes until it is reloaded:
it read the data once and treats it as static, a stale cache refreshed only by polling (RSS feeds are basically
polling). Server-sent events (the EventSource API) and WebSockets keep a TCP connection open so the server can push
messages to the browser, reducing staleness. In write-path terms, this extends the write path all the way to the end
user: a client uses the read path once to get its initial state and then follows a stream of changes. Devices will be
offline at times, but that is already solved: like a log consumer resuming from its [[consumer-offset|offset]], each
device is a small subscriber to a small stream and catches up on reconnect.

**End-to-end event streams.** Elm and the React, Flux and Redux toolchain already manage client state by subscribing to
a stream of events (user input, server responses), much like [[event-sourcing|event sourcing]]. Letting the server push
state-change events into that pipeline gives an end-to-end write path: an interaction on one device flows through event
logs, derived systems and stream processors to the screen of someone watching on another device, perhaps in under a
second. Instant messaging and online games already work this way ("real-time" meaning low delay, not hard real-time
guarantees). Why not everything? Because stateless clients and request/response are deeply ingrained in databases,
libraries, frameworks and protocols; many stores support one-request-one-response, few support subscriptions that
return responses over time. Extending the write path to users means moving from request/response to
[[publish-subscribe|publish/subscribe]] dataflow, which the author thinks is worth it for more responsive interfaces and
better offline support. When designing data systems, keep subscribing to changes in mind, not only querying current
state.

**Reads are events too.** A store written by a stream processor and queried by users is the boundary between the two
paths, offering random-access reads that would otherwise require scanning the whole log. Stream processors also keep
state for aggregations and joins, and some frameworks let outside clients query it, making the processor a simple
database. Going further: writes go through a log, but reads are usually transient requests sent straight to the nodes
holding the data. Alternatively, represent reads as events too, send reads and writes through the same stream
processor, and have it emit each read's result to an output stream.

- Then serving requests is a [[stream-table-join|stream-table join]] between the stream of queries and the database,
  with each read routed to the partition holding its data, just as joins copartition their inputs by key. A one-off
  read passes through the join and is forgotten; a subscription stays in the join, matched against
  events that already happened and those still to come.
- Logging reads also helps track causal dependencies and data provenance: you can reconstruct what a user saw before
  deciding. In a shop, the predicted shipping date and stock status shown probably influence whether a customer buys;
  analysing that needs a record of what their query returned. This is the "record what the user saw" idea from section
  12.1. It costs storage and I/O, and reducing that overhead was an open research problem, but if you already log
  requests for operations, making the log the source of requests is a small step.

**Multi-partition data processing.** For single-partition queries, routing queries through streams is overkill, but it
enables distributed execution of complex queries that combine several partitions, reusing the stream processor's
routing, partitioning and joining. Storm's distributed RPC computed how many people saw a URL on Twitter: the union of
the follower sets of everyone who tweeted it, across many partitions. Fraud prevention is another case: scoring a
purchase means looking up reputation scores for the IP address, email, billing and shipping addresses, each in its own
differently partitioned database, a sequence of joins. MPP databases' internal query graphs look similar, so if a
database already does such multi-partition joins, use it; treating queries as streams is an option for large
applications that push past off-the-shelf solutions.

## Diagram

The derived dataset is where the eager write path meets the lazy read path; caches and indexes move that boundary.

```mermaid
flowchart LR
  W["Write path: eager, on every write"] --> D[("Index, cache or view")]
  D --> R["Read path: lazy, on request"]
  D -.-> C["Pushed to subscribed clients"]
```

## Trade-offs

| Design | Work on the write path | Work on the read path |
| --- | --- | --- |
| No index (scan like grep) | None | Scan every document |
| Full-text index | Update entries for every term | Look up terms, combine with AND/OR |
| Cache of common queries | Keep those results current | Lookup for common queries; index for the rest |
| Precompute every query | Infinite | Trivial |

| | Request/response clients | Subscribing clients |
| --- | --- | --- |
| Freshness | Stale until reload or poll | Updated as changes are pushed |
| Offline | Mostly unusable | Works locally, catches up from its offset |
| Infrastructure | Supported everywhere | Needs push channels and change streams |

## In real systems

- WebSockets and server-sent events power live dashboards, chat and collaborative editors, which push changes instead
  of waiting for reloads.
- Offline-first stacks such as CouchDB with PouchDB, Firebase, and local-first tools built on CRDTs keep a local
  database on the device and sync in the background.
- Redux and Elm structure UI state as a reduction over a stream of actions, the client-side counterpart of event
  sourcing.
- Kafka Streams interactive queries let clients read a stream processor's local state stores directly, so the
  processor acts as a simple database.

## Pitfalls and misconceptions

- **Thinking caches and indexes are special.** They are all ways of moving work from the read path to the write path.
- **Precomputing everything.** The write path explodes; precompute only what is read often.
- **Treating a loaded page as current.** Without push or polling, client state is a stale cache.
- **Assuming offline clients need a new design.** Resuming from an offset is the same technique log consumers use.
- **Logging reads without a purpose.** It costs storage and I/O; do it when you need provenance or causality.

## Interview angle

Explain the write path and read path, and how indexes, caches and materialized views move the boundary between them,
using full-text search and Twitter timelines. Discuss pushing changes to clients (WebSockets, server-sent events,
resuming from an offset) and the idea of reads as events: serving a request as a stream-table join, and recording what
users saw for causal tracking.

## Check yourself

<details><summary>What do caches, indexes and materialized views have in common?</summary>Each does extra work on the write path (precomputing or maintaining results) to save work on the read path. They move the boundary between eager and lazy computation.</details>

<details><summary>What does it mean to extend the write path to the end user?</summary>After fetching its initial state once, the client subscribes to a stream of state changes that the server pushes, for example over WebSockets, so its local state stays current. An offline device resumes from its last position when it reconnects.</details>

<details><summary>Why might you record read requests as events?</summary>To treat serving a request as a join that can span partitions, and to record what each user saw before acting, which captures causal dependencies and data provenance (for example, the shipping date shown before a purchase).</details>

## Read in the book

pp. 509–515 (Observing Derived State).
