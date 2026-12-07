## Big idea

Most applications today are limited by their data, not by CPU: how much of it there is, how tangled it is, and how fast
it changes. Such [[data-intensive-application|data-intensive applications]] are assembled from standard parts:
databases, caches, search [[index|indexes]], stream and batch processors. Once you glue several of them together behind one
API, you have built a new [[data-system|data system]] of your own, and its guarantees are now your problem.

## Explanation

**Why one umbrella term.** A database and a [[message-broker|message queue]] look different: one answers queries, the other hands
messages from producers to consumers. But both hold data for a while, and modern tools no longer stay in their
boxes. Redis is a datastore that people also use as a queue; Apache Kafka is a queue with the durability you would
expect from a database. Calling them all *data systems* reflects how blurred the categories have become.

**Why you end up composing them.** Many applications need more than any single tool offers. A typical answer is to
split the work: the main database holds the record of truth, Memcached keeps hot results in memory, and Elasticsearch
or Solr serves keyword search. Each tool does one job well, and **application code** is the glue that keeps them
consistent. When a user edits their profile, something has to update the database, invalidate or refresh the cache
entry, and reindex the search document.

**You are now a data system designer.** Clients see only your API, not the parts behind it. If that API promises
that a read after a write shows the new value, you have to deliver that promise across a cache, a database and an
index that know nothing about each other. That raises the questions the rest of the book answers:

- How do you keep data correct and complete when something inside fails?
- How do you keep performance good when part of the system is degraded?
- How do you grow when load increases?
- What does a good API for the whole thing look like?

**Three concerns frame the book.** Many factors shape a design (the team's skills, legacy systems, deadlines, risk
appetite, regulation), but three concerns matter almost everywhere:

1. [[reliability|Reliability]]: keep working correctly when things go wrong.
2. [[scalability|Scalability]]: have a sensible way to cope as data, traffic or complexity grows.
3. [[maintainability|Maintainability]]: let many people, over years, operate and change the system productively.

The rest of Chapter 1 gives each of these words a precise meaning, because they are usually used loosely.

## Diagram

A composite data system: one API, several specialised parts, and application code keeping them in step.

```mermaid
flowchart LR
  C[Client] -->|requests| API[Your API]
  API --> APP[Application code]
  APP -->|read: check first| CACHE[(In-memory cache)]
  APP -->|read miss / write| DB[(Primary database)]
  APP -->|keyword search| IDX[(Full-text index)]
  DB -->|changes| Q[[Message queue]]
  Q --> W[Application code: workers]
  W -->|invalidate or update| CACHE
  W -->|reindex| IDX
  W -->|send| EMAIL[Email, notifications]
```

## Trade-offs

| Approach | You gain | You give up |
| --- | --- | --- |
| One general-purpose database for everything | One source of truth, one consistency model, less to operate | Search, caching or analytics may be slow or awkward |
| Several specialised tools glued by application code | Each job runs on a tool built for it | Your code must keep copies in sync; new failure modes appear between the parts |
| A tool that spans categories (e.g. a durable queue, a datastore used as a queue) | Fewer moving parts | Its guarantees may be weaker in the role it was not designed for; read the fine print |

## In real systems

- A common web stack pairs PostgreSQL or MySQL as the record of truth with Memcached or Redis as a cache and
  Elasticsearch or Solr for search. Keeping the cache and index current is the application's job.
- Redis is often used as a lightweight queue as well as a cache or store.
- Apache Kafka stores messages durably on disk and lets consumers re-read them, which makes it behave partly like a
  database. Later chapters (11 and 12) build whole architectures on that idea.

## Pitfalls and misconceptions

- **"A cache is just an optimisation."** Once clients can read from it, its staleness is part of what your API
  promises. Decide how stale a read may be before you add one.
- **Assuming tools stay in their category.** Choose by access pattern and guarantees, not by label: a "queue" might
  keep data for weeks, and a "database" might be used as a queue.
- **Forgetting the glue is a system too.** The code that syncs a database to an index can fail halfway, run twice or
  fall behind. It needs the same care as the parts it connects.
- **Treating reliability, scalability and maintainability as buzzwords.** Each has a specific meaning in the
  sections that follow; vague use of them leads to vague designs.

## Interview angle

In a system-design interview, every box you add (cache, search cluster, queue) creates a consistency question between
boxes. Interviewers listen for whether you name it. Say which component is the source of truth and how the others
learn about changes.

Sample question: *"Design the backend for a product catalogue with keyword search and a homepage that must load in
under 100 ms. How do the cache and search index stay consistent with the database when a product's price changes?"*

## Check yourself

<details><summary>Why does the book group databases, caches and queues under one term, "data systems"?</summary>Tools increasingly cross categories (Redis as a queue, Kafka with database-like durability), and applications combine several of them behind one API, so the interesting questions are about the combined system.</details>

<details><summary>When you put a cache and a search index next to your database, who keeps them consistent?</summary>Usually your application code. The tools do not know about each other, so the composite system's guarantees are yours to provide.</details>

<details><summary>Name the three concerns Chapter 1 focuses on, in one phrase each.</summary>Reliability: keep working correctly despite faults. Scalability: cope sensibly with growth. Maintainability: keep the system easy for people to run and change.</details>

## Read in the book

pp. 3–6 (chapter opening and "Thinking About Data Systems", including Figure 1-1).
