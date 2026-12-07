# Exercises

## Exercise 1: Reproduce the anomalies in PostgreSQL

**Goal:** see [[read-skew|read skew]], [[lost-update|lost updates]] and [[write-skew|write skew]] happen in a real
database, and see which [[isolation|isolation level]] or technique stops each one.

**Steps:**

1. Start PostgreSQL in Docker and open two `psql` sessions, A and B. Create `accounts(id, balance)` with two rows of
   500, and `doctors(name, shift_id, on_call)` with Alice and Bob on call.
2. *Read skew:* in A, `BEGIN` (default [[read-committed|read committed]]) and read account 1. In B, transfer 100 from
   account 2 to account 1 and commit. In A, read account 2 and add the two balances. Repeat with
   `BEGIN ISOLATION LEVEL REPEATABLE READ` in A.
3. *Lost update:* in both sessions, `BEGIN`, `SELECT balance FROM accounts WHERE id = 1`, then each
   `UPDATE … SET balance = <value read> + 10` and commit. Check the result. Repeat with `balance = balance + 10`, then
   with `SELECT … FOR UPDATE`, then at `REPEATABLE READ` and note the error the second session gets.
4. *Write skew:* at `REPEATABLE READ`, have both sessions count on-call doctors for the shift, then each set its own
   doctor off call, and commit both. Count again. Repeat with `FOR UPDATE` on the count query, then at `SERIALIZABLE`.
5. *Phantom:* create `bookings(room_id, start_time, end_time)`. Run the check-then-insert booking from both sessions
   with `FOR UPDATE` and see the double booking. Then add an exclusion constraint (`btree_gist`,
   `EXCLUDE USING gist (room_id WITH =, tstzrange(start_time, end_time) WITH &&)`) and retry.

**Hints:** keep the two sessions side by side and interleave statements by hand. Errors such as
`could not serialize access due to concurrent update` are the database aborting a transaction; that is the expected
outcome, and the application should retry.

<details><summary>Solution outline</summary>

- Read committed shows a total of 900; repeatable read (snapshot isolation) shows 1,000 throughout.
- The read-then-write increment loses one update; the atomic `balance = balance + 10`, `FOR UPDATE` and PostgreSQL's
  repeatable read (which aborts the second writer) all prevent it.
- Under repeatable read both doctors go off call (write skew is not detected); `FOR UPDATE` on the rows read makes
  the second session wait and see one doctor; serializable aborts one transaction.
- `FOR UPDATE` cannot lock the absent booking (a [[phantom|phantom]]); the exclusion constraint rejects the overlap.

</details>

## Exercise 2: Build a tiny MVCC store

**Goal:** implement [[snapshot-isolation|snapshot isolation]] with [[mvcc|MVCC]] visibility rules to understand them
from the inside.

**Steps:**

1. In Python, store each key as a list of versions `{value, created_by, deleted_by}`. Keep a global counter of
   transaction IDs and a set of committed and aborted txids.
2. `begin()` returns a transaction with its txid and the set of txids in progress at that moment.
3. `read(tx, key)` returns the version that is visible: created by a committed txid that is lower than `tx.id` and not
   in `tx.in_progress`, and not deleted by such a transaction.
4. `write(tx, key, value)` marks the current visible version `deleted_by = tx.id` and appends a new version. Take a
   per-key write lock (or abort on conflict) to prevent [[dirty-write|dirty writes]].
5. Reproduce the bank transfer from section 7.2 and show that a long reader sees a constant total. Add a garbage
   collector that drops versions invisible to every active transaction.
6. Add first-committer-wins lost-update detection: abort a transaction at commit if a key it wrote was changed by a
   transaction that committed after it started.

**Hints:** treat the visibility rules as a pure function `visible(version, tx)` and unit-test it with the four rules
from the section.

<details><summary>Solution outline</summary>

- The reader's snapshot ignores the transfer's versions because the transfer's txid was in progress or later.
- Garbage collection can drop a version once no active transaction's snapshot could see it.
- First-committer-wins detection turns the lost update into an abort plus retry, as PostgreSQL's repeatable read does,
  but write skew on two different keys still slips through.

</details>

## Exercise 3: Three roads to serializability

**Goal:** implement [[serial-execution|serial execution]], [[two-phase-locking|two-phase locking]] and
[[serializable-snapshot-isolation|SSI]]-style checking on one workload and compare throughput, latency and aborts.

**Steps:**

1. Workload: 1,000 accounts and a mix of transfers (read two balances, write two) and on-call style transactions (read
   a group of rows, write one). Run them from several Python threads, with a small artificial delay per statement to
   mimic interactive round trips.
2. *Serial:* run each transaction as a function on one worker thread fed by a queue (a "stored procedure"). Measure
   throughput, then add one slow 200 ms transaction and watch the p99 latency.
3. *2PL:* give each account a reader-writer lock; take shared locks on read and exclusive on write, hold all until
   commit, and detect [[deadlock|deadlocks]] with a timeout or a wait-for graph, aborting and retrying one
   transaction. Measure throughput, p99 and the deadlock rate as you raise the share of transactions touching a few hot
   accounts.
4. *Optimistic:* reuse the MVCC store from Exercise 2. Record each transaction's read set; at commit, abort if any key
   it read was written by a transaction that committed after it started (a simplified SSI). Measure the abort rate as
   contention grows.
5. Confirm that all three keep the sum of balances constant and never leave a shift with zero doctors on call, while
   plain snapshot isolation from Exercise 2 sometimes does.

**Hints:** `threading.Lock` plus counters is enough for a readers-writer lock. Record per-transaction latency and use
`statistics.quantiles(latencies, n=100)[98]` for p99.

<details><summary>Solution outline</summary>

- Serial execution is fast without the per-statement delay and with short transactions, but one slow transaction
  stalls everything, and interactive delays destroy its throughput.
- 2PL is correct but its p99 grows sharply with contention, and deadlocks appear once transactions lock rows in
  different orders.
- The optimistic checker has the best latency at low contention, but its abort rate (and wasted work) climbs on hot
  accounts.
- Snapshot isolation alone allows the zero-doctors write skew; all three serializable approaches prevent it.

</details>
