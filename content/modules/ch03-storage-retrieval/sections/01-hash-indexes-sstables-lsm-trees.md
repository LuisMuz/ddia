## Big idea

A [[storage-engine|storage engine]] has to store what you give it and find it again later. The fastest write is to
append to a file, an [[append-only-log|append-only log]]; the fastest read needs an [[index]]. Every index speeds
up some reads and slows down every write. Log-structured engines keep writes sequential and pay for it later with
background [[compaction]]. Their best form, the [[lsm-tree|LSM-tree]], keeps data in sorted files and still writes
very fast.

## Explanation

**Why care about internals?** You will not write a storage engine, but you will pick and tune one. Engines tuned for
transactions differ sharply from engines tuned for analytics (sections 3.3–3.4). This section and the next cover the
two families behind most databases you know: *log-structured* engines and *page-oriented* engines (B-trees).

**The world's simplest database.** Two shell functions: `db_set` appends `key,value` to a file, and `db_get` greps
the file and takes the last match. Writes are excellent (appending is about the cheapest operation there is). Reads
are terrible: every lookup scans the whole file, O(n). Updates never overwrite, so the latest value is the last one
in the file. In this book a *log* means exactly that: an append-only sequence of records, not necessarily readable by
humans.

**Indexes.** An index is extra metadata kept beside the data, derived from it, that points you to what you want.
Adding or dropping one changes performance, never the contents. Indexes slow writes because each one must be updated
on every write. So databases do not index everything; you choose indexes from your query patterns.

**Hash indexes.** The simplest [[hash-index|hash index]] keeps an in-memory hash map from each key to the byte offset of its latest value in the log. A
write appends and updates the offset; a read looks up the offset and does one seek (or none, if the file is in the
OS cache). This is essentially Bitcask, Riak's default engine. It is fast, provided every *key* fits in RAM (values
can be far larger than memory). It suits many writes to relatively few keys, such as play counts per video URL.

**Segments, compaction and merging.** To stop the log growing forever, close it at a size limit and start a new
[[log-segment|segment]]. Compaction rewrites a frozen segment keeping only the latest value per key, and several
compacted segments can be merged into one new file at the same time. Segments are never modified, so this runs in a
background thread while reads and writes continue on the old files, which are deleted once the new one is in use.
Each segment has its own hash map, and a read checks the newest segment first, then older ones.

**Making it real.**

- *File format:* binary with length prefixes, not CSV.
- *Deletes:* append a [[tombstone]] so merging discards older values for that key.
- *Crash recovery:* hash maps live in memory. Rebuilding them means reading every segment, so Bitcask also saves
  snapshots of them.
- *Partial writes:* checksums detect and skip half-written records.
- *Concurrency:* one writer thread appends; immutable segments can be read by many threads.

**Why append instead of overwrite?** Sequential writes are much faster than random ones on spinning disks (and still
preferable on SSDs). Immutable files make crashes and concurrency simpler (no half-old, half-new values). Merging
avoids fragmentation. The limits: the hash map must fit in memory (hash maps on disk perform poorly), and
[[range-query|range queries]] (all keys from `kitty00000` to `kitty99999`) need a lookup per key.

**SSTables.** Require each segment to be *sorted by key*, with each key once per merged segment: a Sorted String
Table, or [[sstable|SSTable]]. Three wins:

1. **Merging is a mergesort.** Read the input files side by side and copy the lowest key each time, even when the files
   are bigger than memory. If a key is in several inputs, keep the value from the newest segment.
2. **The index can be sparse.** To find `handiwork`, jump to the known offset of `handbag` (the key before it) and
   scan to `handsome`. One index entry per few kilobytes is enough. (With fixed-size records you could binary-search the file with no
   index at all, but real keys and values vary in length.)
3. **Compression.** Records between two index entries form a block that can be compressed, saving disk space and I/O
   bandwidth.

**Getting writes into sorted order.** Incoming writes arrive in any order, but a balanced tree in memory (red-black,
AVL) keeps them sorted. That in-memory tree is the [[memtable]]:

- writes go into the memtable;
- when it passes a few megabytes, it is written out as a new SSTable (already sorted, so this is cheap) while a fresh
  memtable takes new writes;
- reads check the memtable, then the newest SSTable, then older ones;
- background merging and compaction combine SSTables and drop overwritten and deleted values.

A crash would lose the memtable, so every write is also appended to an unsorted log on disk, used only to rebuild the
memtable and discarded once the memtable is flushed.

