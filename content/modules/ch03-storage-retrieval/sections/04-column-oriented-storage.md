## Big idea

Analytic queries touch billions of rows but only a handful of columns. [[column-oriented-storage|Column-oriented
storage]] keeps each column in its own file, so a query reads only the columns it needs. Columns full of repeated
values compress extremely well ([[bitmap-encoding|bitmaps]], [[run-length-encoding|run-length encoding]]), and a
chosen [[sort-key|sort order]] helps both filtering and compression. Writes are harder, so column stores borrow the
LSM idea. [[materialized-view|Materialized views]] and [[data-cube|data cubes]] precompute common aggregates.

## Explanation

**Why rows are the wrong layout for analytics.** Fact tables can hold trillions of rows and petabytes; dimension
tables are usually far smaller (millions of rows), so storage design focuses on facts. A typical warehouse query reads
4 or 5 of 100+ columns (`SELECT *` is rare). The book's example asks whether people buy more fresh fruit or candy on
certain weekdays in 2013: it joins `fact_sales` to `dim_date` and `dim_product` and needs only three fact columns
(`date_key`, `product_sk`, `quantity`). OLTP databases store data *row-oriented*: all values of a row sit together,
just as a [[document-model|document database]] stores a whole document as one sequence of bytes. Even with indexes on `date_key` or
`product_sk` pointing to the right rows, a row store must load every matching row with all its 100+ attributes,
parse them and filter out most of the data. That takes a long time.

**Store columns, not rows.** Put all the values of each column together, for example one file per column. A query
reads and parses only the columns it uses. This works because every column file keeps rows in *the same order*: row
23 is the 23rd entry of every column file. The idea is not only relational: Parquet is a columnar format for
document data, based on Google's Dremel.

**Column compression.** Column values are often very repetitive, which suits compression and cuts the data read from
disk even further. [[bitmap-encoding|Bitmap encoding]] works especially well in warehouses. A column usually has
far fewer distinct values than rows (billions of sales, perhaps 100,000 products). For a column with *n* distinct
values, store *n* bitmaps, each with one bit per row: 1 if the row has that value, 0 if not.

- With few distinct values (around 200 countries), the bitmaps can be stored as they are, one bit per row.
- With more values, most bitmaps are sparse (mostly zeros), so they are also
  [[run-length-encoding|run-length encoded]]: "9 zeros, 1 one, 8 zeros…". The column becomes remarkably compact.

Bitmaps also answer common warehouse filters directly:

- `WHERE product_sk IN (30, 68, 69)`: bitwise OR of three bitmaps.
- `WHERE product_sk = 31 AND store_sk = 3`: bitwise AND of two bitmaps from different columns. This works because
  bit *k* means row *k* in every column.

**Not to be confused with column families.** Cassandra and HBase inherited [[column-family|column families]] from
Bigtable, but they store all columns of a row together within each family, alongside the row key, without column
compression. The Bigtable model is still mostly row-oriented.

**Beyond disk: memory and CPU.** Moving data from disk into memory is the main bottleneck for scans of millions of
rows, but not the only one. Analytic engines also care about bandwidth from memory into the CPU cache, avoiding
branch mispredictions and pipeline stalls, and using SIMD instructions. Columns help here too: the engine takes a
chunk of compressed column data that fits in the L1 cache and loops over it tightly, with no function calls per
record. Compression fits more values into that cache, and operators such as bitwise AND and OR can work on the
compressed chunks directly. This is [[vectorized-processing|vectorized processing]].

**Sort order.** Rows could stay in insertion order, so an insert just appends to every column file. But, as with
SSTables, an imposed order can act as an index. Columns cannot be sorted independently, or row *k* would no longer
line up across files. Whole rows are sorted, even though storage is by column. The administrator picks
[[sort-key|sort keys]] from the common queries:

- If queries usually target date ranges, make `date_key` the first sort key, so a query for last month scans only
  last month's rows.
- A second key, such as `product_sk`, orders rows that share a date, so all sales of one product on one day sit
  together, which helps grouping and filtering by product within a date range.

Sorting also helps compression. The first sort key, if it has few distinct values, turns into long runs of the same
value, and run-length encoding can squeeze it into a few kilobytes even for billions of rows. Later sort keys are
more jumbled and compress less well, and unsorted columns look random, but sorting the first few is still a win.

**Several sort orders.** C-Store, and the commercial Vertica that adopted its ideas, stores the same data sorted in
*different* ways. Data has to be replicated to several machines anyway to survive failures, so each replica can use
the sort order that best serves some queries, and the engine picks the right one per query. This resembles several
secondary indexes in a row store, with one difference: a row store keeps each row in one place (a [[heap-file|heap file]] or
[[clustered-index|clustered index]]) and its secondary indexes hold pointers, while a column store holds only columns of values, with no
pointers elsewhere.

**Writing to a column store.** Columns, compression and sorting all make reads faster but writes harder. Updating in
place like a [[b-tree|B-tree]] is impossible with compressed columns, and inserting a row into the middle of a sorted table
would mean rewriting every column file, consistently, because rows are identified by position. The solution is the
[[lsm-tree|LSM-tree]] idea from section 3.1: writes go to an in-memory store, sorted and prepared there (row- or column-oriented,
it does not matter); when enough have accumulated, they are merged with the column files on disk and written out in
bulk. Vertica works essentially this way. Queries combine the on-disk columns with the recent writes in memory, and
the [[query-optimizer|query optimizer]] hides the difference: analysts see inserts, updates and deletes immediately.

