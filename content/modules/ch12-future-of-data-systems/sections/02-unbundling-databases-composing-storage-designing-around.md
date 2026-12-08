## Big idea

The features inside a database (secondary indexes, materialized views, replication logs, full-text indexes) have
counterparts in the derived systems built with batch and stream processors. Seen this way, an organization's dataflow is
one huge database whose parts run on different machines under different teams. You can unify reads with a
[[federated-database|federated query interface]] or unify writes by [[unbundled-database|unbundling]] index
maintenance into an event log with idempotent consumers, a Unix-style composition of small tools. Applications then
become derivation functions over streams of state changes, closer to a spreadsheet than to code that polls a shared
mutable variable.

## Explanation

**Two philosophies.** Databases, Hadoop and operating systems all store data and let you process and query it, records
in a data model in one case, files in another (though a filesystem may choke on 10 million small files that a database
handles easily). Unix gave programmers a logical but low-level abstraction of hardware: pipes and files as byte
sequences. Relational databases gave them a high-level abstraction hiding on-disk structures, concurrency and crash
recovery: SQL and transactions. Unix is simpler as a thin wrapper around hardware; databases are simpler because a short
declarative query draws on optimizers, indexes, join methods, concurrency control and replication. Both date from the
early 1970s, and the tension is unresolved. The author reads [[nosql|NoSQL]] as applying the Unix approach of low-level
abstractions to distributed OLTP storage. This section tries to combine the best of both.

**Database features have derived-data counterparts.** Databases provide [[secondary-index|secondary indexes]],
[[materialized-view|materialized views]] (precomputed query caches), replication logs and full-text indexes. Chapters 10
and 11 built search indexes, maintained materialized views and replicated changes to derived systems with CDC, the same
ideas outside the database.

- *Creating an index.* `CREATE INDEX` scans a consistent snapshot of the table, extracts and sorts the indexed values,
  writes the index, processes the backlog of writes made since the snapshot (if the table was not locked), and from then
  on updates the index with every transaction. That is how a new follower is set up and how CDC is bootstrapped. In
  effect the database [[reprocessing|reprocesses]] existing data to derive a new view (from a snapshot of state rather
  than a full log, but the two are closely related).
- *The meta-database of everything.* So an organization's dataflow looks like one huge database. Every batch, stream or
  ETL process that moves data from one place and form to another acts like the subsystem keeping indexes or views up to
  date: processors are elaborate triggers, stored procedures and view-maintenance routines, and derived systems are
  index types, provided by different software on different machines run by different teams.

**Two ways to compose storage.** If no single data model or storage format suits every access pattern, tools can still
form a cohesive system in two ways:

- *[[federated-database|Federated databases]] (unifying reads):* one query interface over many storage engines and
  processing methods, also called a *polystore*; PostgreSQL's foreign data wrappers are an example. Specialized
  applications still use the engines directly. It follows the relational tradition: one integrated system, a
  high-level language, elegant semantics, a complicated implementation.
- *[[unbundled-database|Unbundled databases]] (unifying writes):* federation does not synchronize writes. Within one
  database, a consistent index is built in; across systems, every change must still reach every right place despite
  faults. Making it easy to plug systems together reliably, through CDC and event logs, unbundles the database's
  index-maintenance features across technologies. It follows the Unix tradition of small tools that do one thing well,
  a uniform low-level API (pipes), and a higher-level language to compose them (the shell).

**Making unbundling work.** Federated reads need mapping one data model to another, which is manageable; keeping writes
in sync is the harder problem. Distributed transactions across heterogeneous systems are the wrong answer in the
author's view. Transactions within one storage or [[stream-processing|stream processing]] system are feasible (some stream processors use
them for exactly-once), but across technologies built by different groups there is no standard protocol. An
asynchronous, ordered event log with [[idempotence|idempotent]] consumers is a much simpler abstraction, and feasible
across heterogeneous systems. Its big advantage is loose coupling:

1. *System level.* If a consumer is slow or fails, the log buffers its messages; the producer and other consumers carry
   on, and the faulty consumer catches up later without missing data. The fault is contained, whereas synchronous
   distributed transactions escalate local faults into large failures.
2. *Human level.* Different teams can build, improve and run components independently, each doing one thing well
   behind well-defined interfaces. Event logs are strong enough to carry fairly strong consistency (durability and
   ordering) yet general enough for almost any data.

