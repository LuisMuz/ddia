## Big idea

The relational-versus-document argument is a rerun of a 1970s debate. Back then, hierarchical and network databases
made programmers navigate hand-built paths through the data, and the relational model won by letting a [[query-optimizer|query optimizer]]
choose the path. Today both models refer to related records by ID and resolve the link at read time. The real
differences are schema enforcement, locality, and how well each handles joins.

## Explanation

**IMS and the hierarchical model.** IBM's IMS, the most popular business database of the 1970s, was first released in
1968, originally for stock-keeping in the Apollo programme. Its [[hierarchical-model|hierarchical model]] stored every
record as a tree of nested records, much like a JSON document. It handled one-to-many well, made many-to-many hard,
and had no joins, so developers chose between duplicating data ([[denormalization]]) and resolving references by hand.
Document databases meet the same problems today.

**The network model (CODASYL).** The [[network-model|network model]] generalised the tree by letting a record have several parents, so one
"Greater Seattle Area" record could be linked from every user who lived there. The links were pointer-like
references stored on disk, not foreign keys. The only way to reach a record was to follow an
[[access-path|access path]] from a root record, moving a cursor along chains of links. With many paths to the same
record, programmers had to keep the whole maze in their heads, like navigating an n-dimensional space. It used 1970s
hardware (tape drives with very slow seeks) efficiently, but if no path led to the data you wanted, you had to rewrite
a lot of hand-coded query code. Changing the data model was painful.

**The relational answer.** A table is just a collection of rows. You can read any rows that match a condition, look
rows up by key, and insert a row without following any links. The access path still exists, but the query
optimizer chooses it: which [[index|indexes]] to use and in what order to run each part of the query. Add a new index and
existing queries use it without changes. Foreign key constraints are optional in the relational model, and
even with them the join happens when you query; in CODASYL the link was effectively fixed when the record was
inserted. Optimizers are hard to build, but one optimizer serves every application
that uses the database. Hand-coding the path is easier for a single query; the general solution wins in the long run.

**Documents today.** Document databases went back to the hierarchical model in one respect: nested one-to-many
records live inside their parent. For many-to-one and many-to-many they work like relational databases. The related
item is named by an identifier ([[foreign-key|foreign key]] in one,
[[document-reference|document reference]] in the other) and resolved at read time by a join or follow-up
queries. They did not bring back CODASYL's access paths.

**Which gives simpler code?** If the data is a tree loaded all at once, use documents. Splitting it into tables
([[shredding]]) makes schemas and code clumsy. Documents have their own limits. You cannot point straight at a nested
item ("the second position of user 251" is an access path again), and weak joins may not matter (an analytics app
recording which events happened when may never need many-to-many). When they do matter, they push work into the
application:
denormalise and keep the copies in sync, or emulate joins with extra queries, which is usually slower. For highly
interconnected data, documents are awkward, relational is acceptable, and graphs are most natural.

**Schema flexibility.** Document stores rarely enforce a schema, but calling them "schemaless" misleads: the reading
code still assumes a structure. Better terms:

- [[schema-on-read|Schema-on-read]]: the structure is implicit and only interpreted when data is read, like dynamic
  type checking.
- [[schema-on-write|Schema-on-write]]: the schema is explicit and the database rejects writes that do not fit, like
  static type checking.

The difference shows when the format changes. To split `name` into `first_name` and `last_name`, a document
database just writes new documents in the new shape and the reading code handles old ones. A relational database
runs `ALTER TABLE` plus an `UPDATE`. `ALTER TABLE` takes milliseconds in most systems; MySQL was the exception,
copying the whole table. The `UPDATE` rewrites every row and is slow anywhere, but you can leave the new column
`NULL` and fill it at read time, just like a document store. Schema-on-read helps when records are genuinely
heterogeneous: many object types, or structure dictated by external systems you do not control. When all records
share one shape, a schema documents and enforces it.