**Precomputed aggregates.** Not every warehouse is a column store, but columns can be much faster for ad hoc
analytics, so they are spreading fast. A second idea is to cache aggregates (`COUNT`, `SUM`, `AVG`, `MIN`, `MAX`)
that many queries use, instead of crunching raw data every time.

- A plain (virtual) *view* is only a shortcut: the engine expands it into its underlying query whenever you read it.
- A [[materialized-view|materialized view]] is an actual copy of the query results written to disk. Being a
  [[denormalization|denormalised]] copy, it must be updated when the underlying data changes, which makes writes more
  expensive. That is why OLTP databases seldom use them, while read-heavy warehouses may (whether it helps depends on
  the case).
- A [[data-cube|data cube]] or OLAP cube is a common special case: a grid of aggregates grouped by several
  dimensions. With two dimensions (date and product), each cell holds, say, the sum of `net_price` for that date and
  product; summing a row or column gives totals by product or by date. Real facts have more dimensions (date,
  product, store, promotion, customer gives a five-dimensional hypercube), but the principle is the same.

A cube makes some queries instant: total sales per store yesterday is a lookup, not a scan of millions of rows. But
it only answers questions along its dimensions. You cannot ask what share of sales came from items over $100 if price
is not a dimension. So warehouses keep as much raw data as possible and use cubes only to speed up certain queries.

**Chapter summary.** Storage engines split into OLTP engines and OLAP engines. OLTP is user-facing, with many
small requests located through indexes; disk seek time is often the bottleneck. On that side there are two schools:
log-structured (Bitcask, SSTables, LSM-trees, LevelDB, Cassandra, HBase, Lucene), which turns random writes into
sequential ones, and update-in-place (B-trees, in every major relational database). Analytics runs fewer but much
heavier queries that scan millions of records; disk bandwidth is the bottleneck, indexes matter less, and compact
encoding through column storage matters most. Knowing these internals helps you choose a database and reason about
its tuning parameters.

## Diagram

A column store reads only the columns a query needs. Every column file keeps rows in the same order.

```mermaid
flowchart LR
  Q["Query: sum of quantity by date and product"] --> C1[(date_key column)]
  Q --> C2[(product_sk column)]
  Q --> C3[(quantity column)]
  subgraph SKIP["Never read by this query"]
    C4[(store_sk column)]
    C5[(customer_sk column)]
    C6[(… 100+ other columns)]
  end
  C1 & C2 & C3 --> J["Line up entry k of each file = row k"]
  J --> R[Aggregate]
```

## Trade-offs

| Technique | Speeds up | Costs |
| --- | --- | --- |
| Column-oriented storage | Scans that read few columns of many rows | Reassembling whole rows; harder writes |
| Bitmap + run-length encoding | Less data to read; filters become bitwise AND/OR | Works best with few distinct values |
| Sorting by chosen keys | Range filters on the first key; compression of sorted columns | Only one order per copy; later keys compress less |
| Several sort orders (C-Store, Vertica) | More queries find a matching order | Extra storage and write work per copy |
| In-memory write store, bulk merge | Writes without rewriting column files | Queries must combine memory and disk |
| Materialized views and data cubes | Precomputed answers for common aggregates | Write cost to keep them current; cubes lose flexibility |

## In real systems

- Parquet (and ORC) are the standard columnar file formats of data lakes; Spark, Trino and most cloud warehouses
  read them.
- Column-oriented engines such as ClickHouse and DuckDB, and the cloud warehouses (BigQuery, Redshift, Snowflake),
  combine column storage, compression and vectorized execution.
- PostgreSQL has `CREATE MATERIALIZED VIEW` but refreshes it only when you run `REFRESH MATERIALIZED VIEW`, a reminder
  that keeping a copy up to date is real work.

## Pitfalls and misconceptions

- **"Cassandra and HBase are column stores."** Their column families are still stored row by row, without column
  compression.
- **Sorting each column on its own.** Then entry *k* no longer means the same row in every file.
- **"A data cube can answer anything."** Only along its dimensions; keep the raw facts.
- **`SELECT *` on a column store.** It throws away the main advantage; name the columns you need.
- **"Column stores cannot take writes."** They can, via an in-memory store merged into the column files in bulk.

## Interview angle

"Why is this aggregate query so slow on our PostgreSQL database, and what would you use instead?" Explain the row
layout (reading 100+ columns to use three), then column storage, compression, sort keys and vectorized execution,
and name a column-oriented system. Add when not to switch: point lookups and frequent small updates still belong in
an OLTP row store.

## Check yourself

<details><summary>Why is a column store faster for a query that sums one column over a billion rows?</summary>It reads only that column's file (plus any filter columns) instead of whole rows with 100+ attributes. The column compresses well, so even less data is read, and the engine can process compressed chunks in tight, cache-friendly loops.</details>

<details><summary>How do bitmap indexes answer WHERE product_sk = 31 AND store_sk = 3?</summary>Load the bitmap for product_sk = 31 and the bitmap for store_sk = 3 and compute their bitwise AND. Bit k in both refers to row k, because every column stores rows in the same order.</details>

<details><summary>What is the main limitation of a data cube compared with the raw data?</summary>It only answers questions along its dimensions. A question about an attribute that is not a dimension, such as the share of sales from items costing over $100, needs the raw facts.</details>

## Read in the book

pp. 95–103 (Column-Oriented Storage through Aggregation: Data Cubes and Materialized Views), plus the chapter summary
on pp. 103–104.
