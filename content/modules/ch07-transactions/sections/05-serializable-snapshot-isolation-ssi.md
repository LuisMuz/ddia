## Big idea

[[serializable-snapshot-isolation|Serializable snapshot isolation (SSI)]] offers full serializability for a small cost
over snapshot isolation. Instead of blocking like 2PL ([[pessimistic-concurrency-control|pessimistic]]), it lets
transactions run on a snapshot and checks at commit whether any of them acted on an outdated premise
([[optimistic-concurrency-control|optimistic]]). It detects stale reads and writes that affect earlier reads, and
aborts the offending transaction. Readers and writers never block each other, latency is predictable, and the cost is
aborts under contention.

## Explanation

**The bleak picture, and a way out.** Serializability by 2PL performs badly; serial execution does not scale; weak
isolation performs well but allows lost updates, write skew and phantoms. SSI, first described in 2008 and the subject
of Michael Cahill's PhD thesis, provides full serializability with a small penalty compared with snapshot isolation.
It powers PostgreSQL's serializable level (since 9.1), and FoundationDB uses a similar algorithm in a distributed
database. In 2017 it was young, but a candidate to become the default.

**Pessimistic vs optimistic.** 2PL is [[pessimistic-concurrency-control|pessimistic]]: if anything *might* go wrong
(another transaction holds a lock), wait until it is safe, like mutual exclusion between threads. Serial execution is
pessimism taken to the extreme, an exclusive lock on the whole database (or partition), made tolerable by keeping
transactions very short. SSI is [[optimistic-concurrency-control|optimistic]]: transactions carry on, hoping all is
well, and at commit the database checks whether isolation was violated. If it was, the transaction aborts and retries;
only serializable executions commit.

- Optimism is an old idea. It does badly under high contention (many transactions on the same objects), because many
  abort, and near maximum throughput the retries add load and make things worse.
- With spare capacity and moderate contention, optimistic schemes tend to beat pessimistic ones.
- Commutative atomic operations reduce contention: concurrent increments of a counter (not read in the same
  transaction) can all apply without conflicting.

SSI differs from earlier optimistic schemes because all reads come from a consistent snapshot; on top of
[[snapshot-isolation|snapshot isolation]] it adds detection of serialization conflicts and decides whom to abort.

