## Big idea

Read committed and snapshot isolation are mostly about what readers see. Concurrent *writers* cause more races. A
[[lost-update|lost update]] happens when two read-modify-write cycles overlap; atomic operations, explicit locks,
automatic detection or [[compare-and-set|compare-and-set]] prevent it. [[write-skew|Write skew]] is subtler: two
transactions read the same data, then update *different* objects, breaking an invariant that spans them. When the
check looks for rows that do not exist yet, a [[phantom|phantom]] is involved, and only serializable isolation (or the
last resort of [[materializing-conflicts|materializing conflicts]]) prevents it reliably.

## Explanation

**Lost updates.** An application reads a value, modifies it and writes it back. If two transactions do this
concurrently, the second write *clobbers* the first, because it was computed without the first change. Common cases:

- incrementing a counter or updating a balance;
- changing part of a complex value, such as appending to a list inside a JSON document;
- two people editing a wiki page and each saving the whole page.

**Fix 1: atomic write operations.** Many databases provide operations that remove the read-modify-write cycle from
application code, such as `UPDATE counters SET value = value + 1 WHERE key = 'foo'`, MongoDB's in-place document
updates and Redis's data structure operations. When the change can be expressed this way, it is usually the best
choice; arbitrary text editing cannot. They are implemented with an exclusive lock held from the read until the update
is applied (*cursor stability*), or by running all atomic operations on one thread. ORMs make it easy to write an
unsafe read-modify-write cycle by accident.

**Fix 2: explicit locking.** When the logic does not fit an atomic operation, lock the rows yourself. In a multiplayer
game, a move must be checked against the game rules before updating a piece's position, so the transaction reads the
piece with `SELECT … FOR UPDATE`, validates the move and updates it; a concurrent reader of that piece waits. It works,
but it is easy to forget a lock somewhere.

**Fix 3: automatic detection.** Let the cycles run in parallel and have the transaction manager abort any transaction
whose update would be lost, forcing a retry. This works efficiently with snapshot isolation: PostgreSQL's repeatable
read, Oracle's serializable and SQL Server's snapshot isolation do it; MySQL/InnoDB's repeatable read did not, so by
some definitions it is not snapshot isolation at all. It is attractive because application code needs nothing special
and so cannot forget it.

**Fix 4: [[compare-and-set|compare-and-set]].** Without transactions, a store may offer an update that applies only if
the value has not changed since it was read; otherwise it does nothing and the cycle must be retried. For example,
`UPDATE wiki_pages SET content = 'new' WHERE id = 1234 AND content = 'old'`. Beware: if the database evaluates the
`WHERE` clause against an old snapshot, the condition can be true despite a concurrent write. Check that your
database's version is safe.

**Lost updates with replication.** Locks and compare-and-set assume a single up-to-date copy. Multi-leader and
leaderless databases accept concurrent writes on several replicas and replicate asynchronously, so those techniques do
not apply. Instead they keep conflicting versions ([[siblings]]) and merge them afterwards. Commutative atomic
operations (incrementing a counter, adding to a set) work well across replicas, which is the idea behind Riak 2.0's
data types. [[last-write-wins|Last write wins]] loses updates, yet it is the default in many replicated databases.

**[[write-skew|Write skew]].** A hospital needs at least one doctor on call per shift. Alice and Bob are both on call,
both feel ill, and both click "go off call" at about the same time. Each transaction checks that at least two doctors
are on call; under snapshot isolation both see 2, both update their *own* record, both commit, and nobody is on call.
It is neither a dirty write nor a lost update, since the transactions write different objects, but it is a race: run
one after the other, the second would have been refused. Write skew generalises lost updates: two transactions read
the same objects and then update some of them (if they update the *same* object, it is a dirty write or lost update).
The options are narrower:

- Atomic single-object operations do not help, since several objects are involved.
- Automatic lost-update detection does not help: PostgreSQL's repeatable read, MySQL's repeatable read, Oracle's
  serializable and SQL Server's snapshot isolation do not detect write skew. True serializable isolation does.
- A database constraint would, but "at least one doctor on call" spans several rows; most databases cannot express
  that, though triggers or materialized views sometimes can.
- Otherwise, explicitly lock the rows the decision depends on: `SELECT * FROM doctors WHERE on_call = true AND
  shift_id = 1234 FOR UPDATE`, then update.

**More write skew.**

- *Meeting rooms:* check for overlapping bookings, insert if none. Two concurrent bookings both see none (PostgreSQL
  range types help, but are rare elsewhere).
- *Multiplayer game:* locking a piece stops two players moving the *same* piece, not two pieces onto the same square.
- *Usernames:* check that a name is free, then create the account; a unique constraint solves this one.
- *Double-spending:* insert a tentative spend, then check that the balance stays positive; two concurrent spends each
  pass alone and together overdraw.