**Locality.** A document is stored as one continuous string (JSON, XML or a binary form like BSON). Loading a whole
document is one fetch, not several index lookups across tables. But the database usually loads the whole document even
for a small part, and an update usually rewrites all of it unless the size stays the same. Keep documents small and
avoid growing them. Locality is not exclusive to documents: Google Spanner can interleave child rows within their
parent table, Oracle has multi-table index cluster tables, and Bigtable-style column families (Cassandra, HBase) serve
the same purpose.

**Convergence.** Relational databases gained XML support in the mid-2000s and JSON later (PostgreSQL 9.3, MySQL
5.7, DB2 10.5). Document stores gained joins (RethinkDB) or client-side resolution of references (some MongoDB
drivers). Codd's original paper even allowed nested relations as values. The future is a hybrid of both models.

## Diagram

Who chooses the access path?

```mermaid
flowchart TB
  subgraph net["Network model (CODASYL)"]
    APP1[Application code] -->|"follows links by hand"| R1[Root record] --> R2[Record] --> R3[Target record]
  end
  subgraph rel["Relational model"]
    APP2[Application: declares what it wants] --> OPT[Query optimizer]
    OPT -->|"picks indexes and join order"| T[(Tables)]
  end
```

## Trade-offs

| | Document model | Relational model |
| --- | --- | --- |
| Tree-shaped data loaded whole | One read, good locality | Shredding across tables, several lookups |
| Many-to-one / many-to-many | References resolved by the app or weak joins | Joins handled by the database |
| Schema changes | Write the new shape and handle old shapes in code | Migration; the `UPDATE` can be slow on big tables |
| Heterogeneous records | Natural | One table per type, or awkward generic columns |
| Uniform records | Structure enforced only by the code | Schema documents and enforces structure |
| Big documents with small updates | Whole document rewritten | Only the changed rows touched |

## In real systems

- IMS is still in use on IBM mainframes, so the hierarchical model never fully went away.
- Since the book was written, document databases have kept moving towards relational features. MongoDB, for example,
  now has a `$lookup` aggregation stage that performs left outer joins, so check current documentation before
  repeating the 2017 footnote about joins.
- "Expand, then contract" migrations, which add a nullable column, fill it in gradually and only later enforce it,
  apply the chapter's advice to avoid one huge `UPDATE`.

## Pitfalls and misconceptions

- **"Schemaless means no schema."** The schema moves into the reading code, where nothing enforces it. Old shapes
  must be handled forever, or migrated anyway.
- **"Schema changes always mean downtime."** Adding a column is usually fast; rewriting every row is what hurts, and
  you can defer that.
- **Documents for everything for speed.** Locality only helps if you read most of the document at once; large
  documents with small, frequent updates are slower.
- **Repeating history.** Hand-resolving references in application code is the CODASYL problem in modern clothes.

## Interview angle

Expect "When would you not use a document database?" Point to many-to-many relationships, frequent partial updates
of large records, and cross-record queries the database cannot optimise. The other side is also worth knowing: when
documents win (self-contained trees, heterogeneous records, structure set by external systems). Explaining why the
query optimizer beat CODASYL's access paths shows you understand *why* declarative databases won.

## Check yourself

<details><summary>What was an access path in CODASYL, and who chooses it in a relational database?</summary>The chain of links an application followed from a root record to reach the data it wanted, coded by hand. In a relational database the query optimizer chooses it automatically (which indexes, which join order), so new indexes help existing queries without code changes.</details>

<details><summary>Why is "schema-on-read" more accurate than "schemaless"?</summary>The code that reads the data still assumes a structure; the schema is implicit and interpreted at read time rather than enforced by the database at write time.</details>

<details><summary>When does the locality of a document stop being an advantage?</summary>When you only need a small part of a large document (the whole thing is loaded anyway) or update it often in ways that change its size (the whole document is usually rewritten).</details>

## Read in the book

pp. 36–42 ("Are Document Databases Repeating History?" and "Relational Versus Document Databases Today").