**Decisions based on an outdated premise.** Recall write skew: a transaction reads, examines the result and writes
based on it. Under snapshot isolation, that result may be stale by commit time: the *premise* ("two doctors are on
call") is no longer true. The database cannot know how the application uses a query result, so to be safe it assumes
any change to a result may invalidate the transaction's writes, and it must abort transactions that may have acted on
an outdated premise. A query result can have changed in two ways.

**1. Detecting stale MVCC reads** (an uncommitted write happened *before* the read). Under [[mvcc|MVCC]], a snapshot
ignores writes by transactions that had not committed when it was taken. Transaction 43 sees Alice as on call because
transaction 42, which took her off call, has not committed. If 42 has committed by the time 43 wants to commit, 43's
premise is false. So the database records when a transaction ignores another's write because of visibility rules, and
at commit checks whether any ignored write has since committed; if so, it aborts. Why wait until commit? If 43 is
read-only, there is no write skew risk, and the database does not know at read time whether 43 will write. Also, 42
might still abort or remain uncommitted. Avoiding needless aborts preserves snapshot isolation's support for long
read-only snapshots.

**2. Detecting writes that affect prior reads** (the write happens *after* the read). Like index-range locks in 2PL,
SSI records reads on index entries, for example that transactions 42 and 43 read `shift_id = 1234` (or at table level
if there is no index), but these locks do not block. The information is kept only until the transaction and all
concurrent ones have finished. When a transaction writes, it looks up recent readers of the affected data, and the lock
acts as a *tripwire*: it notifies them that what they read may be outdated. Both 42 and 43 are notified about each
other. 42 commits first and succeeds, since 43's write has not taken effect yet; when 43 tries to commit, 42's
conflicting write has committed, so 43 aborts.

**Performance of SSI.**

- *Granularity:* tracking reads and writes precisely means fewer unnecessary aborts but more bookkeeping; coarser
  tracking is faster but aborts more. PostgreSQL also uses theory to prove some executions serializable despite an
  overwritten read, avoiding aborts.
- *Versus 2PL:* nobody waits for locks. Writers do not block readers or vice versa, so latency is far more
  predictable, and read-only queries need no locks at all, which suits read-heavy workloads.
- *Versus serial execution:* not limited to one core. FoundationDB distributes conflict detection over many machines
  and still offers serializable transactions spanning partitions.
- *Abort rate dominates:* a long read-write transaction will likely conflict and abort, so read-write transactions
  should be short (long read-only ones are fine). SSI is probably less sensitive to slow transactions than 2PL or
  serial execution.

**Chapter summary.** Transactions are an abstraction that lets applications pretend some faults and concurrency
problems do not exist: many errors become a simple abort and retry. Simple access patterns (reading and writing one
record) may manage without them, but complex ones benefit hugely; without them, crashes, network cuts, power loss, full
disks and unexpected concurrency leave data inconsistent, for example denormalized copies out of sync. The isolation
levels are characterised by the races they permit:

| Anomaly | What happens | Prevented by |
| --- | --- | --- |
| Dirty read | Reading uncommitted writes | Read committed and stronger |
| Dirty write | Overwriting uncommitted writes | Almost every implementation |
| Read skew | Seeing different parts at different times | Snapshot isolation (MVCC) |
| Lost update | Concurrent read-modify-write cycles clobber each other | Some snapshot isolation implementations automatically; otherwise `SELECT FOR UPDATE` |
| Write skew | Deciding on a premise that is no longer true when writing | Only serializable isolation |
| Phantom | A write changes another transaction's search results | Snapshot isolation for simple reads; index-range locks (or SSI) when writes depend on them |

Weak isolation leaves some of these to the developer (for example explicit locks); only serializability prevents all
of them, via serial execution (simple, if transactions are fast and fit on one core), two-phase locking (the standard
for decades, avoided for its performance) or SSI (optimistic and non-blocking, checked at commit). The ideas apply to
any data model. Distributed transactions bring new challenges (Chapters 8 and 9).

## Diagram

SSI's tripwire: both transactions read the shift, both write; the first to commit wins and the second aborts.

```mermaid
sequenceDiagram
  participant T42 as Transaction 42 (Alice)
  participant DB as Database (SSI)
  participant T43 as Transaction 43 (Bob)
  T42->>DB: read on-call doctors for shift 1234
  T43->>DB: read on-call doctors for shift 1234
  Note over DB: records that 42 and 43 read shift 1234
  T42->>DB: set Alice off call
  DB-->>T43: tripwire: your read may be outdated
  T43->>DB: set Bob off call
  DB-->>T42: tripwire: your read may be outdated
  T42->>DB: COMMIT
  DB-->>T42: ok (43's write not committed yet)
  T43->>DB: COMMIT
  DB-->>T43: abort: premise changed, retry
```

## Trade-offs

| | Two-phase locking | Serial execution | Serializable snapshot isolation |
| --- | --- | --- | --- |
| Style | Pessimistic: block | Pessimistic: one at a time | Optimistic: check at commit |
| Readers vs writers | Block each other | No concurrency | Never block each other |
| Latency | Unstable under contention | Fast unless one transaction is slow | Predictable |
| Scaling | Limited by lock contention | One core per partition | Across cores and machines (FoundationDB) |
| Main cost | Waiting and deadlocks | Throughput ceiling | Aborts under high contention |

## In real systems

- PostgreSQL's `SERIALIZABLE` is SSI: expect SQLSTATE `40001` ("could not serialize access…") and retry the
  transaction; marking read-only transactions `READ ONLY DEFERRABLE` lets them run without risk of abort.
- CockroachDB defaults to serializable isolation, and FoundationDB uses optimistic conflict detection at commit:
  transactions with retries are the normal programming model.
- ORMs and frameworks often provide retry helpers (for example decorators that rerun a function on serialization
  failures) because SSI makes retries part of normal operation.

## Pitfalls and misconceptions

- **"Serializable is too slow to use."** SSI's overhead over snapshot isolation is small for many workloads.
- **No retry logic.** Under SSI (and any optimistic scheme), serialization failures are expected and must be retried.
- **Long read-write transactions under SSI.** They are likely to conflict and abort; keep them short.
- **Optimism under heavy contention.** Many aborts and retries can make a busy system slower.
- **Thinking SSI aborts on any stale read.** It waits until commit and leaves read-only transactions alone.

## Interview angle

Contrast pessimistic and optimistic concurrency control and explain SSI's two checks (stale MVCC reads and writes that
affect prior reads) with the on-call example. Conclude with the practical advice: use serializable isolation when
correctness depends on invariants, keep read-write transactions short, and always retry serialization failures.

## Check yourself

<details><summary>What makes SSI "optimistic", and when does that hurt?</summary>Transactions proceed without blocking on locks, and the database checks at commit whether the execution was serializable, aborting it if not. Under high contention many transactions abort and retry, which wastes work and can overload a busy system.</details>

<details><summary>Why does SSI wait until commit to abort a transaction that read a stale value?</summary>The transaction might be read-only, in which case no write skew is possible, and the other transaction might still abort or stay uncommitted. Waiting avoids unnecessary aborts and keeps long read-only snapshots cheap.</details>

<details><summary>How does SSI detect a write that affects an earlier read?</summary>It records which transactions read which index ranges (or tables). When a transaction writes, it checks those records and notifies recent readers, acting as a tripwire rather than a blocking lock. Whichever conflicting transaction commits second finds that the other's write has committed, and is aborted.</details>

## Read in the book

pp. 261–267 (Serializable Snapshot Isolation, and the chapter summary).
