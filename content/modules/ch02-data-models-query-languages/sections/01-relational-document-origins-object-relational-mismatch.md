## Big idea

A [[data-model|data model]] is not just a storage format: it decides which questions are easy to ask, which changes
are cheap, and even how you think about the problem. The relational model has dominated for decades; the document
model challenges it for data shaped like a tree. The deciding question is how your records relate to each other:
one-to-many, many-to-one, or many-to-many.

## Explanation

**Models stack on models.** Your application models the world as objects. You store those objects in a
general-purpose model (tables, documents, a graph). The database represents that model as bytes on disk, and hardware
represents bytes as physical signals. Each layer hides the one below behind a cleaner model. This chapter is about the
second layer, the one you choose when you pick a database.

**The relational model.** Edgar Codd proposed the [[relational-model|relational model]] in 1970: data lives in *relations* (tables), each an unordered
collection of *tuples* (rows). People doubted it could be fast, but by the mid-1980s relational databases and SQL were
the default, and they stayed dominant for 25–30 years. They began in business data processing (transactions and batch
jobs on mainframes) and then generalised to almost everything on the web. Rivals came and went: the network and
hierarchical models in the 1970s, object databases around 1990, XML databases in the 2000s.

**NoSQL.** The name [[nosql|NoSQL]] started as a Twitter hashtag for a 2009 meetup about distributed, non-relational databases, and
was later read as "Not Only SQL". It names a movement, not a technology. Its drivers: scaling to very large datasets
or write rates, a preference for open source, query patterns the relational model handles poorly, and frustration
with rigid schemas. The likely future is [[polyglot-persistence|polyglot persistence]]: relational and non-relational
stores side by side, each used where it fits.

**The impedance mismatch.** Most code is object-oriented, so storing objects in tables needs a translation layer.
That gap is called the [[impedance-mismatch|impedance mismatch]] (a term borrowed from electronics).
[[object-relational-mapping|ORM]] frameworks such as ActiveRecord and Hibernate cut the boilerplate, but they cannot
hide the gap completely.

**Example: a résumé.** A profile has fields that appear once (name, summary) and lists that vary: jobs, schools,
contact details. That is a [[one-to-many-relationship|one-to-many relationship]] from the user to each list. A
relational database has three ways to store it:

1. Separate `positions`, `education` and `contact_info` tables, each with a foreign key to `users` (the classic
   normalised design).
2. Structured, XML or JSON column types that keep the lists inside the row and can still be queried and indexed
   (supported to varying degrees by Oracle, DB2, SQL Server, PostgreSQL and MySQL).
3. Encode the lists as JSON or XML in a text column. The database cannot query inside it, so only the application
   understands it.

In the [[document-model|document model]] (MongoDB, RethinkDB, CouchDB, Espresso), the whole profile is one JSON
document. The one-to-many lists become a tree you can see in the data, and loading a profile is one read instead of
several queries or a multi-way join. That is [[data-locality|locality]].

**Where the tree breaks.** The profile stores `region_id` and `industry_id` rather than text such as "Greater
Seattle Area". Pointing at one shared entity gives consistent spelling, no ambiguity, one place to rename, translated
display, and smarter search (the region list knows Seattle is in Washington). An ID means nothing to humans, so it
never has to change; text that humans read gets duplicated and must be updated everywhere. Removing that duplication
is [[normalization|normalization]]. Textbooks list several normal forms, but the practical test is simple: if you
duplicate a value that could live in one place, the schema is not normalised.

But normalising needs [[many-to-one-relationship|many-to-one relationships]] (many people, one region), and those
need [[join|joins]]. Joins are natural in relational databases and often weak or missing in document databases
(in 2017: supported by RethinkDB, absent from MongoDB, limited to predeclared views in CouchDB). Without them, the
application has to fetch the referenced records itself.

**Data gets more connected over time.** Features push towards [[many-to-many-relationship|many-to-many
relationships]]. Make organisations and schools real entities with their own pages, or let users write recommendations
that show the author's current name and photo, and each résumé must now *reference* other records. Each document can
still group its own tree, but the links between documents need joins.

## Diagram

The same résumé. Positions and schools nest inside the profile (one-to-many), but region and organisation are shared
entities referenced by ID (many-to-one and many-to-many).

```mermaid
flowchart LR
  subgraph doc["Profile document: user 251"]
    U[name, summary] --> P[positions list]
    U --> E[education list]
    U --> C[contact info]
  end
  P -.->|organization_id| ORG[(Organization: Microsoft)]
  U -.->|region_id| REG[(Region: Greater Seattle Area)]
  OTHER[Profile of another user] -.->|region_id| REG
  REC[Recommendation] -.->|author_id| U
```

## Trade-offs

| Choose | When | Cost |
| --- | --- | --- |
| Separate tables (normalised) | Entities are shared and change independently | Several queries or a join to load one profile |
| One document per profile | The data is a self-contained tree, usually loaded whole | Shared entities need references and application-side joins |
| JSON column in a relational database | You want both: tree-shaped parts plus joins | Depends on how well your database indexes inside JSON |
| Text blob of JSON | Never queried inside | The database cannot see or validate the contents |

## In real systems

- LinkedIn's profile is the chapter's running example: mostly a tree, but organisations, schools and recommenders
  are entities linked from many profiles.
- PostgreSQL, MySQL and DB2 added JSON column types, so the "document or relational" choice is often made
  *inside* one database rather than between two.
- ORMs are everywhere (ActiveRecord in Rails, Hibernate in Java). They remove repetitive code, but N+1 query
  problems and awkward mapping of nested lists are the mismatch showing through.

## Pitfalls and misconceptions

- **"NoSQL" is not a data model.** It groups very different systems (document, key-value, wide-column, graph). Ask
  which model, not whether it is NoSQL.
- **"Document databases do not need joins."** True only while the data is a tree. The first shared entity (a
  company, a tag, another user) brings references back.
- **Storing display text instead of an ID** looks simpler until the name changes and you must find every copy.
- **"An ORM removes the mismatch."** It hides the translation, not the difference between objects and tables.

## Interview angle

A classic prompt: "Design the storage for user profiles. Relational or document?" A strong answer starts from the
relationships, not the brand. Name the parts that are a self-contained tree, loaded together, and the parts that are
shared entities (organisations, locations, other users). Say what each choice makes easy and hard, and mention the
hybrid: a relational database with a JSON column for the tree-shaped parts.

## Check yourself

<details><summary>Why does storing a region as an ID rather than as text count as normalisation?</summary>The human-readable name is stored once, in the region record; profiles only point at it. Renaming or translating it is a single update, and no duplicated copies can drift apart.</details>

<details><summary>What makes a résumé a good fit for a document, and what breaks the fit?</summary>Its positions, schools and contacts form a one-to-many tree that is usually loaded whole, so one document gives locality. Shared entities (organisations, schools as pages, recommendations by other users) add many-to-one and many-to-many links that need references and joins.</details>

<details><summary>Name two of the forces behind NoSQL adoption.</summary>Any two of: scaling beyond what relational databases easily handle (huge datasets or write rates), preference for free and open-source software, specialised queries the relational model serves poorly, and a wish for more flexible, expressive schemas.</details>

## Read in the book

pp. 27–36 (chapter opening; "Relational Model Versus Document Model": The Birth of NoSQL, The Object-Relational
Mismatch, Many-to-One and Many-to-Many Relationships).