**[[phantom|Phantoms]].** All these follow one pattern: (1) a `SELECT` checks a condition by searching for matching
rows; (2) the application decides whether to proceed; (3) it writes (`INSERT`, `UPDATE` or `DELETE`) and commits,
and that write changes the result step 1 would now give. The steps can come in another order. In the doctors example
the rows written were among those read, so `SELECT FOR UPDATE` can lock them. The other examples check for the
*absence* of rows and then insert one, and there is nothing to lock. A write in one transaction that changes the
result of another transaction's search is a phantom. Under snapshot isolation a query that only reads never sees
one, but a transaction that reads and then writes can still be caught by one, which is how write skew happens.

**[[materializing-conflicts|Materializing conflicts]].** If no object exists to lock, create one: a table with a row
for every room and 15-minute slot for the next six months. A booking transaction first locks the relevant slot rows
with `SELECT FOR UPDATE`, then checks and inserts. The table stores no booking data; it is purely a set of locks that
turns a phantom into a lock conflict on concrete rows. It is hard to get right and leaks concurrency control into the
data model, so it is a last resort; serializable isolation is usually much better (section 7.4).

## Diagram

Write skew in the on-call example: both checks pass on the same snapshot, and the invariant breaks.

```mermaid
sequenceDiagram
  participant A as Alice's transaction
  participant DB as Database (snapshot isolation)
  participant B as Bob's transaction
  A->>DB: count doctors on call
  B->>DB: count doctors on call
  DB-->>A: 2
  DB-->>B: 2
  A->>DB: set Alice off call
  B->>DB: set Bob off call
  A->>DB: COMMIT
  B->>DB: COMMIT
  Note over DB: 0 doctors on call: invariant violated
```

## Trade-offs

| Technique | Prevents | Limitations |
| --- | --- | --- |
| Atomic write operation | Lost updates | Only for changes the database can express (not arbitrary edits) |
| Explicit lock (`SELECT … FOR UPDATE`) | Lost updates; write skew when the rows exist | Easy to forget; cannot lock rows that do not exist yet |
| Automatic lost-update detection | Lost updates | Not in every engine (MySQL repeatable read); not write skew |
| Compare-and-set | Lost updates without transactions | Unsafe if the condition reads an old snapshot |
| Multi-row constraint (trigger, materialized view) | Some write skew | Rarely supported |
| Materializing conflicts | Phantoms, write skew | Error-prone; pollutes the data model |
| Serializable isolation | All of the above | Performance cost (sections 7.4–7.5) |

## In real systems

- Django's `F()` expressions and SQLAlchemy's `update(...).values(x = x + 1)` generate atomic updates; `obj.count += 1;
  obj.save()` is the classic ORM lost update.
- Optimistic locking with a version column (`UPDATE … WHERE id = ? AND version = ?`) is compare-and-set at the
  application level, used by JPA/Hibernate `@Version` and Rails `lock_version`.
- PostgreSQL exclusion constraints on range types prevent overlapping room bookings declaratively, removing that write
  skew.

## Pitfalls and misconceptions

- **Read-modify-write in application code.** Use the database's atomic operations where possible.
- **Assuming snapshot isolation prevents lost updates everywhere.** MySQL's repeatable read does not detect them.
- **Thinking write skew needs the same row.** It arises when transactions write *different* rows based on a shared
  read.
- **Locking the rows you read when the problem is rows that do not exist.** `FOR UPDATE` cannot lock a phantom.
- **Relying on LWW in replicated stores for counters or carts.** Concurrent updates are silently lost.

## Interview angle

Expect "how do you stop double-booking or overselling?" Name write skew and phantoms, then give options in order of
preference: a declarative constraint (unique or exclusion), serializable isolation, `SELECT … FOR UPDATE` when the rows
exist, and materialized lock rows as a last resort. For counters, prefer atomic updates or optimistic version checks.

## Check yourself

<details><summary>What are four ways to prevent lost updates?</summary>Atomic write operations in the database, explicit locks such as SELECT … FOR UPDATE around the read-modify-write cycle, automatic lost-update detection that aborts and retries (in some snapshot isolation implementations), and compare-and-set. In replicated stores, commutative operations or sibling merging instead.</details>

<details><summary>Why is the on-call doctors bug neither a dirty write nor a lost update?</summary>The two transactions update different rows (Alice's and Bob's records), so no write overwrites another. The problem is that both decisions were based on the same read of the shared state, and together they break an invariant spanning both rows: that is write skew.</details>

<details><summary>Why can't SELECT … FOR UPDATE prevent double-booking a meeting room?</summary>The check looks for the absence of conflicting bookings, so the query returns no rows and there is nothing to lock. The conflicting row is inserted concurrently by another transaction: a phantom. You need serializable isolation, a constraint, or materialized lock rows.</details>

## Read in the book

pp. 242–251 (Preventing Lost Updates, Write Skew and Phantoms).