**LSM-trees.** This design comes from the Log-Structured Merge-Tree (O'Neil et al.), which built on log-structured
file systems. It is used in LevelDB and RocksDB (embeddable libraries; LevelDB can replace Bitcask in Riak), and in
Cassandra and HBase, which were inspired by Google's Bigtable paper (the source of the terms SSTable and memtable).
Lucene, the engine under Elasticsearch and Solr, stores its term dictionary the same way: each word (term) maps to its
[[postings-list|postings list]] of document IDs, in sorted files merged in the background.

**Tuning.** Looking up a key that does not exist means checking the memtable and every segment. A
[[bloom-filter|Bloom filter]] (a compact, approximate set) answers "definitely not here" and saves those disk reads.
Compaction strategies differ: [[size-tiered-compaction|size-tiered]] merges newer, smaller SSTables into older,
larger ones (HBase), while [[leveled-compaction|leveled]] splits the key range into small SSTables organised in levels,
compacting more incrementally with less disk space (LevelDB, RocksDB). Cassandra supports both. The result keeps
working when data is far larger than memory, supports range scans because data is sorted, and sustains very high
write [[throughput|throughput]] because disk writes are sequential.

## Diagram

The write and read paths of an LSM storage engine.

```mermaid
flowchart LR
  W[Write] --> LOG[(Append to log on disk)]
  W --> MEM[Memtable: sorted tree in memory]
  MEM -->|"full: flush"| S1[(SSTable 3: newest)]
  S1 -.-> S2[(SSTable 2)]
  S2 -.-> S3[(SSTable 1: oldest)]
  S2 & S3 -->|"background merge + compaction"| M[(Merged SSTable)]
  R[Read] --> MEM
  R -->|"miss: Bloom filter, then"| S1
  S1 -->|miss| S2 -->|miss| S3
```

## Trade-offs

| Design | Writes | Reads | Limits |
| --- | --- | --- | --- |
| Plain log (`db_set`/`db_get`) | Fastest possible | Full scan, O(n) | Unusable at scale |
| Log + in-memory hash index (Bitcask) | Sequential appends | One seek | All keys must fit in RAM; no range queries |
| LSM-tree (memtable + SSTables) | Sequential, very high throughput | Memtable, then several SSTables; Bloom filters help | Background compaction competes for disk |

## In real systems

- RocksDB, which grew out of LevelDB, is embedded as the storage layer of many other databases, so its compaction
  settings shape their behaviour.
- Cassandra lets you choose a compaction strategy per table: size-tiered for write-heavy tables, leveled for
  read-heavy ones with more updates.
- Elasticsearch's background "segment merges" are this chapter's compaction, applied to a full-text index.

## Pitfalls and misconceptions

- **"Append-only wastes space forever."** Compaction and merging reclaim it; tombstones carry deletes through merges.
- **"Logs are for humans."** Here a log is any append-only sequence of records, usually binary.
- **"Bitcask scales to any dataset."** Only while all keys fit in memory.
- **Forgetting the memtable's log.** Without it, a crash loses every write not yet flushed to an SSTable.
- **"Every index is free for reads."** Every index costs on every write; choose them from real query patterns.

## Interview angle

"Design a key-value store" questions often lead here. Build it up out loud: append-only log, then an in-memory hash
index, then segments and compaction, then sorted segments with a memtable, a sparse index and Bloom filters. Name the
trade-offs at each step (keys in RAM, range queries, [[write-amplification|write amplification]], compaction falling behind), and mention a
real system (Bitcask, LevelDB/RocksDB, Cassandra).

## Check yourself

<details><summary>Why can an SSTable's in-memory index be sparse when a hash index cannot?</summary>Keys in an SSTable are sorted, so knowing the offsets of nearby keys tells you where a missing key would be; you scan a few kilobytes between them. A hash index has no order, so it needs every key.</details>

<details><summary>What happens to a write in an LSM engine from arrival until it is safe from a crash and sorted on disk?</summary>It is appended to an on-disk log (for crash recovery) and inserted into the memtable. When the memtable is full it is written out as a sorted SSTable, and the log for it can be discarded. Later, compaction merges it with other SSTables.</details>

<details><summary>What problem does a Bloom filter solve in an LSM-tree?</summary>Lookups for keys that do not exist would check the memtable and every SSTable. The Bloom filter can say a key is definitely absent, avoiding those disk reads.</details>

## Read in the book

pp. 69–79 (chapter opening; "Data Structures That Power Your Database": Hash Indexes, SSTables and LSM-Trees).
