## Big idea

[[serializability|Serializable isolation]] guarantees that concurrent transactions produce the same result as some
one-at-a-time order, so it prevents every race condition from sections 7.2–7.3. Databases implement it in three ways.
[[serial-execution|Actual serial execution]] runs transactions one by one on a single thread, which needs in-memory
data and [[stored-procedure|stored procedures]]. [[two-phase-locking|Two-phase locking]] makes readers and writers
block each other, with [[predicate-lock|predicate]] or [[index-range-lock|index-range locks]] for phantoms. The third,
serializable snapshot isolation, is section 7.5. The first two are safe, but limited in throughput or unpredictable in
latency.

## Explanation

**Why serializability.** Weak isolation is a sad situation. The levels are hard to understand and inconsistently
implemented; you cannot easily tell from application code whether it is safe at a given level, especially in a large
codebase; and there are no practical tools to detect races, which only show up with unlucky timing. Since the 1970s
researchers have given the same answer: use serializable isolation. It is the strongest level. Even if transactions run
in parallel, the result is as if they had run *serially*, so transactions that are correct on their own stay correct
when concurrent. Why is it not used everywhere? Look at how it is implemented and how it performs (single-node here,
distributed in Chapter 9).

**[[serial-execution|Actual serial execution]].** Remove concurrency entirely: one transaction at a time, on one
thread. The result is serializable by definition. Designers only judged this feasible around 2007, for two reasons:

- RAM became cheap enough to keep the whole active dataset in memory (an [[in-memory-database|in-memory database]]),
  so transactions never wait for disk.
- [[oltp|OLTP]] transactions are usually short, with few reads and writes; long analytic queries are read-only and can
  run on a snapshot outside the serial loop.

VoltDB/H-Store, Redis and Datomic work this way. Avoiding lock coordination can even beat a concurrent system, but
throughput is limited to one CPU core, so transactions must be structured differently.

**Stored procedures instead of interactive transactions.** Early designers imagined one transaction spanning a whole
user flow (searching flights, choosing, entering details, paying). People are slow, so such a database would hold huge
numbers of idle transactions. Instead, OLTP applications commit within a single HTTP request. Even so, transactions are
still *interactive*: the application sends a query, reads the result, sends another, with network round trips between
application and database. A single-threaded database would spend most of its time waiting for the next statement. So
serial-execution systems do not allow interactive multi-statement transactions: the application submits the whole
transaction up front as a [[stored-procedure|stored procedure]], which runs very fast when all data is in memory.

**Pros and cons of stored procedures.** They have been in the SQL standard (SQL/PSM) since 1999 and have a bad
reputation:

- Each vendor has its own dated language (PL/SQL, T-SQL, PL/pgSQL) with a poor library ecosystem.
- Code in the database is harder to debug, version, deploy, test and monitor.
- A badly written procedure can hurt a shared, performance-sensitive database far more than bad application code.

Modern systems use general-purpose languages (VoltDB uses Java or Groovy, Datomic Java or Clojure, Redis Lua). With
in-memory data and no I/O or locking overhead, one thread achieves good throughput. VoltDB even replicates by running
the same procedure on each replica, so procedures must be deterministic (for example, time comes from special
deterministic APIs).

**Partitioning to scale.** One core limits write throughput. If the data can be partitioned so that each transaction
touches only one partition, each partition (one per core) can run its own serial thread, and throughput scales
linearly with cores. Cross-partition transactions must run in lock-step across every partition they touch, and are
vastly slower: VoltDB reported about 1,000 cross-partition writes per second, orders of magnitude below its
single-partition rate, and adding machines does not help. Key-value data partitions easily; data with many secondary
indexes needs a lot of cross-partition coordination.

**When serial execution works.**

- Every transaction is small and fast, because one slow transaction stalls everything.
- The active dataset fits in memory. Cold data could live on disk, but touching it from the single thread is very
  slow; [[anti-caching|anti-caching]] aborts the transaction, loads the data asynchronously and restarts it.
- Write throughput fits on one core, or transactions partition without cross-partition coordination.
- Cross-partition transactions are possible only within a hard limit.

**[[two-phase-locking|Two-phase locking (2PL)]].** For about 30 years, 2PL was the only widely used algorithm for
serializability. (It has nothing to do with two-phase *commit*, Chapter 9.) Dirty-write prevention already makes
writers wait for writers; 2PL is much stricter. Many transactions may read an object while nobody writes it, but
writing requires exclusive access:

- If A has *read* an object and B wants to *write* it, B waits until A commits or aborts, so B cannot change it behind
  A's back.
- If A has *written* an object and B wants to *read* it, B waits too; reading an old version is not allowed.

So under 2PL writers block readers and readers block writers, the opposite of snapshot isolation's mantra. In return it
prevents all the races, including lost updates and write skew. MySQL (InnoDB) and SQL Server use it for serializable;
DB2 uses it for "repeatable read".

**How 2PL works.** Each object has a lock with a *shared* and an *exclusive* mode:

- To read, acquire the lock in shared mode; many transactions can share it, but they wait if someone holds it
  exclusively.
- To write, acquire it in exclusive mode; it waits for any other holder, shared or exclusive.
- Reading and then writing upgrades shared to exclusive, which works like acquiring exclusive directly.
- Locks are held until the transaction ends. Phase one acquires locks while the transaction runs; phase two releases
  them all at commit or abort. (Strictly, this is *strong strict* 2PL.)

