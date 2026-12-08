# Exercises

## Exercise 1: One ordered log, many derived views

**Goal:** see [[dual-writes|dual writes]] diverge, then [[data-integration|integrate]] a database and a search index by
deriving the index from the database's change log, and use [[reprocessing|reprocessing]] to migrate to a new view
gradually.

**Steps:**

1. Run PostgreSQL, Kafka and OpenSearch (or Elasticsearch) with Docker Compose. Create a `products` table.
2. Write a small service that writes each product update to PostgreSQL and then to the search index. Run two clients
   that update the same products concurrently with different values, and count how many products disagree between the
   two stores afterwards.
3. Replace the dual writes: the service writes only to PostgreSQL. Add Debezium to capture changes into a Kafka topic,
   and a consumer that applies them to the index in order, keyed by product ID so updates to one product stay in one
   partition. Repeat the concurrent test and confirm the stores agree.
4. Make the consumer [[idempotence|idempotent]]: use the product ID as the document ID and skip a change whose source
   position (the log sequence number Debezium records) is not newer than the one stored with the document. Kill and
   restart it mid-stream and confirm nothing is lost or duplicated.
5. Build a second view from the same topic: a per-category summary table with a different shape. Reprocess the topic
   from the beginning to fill it, keep it current, and route a configurable percentage of reads to it. Move from 5% to
   100% and back to show the migration is reversible.

**Hints:** set the topic's cleanup policy to `compact` so reprocessing starts from the latest version of each product.
Debezium's change events include `before`, `after` and source metadata such as the LSN.

<details><summary>Solution outline</summary>

- With dual writes, concurrent updates are applied in different orders by the two stores, so some products end up with
  different values for good.
- With CDC as the only path into the index, PostgreSQL decides the order and the index replays it, so the two agree
  (barring bugs).
- Using the product ID as document ID and comparing source positions makes replays harmless after a crash.
- The summary view is derived independently from the same log. Both views exist side by side, so switching traffic
  either way is safe, which is the dual-gauge approach.

</details>

## Exercise 2: Replace a service call with a stream, and push changes to the browser

**Goal:** turn a synchronous lookup into a [[stream-table-join|stream-table join]], then extend the
[[write-path|write path]] to a browser that catches up after going offline.

**Steps:**

1. Write an exchange-rate service with an HTTP endpoint and a checkout service that calls it on every purchase. Add
   random latency and occasional outages to the rate service and measure checkout latency and failures.
2. Have the rate service also publish each rate change to a Kafka topic. Change the checkout service to consume that
   topic into a local SQLite table and look rates up locally. Repeat the measurements with the rate service down.
3. Reprocess yesterday's purchases. Show that joining with the current table gives different totals, then store rates
   with a validity interval and join on each purchase's event time to reproduce the originals.
4. Add a WebSocket (or server-sent events) endpoint that pushes each new checkout total to a browser dashboard. Give
   every message its topic offset, and have the page send its last offset when it reconnects so the server replays what
   it missed.
5. Disconnect the browser's network for a minute while purchases continue, reconnect, and confirm the dashboard ends up
   with every purchase exactly once.

**Hints:** `confluent-kafka` for Python and FastAPI's WebSocket support keep this small. Store the last offset in
`localStorage` so it survives a page reload.

<details><summary>Solution outline</summary>

- The synchronous design inherits the rate service's latency and fails when it is down. The stream-fed local table
  answers in microseconds and keeps working with the last known rates.
- Reprocessing with the current table is time-dependent and wrong; a versioned table joined by event time is
  deterministic.
- The page fetches state once and then follows pushed changes. Resuming from its last offset is the same technique a
  log consumer uses, so no update is missed or applied twice.

</details>
