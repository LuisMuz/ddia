## Big idea

The [[b-tree|B-tree]] is the most widely used index: fixed-size pages arranged in a shallow tree and updated in
place, protected by a [[write-ahead-log|write-ahead log]]. [[lsm-tree|LSM-trees]] usually win on write [[throughput|throughput]] and disk space;
B-trees usually give faster, more predictable reads. Beyond the primary key you need [[secondary-index|secondary
indexes]], choices about where rows live, multi-column and fuzzy indexes, and sometimes the whole database in memory.

## Explanation

**B-trees.** Introduced in 1970 and called "ubiquitous" within a decade, B-trees are the standard index in almost
every [[relational-model|relational database]] and many others. Like SSTables they keep keys sorted, so lookups and range queries are
efficient, but the design is different. The database is split into fixed-size [[page|pages]] (traditionally 4 KB,
like the disk's own blocks), each with an address so pages can point to each other on disk. The root page holds keys
and references to child pages; each child covers a contiguous key range, and the keys between references mark the
boundaries. To find key 251, follow the reference between 200 and 300, and repeat until a *leaf page* holds the
value or a reference to it. The number of child references per page is the [[branching-factor|branching factor]],
typically several hundred.

- *Update:* find the leaf, change the value, write the page back. References to it stay valid.
- *Insert:* add the key to the page covering its range. If the page is full, split it into two half-full pages and
  update the parent. (Deleting while keeping the tree balanced is more involved.)

Splitting keeps the tree balanced, with depth O(log n). Three or four levels hold most databases: four levels of 4 KB
pages with a branching factor of 500 can hold up to 256 TB.

**Making B-trees reliable.** The basic write *overwrites a page in place*, a physical operation (move the disk head
and rewrite the sector; on SSDs, erase and rewrite large blocks). A split overwrites several pages, and a crash
halfway leaves a corrupt index, such as an orphan page with no parent. So every change is first appended to a
[[write-ahead-log|write-ahead log]] (WAL, or redo log), which is replayed after a crash. Concurrent threads also need
[[latch|latches]] (lightweight locks) so nobody sees a half-updated tree. Log-structured engines avoid most of this:
they merge in the background and swap segments atomically.

**B-tree optimisations.**

- [[copy-on-write|Copy-on-write]] (LMDB): write a modified page elsewhere and create new parent pages pointing at
  it, instead of overwriting and keeping a WAL. This also helps concurrency (snapshots, Chapter 7).
- Abbreviated keys in interior pages fit more keys per page, giving a higher branching factor and fewer levels (the
  "B+ tree" idea).
- Laying out leaves in key order on disk speeds long range scans, but the order is hard to keep as the tree grows.
  LSM-trees rewrite big chunks at once, so they keep it more easily.
- Sibling pointers let a scan move from leaf to leaf without returning to the parent.
- Variants such as fractal trees borrow log-structured ideas to cut disk seeks.

**B-trees vs LSM-trees.** As a rule of thumb, LSM-trees are faster for writes and B-trees for reads (an LSM read may
check several structures). Benchmarks are sensitive to workload, so test with yours.

*For LSM-trees:*

- B-trees write everything at least twice (WAL plus page, more on splits), write whole pages for small changes, and
  some engines write each page twice to survive power loss. LSM-trees rewrite data during compaction too. One logical
  write becoming many disk writes is [[write-amplification|write amplification]]. It costs throughput when disk
  bandwidth is the bottleneck, and it wears out SSDs.
- LSM-trees often sustain higher write throughput: sometimes less amplification, and sequential writes of compact
  files instead of scattered page overwrites (which matters most on spinning disks).
- They compress better and fragment less (B-tree pages keep unused space after splits), especially with leveled
  compaction. SSD firmware is log-structured internally, which narrows the gap, but compact data still means more
  requests per unit of bandwidth.

*Against LSM-trees:*

- Compaction competes with live traffic for disk. Averages barely move, but high percentiles can spike; B-trees are
  more predictable.
- As the database grows, compaction needs more of the write bandwidth. If it falls behind, unmerged segments pile up
  until the disk fills and reads slow down. Engines usually do not throttle writes for this, so monitor it.
- In a B-tree each key lives in exactly one place, so transactional range locks can attach directly to the tree
  (Chapter 7). An LSM engine may hold several copies of a key.

B-trees are not going away; log-structured indexes are increasingly popular in new datastores.

**Secondary indexes.** A primary key identifies one row, document or vertex. Secondary indexes (`CREATE INDEX`) are
often essential for efficient joins (for example on `user_id` in every résumé table). Their keys are not unique, so
either each value is a list of row IDs (like a [[postings-list|postings list]]) or each key gets a row ID appended. B-trees and LSM-trees
both work.

**Where does the row live?** An index value is either the row itself or a reference to it in a
[[heap-file|heap file]] (rows in no particular order). Heap files avoid duplicating data across several indexes, and
updates that do not grow a row can overwrite it in place; a larger row must move, which means updating every index or
leaving a forwarding pointer. To skip the extra hop on reads, a [[clustered-index|clustered index]] stores the row
inside the index: InnoDB's primary key is always clustered and its secondary indexes refer to the primary key; SQL
Server allows one clustered index per table. A [[covering-index|covering index]] stores just some columns, so certain
queries can be answered from the index alone. All such duplication speeds reads but costs storage and write work, and
transactions must keep the copies consistent.

**Several columns.** A [[concatenated-index|concatenated index]] appends fields into one key, like a phone book
sorted by (last name, first name). It finds a last name, or a full name, but not a first name alone. Ranges over two
dimensions at once, such as restaurants inside a map rectangle (latitude *and* longitude), defeat one-dimensional
B-trees and LSM-trees. Options: map 2D points onto one number with a space-filling curve, or use a
[[multi-dimensional-index|multi-dimensional index]] such as an R-tree (PostGIS builds them on PostgreSQL's GiST). The
idea is not only geographic: (red, green, blue) for product colours, or (date, temperature) for weather records, as
in HyperDex.

**Fuzzy search.** Exact and range indexes cannot find similar keys. Full-text engines add synonyms, grammatical
variants and proximity. Lucene can match words within an [[edit-distance|edit distance]] (1 means one letter added,
removed or replaced). Its in-memory index over the sorted term dictionary is a finite-state automaton, similar to a
trie, that can be turned into a Levenshtein automaton for that search. Beyond that, fuzzy search shades into document
classification and machine learning (information retrieval).

**Everything in memory.** Disks are awkward but durable and cheap per gigabyte. With cheaper RAM, many datasets fit in
memory, possibly across machines, hence [[in-memory-database|in-memory databases]]. Caches such as Memcached may lose
data on restart. Durable in-memory databases use battery-backed RAM, an append-only log on disk, periodic snapshots
or replication; reads never touch disk. Examples: VoltDB, MemSQL and Oracle TimesTen (relational); RAMCloud
(log-structured in memory and on disk); Redis and Couchbase (weak durability, asynchronous disk writes). The speed-up
is *not* mainly from avoiding disk reads (the OS caches hot blocks anyway). It comes from not encoding in-memory
structures into a disk format. In-memory designs also make data models practical that are hard on disk, such as Redis
sets and priority queues. [[anti-caching|Anti-caching]] extends them past RAM by evicting least-recently-used records
to disk and reloading them on access (finer-grained than OS swapping, but indexes must still fit in memory).
Non-volatile memory may reshape engines again.

## Diagram

Looking up key 251 in a B-tree: each page splits its key range among its children.

```mermaid
flowchart TB
  ROOT["Root page: ref | 100 | ref | 200 | ref | 300 | ref"]
  ROOT -->|"200 ≤ key < 300"| P2["Page: ref | 250 | ref | 270 | ref"]
  P2 -->|"250 ≤ key < 270"| LEAF["Leaf page: 250 → val | 251 → val | 252 → val"]
  WAL[(Write-ahead log: every change appended first)] -.->|"replayed after a crash"| ROOT
```

## Trade-offs

| | B-tree | LSM-tree |
| --- | --- | --- |
| Writes | In-place page overwrites + WAL; random I/O | Sequential appends + background compaction; usually higher throughput |
| Reads | One path from root to leaf; usually faster | Memtable plus several SSTables; Bloom filters help |
| Latency at high percentiles | More predictable | Can spike when compaction competes for disk |
| Disk space | Fragmentation inside pages | Compresses well, less fragmentation |
| Transactions | Each key in one place; range locks attach to the tree | Several copies of a key across segments |
| Failure mode | Torn page writes (hence the WAL) | Compaction falling behind until the disk fills |

## In real systems

- PostgreSQL stores tables in heap files and its indexes point into them; InnoDB clusters rows in the primary-key
  B-tree, so a secondary-index lookup goes through the primary key.
- PostgreSQL supports covering indexes with `INCLUDE` columns, the chapter's "index with included columns".
- PostGIS uses R-trees on GiST for spatial queries; geohash-style keys are a space-filling-curve approach on ordinary
  indexes.

## Pitfalls and misconceptions

- **"B-trees are faster, full stop"** (or LSM-trees). It depends on the workload. Benchmark with yours.
- **A concatenated index on (last, first) does not help a query on first name alone.** Column order matters.
- **"In-memory databases are fast because they skip disk reads."** The OS cache already does that; the gain is not
  encoding data for disk.
- **Unmonitored compaction.** An LSM engine can fall behind silently until the disk fills.
- **Covering or clustered indexes everywhere.** Each copy speeds some reads and costs every write.

## Interview angle

"Why are writes faster in Cassandra than in a typical relational database?" Answer with the storage engine:
sequential appends to a [[memtable|memtable]] and log versus in-place B-tree page writes plus a WAL. Then show balance: compaction
costs, [[tail-latency|tail latency]], read paths through several SSTables, and B-trees' single location per key for transactions.
Knowing clustered vs heap storage and when a covering index answers a query alone is a common follow-up.

## Check yourself

<details><summary>Why does a B-tree need a write-ahead log?</summary>Its writes overwrite pages in place, and some operations (like a page split) overwrite several pages. A crash in the middle would corrupt the tree, so each change is appended to the WAL first and replayed on restart.</details>

<details><summary>What is write amplification, and why does it matter on SSDs?</summary>One write to the database causing several writes to disk over time (WAL plus page in B-trees; repeated compaction in LSM-trees). It eats disk bandwidth, limiting write throughput, and SSD blocks wear out after a limited number of overwrites.</details>

<details><summary>Why can't one B-tree index on latitude efficiently find restaurants in a map rectangle?</summary>It can narrow by latitude or by longitude, but not both at once, so it scans everything in one dimension's range. A multi-dimensional index (R-tree) or a space-filling curve key handles both together.</details>

## Read in the book

pp. 79–90 (B-Trees, Comparing B-Trees and LSM-Trees, Other Indexing Structures).