**Unbundled versus integrated systems.** Unbundling will not replace databases. They are still needed for stream
processors' state and for serving the outputs of batch and stream jobs, and specialized engines such as MPP warehouses
remain best for their workloads. Every extra piece of infrastructure brings a learning curve, configuration and
operational quirks, so deploy as few moving parts as possible; an integrated product can also perform better and more
predictably on the workloads it was designed for. Building for scale you do not need is premature optimization. The
goal of unbundling is breadth, not depth: good performance across far more workloads than any one product covers. If
one technology does everything you need, just use it; composition only pays off when no single product meets your
requirements.

**What is missing.** There is no unbundled equivalent of the Unix shell yet: a high-level, declarative language for
composing storage and processing systems. The author would like to write `mysql | elasticsearch`, the unbundled
`CREATE INDEX`: index every MySQL document in Elasticsearch, then keep applying every change, with no custom code, for
almost any pair of systems. Likewise, caches could be declared as materialized views of complex queries, including
recursive graph queries and application logic. Early research such as *differential dataflow* points that way.

**Designing applications around dataflow.** Composing specialized storage and processing with application code is also
called the "database inside-out" approach, after the author's 2014 talk. It is a design pattern, not a grand new
architecture, assembled from others' ideas: dataflow languages (Oz, Juttle), functional reactive programming (Elm),
logic programming (Bloom), and the term "unbundling" from Jay Kreps. Spreadsheets have dataflow abilities far beyond most
programming languages: change a cell, and every formula depending on it recalculates. Data systems should do the same:
when a record changes, every index, cached view and aggregate that depends on it should update automatically and
reliably. Unlike VisiCalc in 1979, they must also be fault-tolerant, scalable and durable, and integrate technologies
from many groups and languages.

**Application code as a derivation function.** Every derived dataset comes from a transformation function:

- a secondary index picks out the indexed values from each row and sorts by them;
- a full-text index applies language detection, word segmentation, stemming or lemmatization, spelling correction and
  synonyms, then builds an inverted index;
- a machine learning model is derived from training data by feature extraction and statistics, and its predictions are
  derived from new inputs and the model;
- a cache holds data aggregated as the UI will display it, so UI changes may change the cache's definition and require
  rebuilding it.

Secondary indexes are so common that `CREATE INDEX` is built in. Full-text search gets basic built-in support with
domain-specific tuning; machine learning features are notoriously application-specific. Non-standard derivations need
custom code, and that is where databases struggle: triggers, stored procedures and user-defined functions have been an
afterthought.

**Separating application code from state.** Databases could in theory host arbitrary code like an operating system,
but they fit modern development poorly: dependency and package management, version control, rolling upgrades,
monitoring, metrics, network calls and integration with external systems. Mesos, YARN, Docker and Kubernetes do one
thing well, running application code. So let some parts specialize in durable storage and others in running code. Most
web applications are *[[stateless-service|stateless services]]*: any request can go to any server, which forgets it
afterwards, so servers come and go freely, and state lives in a database ("the separation of Church and state", a joke
on Alonzo Church's lambda calculus having no mutable state). The database then acts as a mutable shared variable
accessed over the network. But most languages cannot subscribe to a variable's changes, only reread it (the observer
pattern must be hand-built), and databases inherited that passivity: to learn about changes you poll. Subscribing to
changes was only beginning to appear.

**Dataflow: state changes and code working together.** Instead of treating the database as a passive variable, think
about the interplay between state, state changes, and the code that processes them: code responds to state changes in
one place by triggering state changes in another. This is the idea behind treating a database's change log as a stream,
behind actors responding to messages, and behind the 1980s *tuple spaces* model; inside a database, it is what triggers
and index updates do. Unbundling applies it outside the database to caches, search indexes, machine learning and
analytics, using stream processing and messaging. But maintaining [[derived-data|derived data]] is not the same as running asynchronous
jobs, which traditional messaging was designed for:

- *Order matters.* Views derived from the same log must process events in the same order to stay consistent with each
  other; many brokers reorder on redelivery, and [[dual-writes|dual writes]] are ruled out.
- *Fault tolerance is essential.* Losing one message leaves a derived dataset permanently out of sync, so delivery and
  state updates must be reliable (many actor systems keep state and messages only in memory).

Stable ordering and fault-tolerant processing are stringent, yet far cheaper and more robust than distributed
transactions, and modern stream processors provide them at scale while running application code as operators. Like
Unix tools joined by pipes, operators take streams of state changes as input and produce streams of state changes.

**Stream processors and services.** [[service-oriented-architecture|Service-oriented]] designs (microservices) split
functionality into services that talk through synchronous requests such as REST, mainly for organizational
scalability: teams work and deploy independently. Composed stream operators share that loose coupling, but communicate
through one-way, asynchronous message streams, which also improves fault tolerance and performance. Example: a purchase
priced in one currency and paid in another needs the current exchange rate.

