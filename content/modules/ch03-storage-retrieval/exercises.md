# Exercises

## Exercise 1: Build a tiny log-structured store

**Goal:** grow the chapter's two-line database into a small [[lsm-tree|LSM-tree]] and feel each trade-off.

**Steps:**

1. In Python, write `set(key, value)` that appends `key,value` to a file and `get(key)` that scans for the last match.
   Time `get` with 10,000 and 100,000 records.
2. Add an in-memory dict from key to byte offset (a [[hash-index|hash index]]). Rebuild it on start-up by scanning
   the file. Time `get` again.
3. Roll to a new [[log-segment|segment]] every 1 MB. Write a background `compact()` that merges closed segments,
   keeps the latest value per key, and honours [[tombstone|tombstones]] written by `delete(key)`.
4. Replace the dict with a [[memtable]] (a sorted dict, or `bisect` on a list) that flushes to sorted segment files
   ([[sstable|SSTables]]) with a sparse index of every 100th key. Add a write-ahead log for the memtable and test
   recovery by killing the process mid-run.
5. Add a `range(lo, hi)` query and compare it with step 2's hash-index version.

**Hints:** store offsets with `f.tell()` before writing. For merging sorted files, `heapq.merge` does the k-way merge;
break ties in favour of the newest segment. For crash tests, `os.kill(os.getpid(), signal.SIGKILL)` after a random
number of writes.

<details><summary>Solution outline</summary>

- Step 1 shows O(n) reads. The hash index (step 2) makes reads one seek, but start-up time and memory grow with the
  number of keys.
- Compaction keeps disk usage proportional to live keys. Without tombstones, deleted keys come back after a merge.
- Sorted segments allow a sparse index (find the nearest indexed key, then scan) and make `range` a sequential read.
  With the hash index, `range` needs one lookup per key.
- Without the memtable's log, a crash loses every write since the last flush; replaying the log restores them.

</details>

## Exercise 2: B-tree pages and index choices in a real database

**Goal:** observe [[b-tree|B-tree]] depth, [[secondary-index|secondary indexes]] and
[[covering-index|covering indexes]] in SQLite or PostgreSQL.

**Steps:**

1. Create `people(id INTEGER PRIMARY KEY, last_name, first_name, city, bio TEXT)` and insert 1 million rows with
   random names and a 1 KB `bio`.
2. Create an index on `(last_name, first_name)`. Run `EXPLAIN QUERY PLAN` (SQLite) or `EXPLAIN ANALYZE`
   (PostgreSQL) for:
   - `WHERE last_name = 'Smith'`;
   - `WHERE last_name = 'Smith' AND first_name = 'Ada'`;
   - `WHERE first_name = 'Ada'`.
3. Time `SELECT last_name, first_name, city FROM people WHERE last_name = 'Smith'`. Then make the index cover the query
   (in PostgreSQL, `CREATE INDEX … (last_name, first_name) INCLUDE (city)`; in SQLite, add `city` as a third indexed
   column) and time it again.
4. Estimate the B-tree depth: in PostgreSQL, use the `pageinspect` extension's `bt_metap('index_name')` (the `level`
   field); in SQLite, `sqlite3_analyzer` reports depth. Compare with log₅₀₀(row count).
5. Measure insert throughput with zero, one and three secondary indexes.

**Hints:** wrap inserts in one transaction. In PostgreSQL, a plan that says "Index Only Scan" means the
query was covered. Run each timing several times to warm the cache.

<details><summary>Solution outline</summary>

- The [[concatenated-index|concatenated index]] serves the first two queries but not `first_name` alone (a full scan
  or a full index scan).
- The covering version answers the query from the index without touching the table rows (an index-only scan),
  which is faster, at the cost of a bigger index and slower writes.
- Depth is about three or four levels for a million rows, matching the high branching factor.
- Each extra index lowers insert throughput: every index is updated on every write.

</details>

## Exercise 3: Row store vs column store on a star schema

**Goal:** build a small [[star-schema|star schema]] and feel why [[column-oriented-storage|column storage]] wins for
analytics.

**Steps:**

1. Generate a [[fact-table|fact table]] `fact_sales(date_key, product_sk, store_sk, customer_sk, quantity,
   net_price, …)` with about 20 million rows and 30 filler columns, plus `dim_date` (with `weekday`, `year`,
   `is_holiday`) and `dim_product` (with `category`, `brand`) as [[dimension-table|dimension tables]].
2. Load it into SQLite (a row store) and into DuckDB (a column store). With DuckDB you can also write the fact table
   to Parquet and query the file directly.
3. Run the book's fruit-or-candy query in both: quantity sold per weekday and category for one year, for the
   categories "Fresh fruit" and "Candy". Compare times and the bytes read (DuckDB's `EXPLAIN ANALYZE`; file sizes).
4. Sort the fact table by `date_key, product_sk` before writing Parquet. Compare file size and the time of a
   one-month query against an unsorted copy.
5. Build a small [[data-cube|cube]]: a table of `SUM(net_price)` per `(date_key, store_sk)`. Time "sales per store
   yesterday" from the cube vs the facts, then try "share of revenue from items over $100" with each.

**Hints:** generate data with DuckDB's `range()` and `random()` and copy it to SQLite, to save time. Use low-cardinality
values for most columns (a few hundred products, 50 stores), so compression has something to work with. Run each
query twice and keep the second time.

<details><summary>Solution outline</summary>

- SQLite reads every row with all its columns; DuckDB reads only `date_key`, `product_sk` and `quantity` from the
  fact table, compressed. Expect a difference of one or two orders of magnitude.
- Sorting by `date_key` turns it into long runs that run-length encoding shrinks, and lets the engine skip row groups
  outside the month (Parquet stores min/max per row group), so the one-month query reads far less.
- The cube answers per-store-per-day totals instantly, but "items over $100" is impossible there, because price is
  not a dimension. That needs the raw facts.

</details>