With so many locks, A can wait for B while B waits for A: a [[deadlock|deadlock]]. The database detects it and aborts
one transaction, which the application must retry.

**Performance of 2PL.** Throughput and response times are significantly worse than with weak isolation, which is why
not everyone has used it since the 1970s. Locking has overhead, but the main cost is lost concurrency: any two
transactions that *might* race must run one after the other. Transactions have no time limit (they were designed for
interactive use), so waits are unbounded, and queues form on popular objects. Latencies are unstable, high percentiles
are very slow under contention, and one slow transaction, or one that locks a lot of data, can grind the system to a
halt. Deadlocks happen much more often than under lock-based read committed, and each aborted transaction redoes all
its work.

**[[predicate-lock|Predicate locks]].** Serializability must also prevent phantoms. If a transaction has searched for
bookings of room 123 between noon and 1 p.m., no other transaction may insert or change a booking matching that
search (other rooms or times are fine). A predicate lock belongs to all objects matching a search condition, not to
one row:

- To read objects matching a condition, A takes a shared predicate lock on it, and waits if B holds an exclusive lock
  on any matching object.
- To insert, update or delete, A checks whether the old or new value matches any predicate lock; if B holds one, A
  waits for B to finish.

Crucially, a predicate lock covers objects that do not exist yet. 2PL with predicate locks prevents every form of
write skew, so the isolation is serializable.

**[[index-range-lock|Index-range locks]].** Checking many active predicate locks is slow, so most 2PL databases
approximate them with index-range locks (also called *next-key locking*). Making a predicate match *more* objects is
safe: lock room 123 at any time, or every room between noon and 1 p.m. If the query used an index on `room_id`, lock
that index entry; if it used a time index, lock that range of the index. Any conflicting insert, update or delete must
touch the same part of the index, hits the shared lock and waits. This is less precise than a predicate lock but much
cheaper. With no suitable index, the database falls back to a shared lock on the whole table: safe, but bad for
performance.

## Diagram

Two-phase locking: locks are only acquired while the transaction runs and are all released at the end.

```mermaid
flowchart LR
  B["BEGIN"] --> R["read x: shared lock on x"]
  R --> W["write y: exclusive lock on y"]
  W --> U["read then write x: upgrade to exclusive"]
  U --> C["COMMIT or ABORT"]
  C --> REL["release every lock at once"]
  subgraph P1["Phase 1: growing (acquire only)"]
    R
    W
    U
  end
  subgraph P2["Phase 2: shrinking (release all)"]
    REL
  end
```

## Trade-offs

| | Actual serial execution | Two-phase locking |
| --- | --- | --- |
| How it serializes | One transaction at a time on one thread (per partition) | Shared/exclusive locks held to commit, plus predicate or index-range locks |
| Throughput | One core per partition; cross-partition transactions very slow | Reduced by lock waits and deadlock retries |
| Latency | Fast if every transaction is short; one slow one stalls all | Unstable; bad high percentiles under contention |
| Requirements | In-memory data, stored procedures, deterministic code for replication | None special; works with interactive transactions |
| Used by (2017) | VoltDB/H-Store, Redis, Datomic | MySQL and SQL Server serializable; DB2 repeatable read |

## In real systems

- Redis runs commands and Lua scripts (or functions) on a single thread, so a script is effectively a serial
  transaction, and a slow script blocks every client.
- MySQL/InnoDB's `SERIALIZABLE` level turns plain `SELECT`s into shared-locking reads and uses next-key locks on index
  ranges.
- Deadlock errors (`ERROR 1213` in MySQL, `deadlock detected` in PostgreSQL) are normal under locking; applications
  must retry them.

## Pitfalls and misconceptions

- **Confusing 2PL with 2PC.** Two-phase locking is concurrency control; two-phase commit is atomic commitment across
  nodes.
- **Long or interactive transactions under 2PL.** They hold locks and stall everyone queued behind them.
- **Serial execution with a growing dataset.** Once data spills out of memory, the single thread waits on disk.
- **Assuming partitioning keeps serial execution fast.** Cross-partition transactions are orders of magnitude slower.
- **Missing indexes under 2PL.** Range locks degrade into table locks.

## Interview angle

Explain why serializability is the clean answer to write skew and phantoms, then compare implementations: serial
execution (why it became viable, stored procedures, partitioning limits) and 2PL (shared/exclusive locks held to commit,
deadlocks, predicate and index-range locks, unstable latency). Be ready to say why many systems still default to weaker
levels.

## Check yourself

<details><summary>Why do serial-execution databases require stored procedures?</summary>With one thread, an interactive transaction would leave the database idle while it waits for the application's next statement over the network. Submitting the whole transaction as a stored procedure lets it run start to finish without network waits, which, with data in memory, makes it fast.</details>

<details><summary>In 2PL, what happens when transaction B wants to write an object that transaction A has read?</summary>B must wait until A commits or aborts, because A holds a shared lock and writing needs an exclusive lock. Readers block writers (and writers block readers), unlike snapshot isolation.</details>

<details><summary>Why do databases use index-range locks instead of true predicate locks?</summary>Checking a write against many active predicate locks is slow. An index-range lock approximates the predicate by locking a broader range of an index, which is safe (it matches a superset) and cheap, at the cost of sometimes blocking more than necessary.</details>

## Read in the book

pp. 251–261 (Serializability, Actual Serial Execution, Two-Phase Locking).