1. *Microservices:* the purchase code queries an exchange-rate service or database at purchase time.
2. *Dataflow:* the purchase code subscribes to exchange-rate updates in advance, stores the current rate in a local
   database, and queries it locally when a purchase arrives.

The second replaces a synchronous network request with a local query, which is faster and survives the other service's
failure: the fastest, most reliable network request is none at all. (Caching the rate in the microservice also works,
but keeping the cache fresh means polling or subscribing, which is the dataflow approach.) It is a
[[stream-table-join|stream-table join]] of purchases and rate updates, and it is time-dependent: reprocessing purchases
later requires the historical rate at purchase time, whichever approach you use. Subscribing to changes instead of
querying state on demand moves us toward the spreadsheet model, and despite open questions such as time-dependent joins,
the author finds dataflow a very promising direction.

## Diagram

Two ways to look up an exchange rate when processing a purchase: a synchronous request, or a local copy kept current by
a stream.

```mermaid
flowchart LR
  P1["Purchase service"] -- "request per purchase" --> R1["Exchange-rate service"]
  U["Rate updates stream"] --> L[("Local rate table")]
  L -- "local lookup" --> P2["Purchase operator"]
```

## Trade-offs

| | Federated database (unify reads) | Unbundled database (unify writes) |
| --- | --- | --- |
| Tradition | Relational: one integrated query language | Unix: small tools, uniform interface |
| Solves | Querying across many stores | Keeping many stores in sync |
| Mechanism | Map data models into one interface | Event log plus idempotent consumers |
| Example | PostgreSQL foreign data wrappers | CDC into Kafka, consumers update indexes |

| | Synchronous service call | Dataflow (subscribe and store locally) |
| --- | --- | --- |
| Latency | Network round trip per request | Local lookup |
| Other service down | Request fails | Keeps working with the latest known data |
| Freshness | Current at request time | As fresh as the stream |
| Reprocessing history | Needs historical lookups | Needs a time-versioned join |

## In real systems

- PostgreSQL foreign data wrappers (`postgres_fdw`, `mysql_fdw` and others) and engines such as Trino query many stores
  through one SQL interface, a federated approach.
- Kafka Connect source and sink connectors are close to the `mysql | elasticsearch` idea: CDC from one system into a
  topic, then a sink that keeps another system updated, configured rather than coded.
- Materialize and similar systems built on differential dataflow maintain SQL materialized views incrementally as their
  inputs change.
- Many teams keep local, stream-fed copies of reference data (prices, exchange rates, feature flags) to avoid
  synchronous calls on hot paths.

## Pitfalls and misconceptions

- **Unbundling when one product would do.** Each extra system adds operational burden; compose only when no single
  product fits.
- **Using a task queue to maintain derived data.** Redelivery reorders messages, and lost messages leave views
  permanently wrong.
- **Treating "database inside-out" as a new architecture.** It is a design pattern built from older ideas.
- **Putting complex application logic in stored procedures.** Deployment, versioning and monitoring are poor there;
  run code in systems built for it.
- **Forgetting time-dependence when replacing calls with streams.** Reprocessing needs the historical value.

## Interview angle

Explain how `CREATE INDEX` mirrors setting up a follower and bootstrapping CDC, and how an organization's dataflow is
like one big database. Contrast federation with unbundling, argue for logs with idempotent consumers over cross-system
transactions, and discuss when an integrated product is the better choice. Walk through replacing a synchronous service
call with a stream-table join, including the time-dependence caveat.

## Check yourself

<details><summary>What does CREATE INDEX have in common with bootstrapping change data capture?</summary>Both take a consistent snapshot, derive a new representation from it, process the changes made since the snapshot, and then keep the new representation updated with every subsequent write.</details>

<details><summary>Why does the author prefer an event log with idempotent consumers to distributed transactions across systems?</summary>There is no standard transaction protocol across heterogeneous systems, and synchronous transactions spread one participant's failure to everyone. A log buffers for slow or failed consumers, contains faults, lets them catch up, and is simple enough to implement anywhere.</details>

<details><summary>How is maintaining derived data different from running asynchronous jobs?</summary>Derived data needs every change processed, in a stable order, with no message lost, or the views drift permanently out of sync. Job queues tolerate reordering and are designed around redelivery to any worker.</details>

## Read in the book

pp. 499–509 (Unbundling Databases: Composing Data Storage Technologies, Designing Applications Around Dataflow).
