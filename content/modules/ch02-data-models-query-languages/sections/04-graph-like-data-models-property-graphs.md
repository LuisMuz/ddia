## Big idea

When [[many-to-many-relationship|many-to-many relationships]] are the norm rather than the exception, model the data
as a [[graph-model|graph]]: things are [[vertex|vertices]], and every relationship is an [[edge]] with a label. In a
[[property-graph|property graph]] anything can link to anything. Queries describe paths of any length, which is
natural in [[cypher|Cypher]] and clumsy in SQL.

## Explanation

**Graphs everywhere.** A graph has vertices (nodes, entities) and edges (relationships, arcs). Social networks
(people who know each other), the web (pages and links) and road or rail networks (junctions and routes) are classic
examples, with well-known algorithms such as shortest path for navigation and PageRank for ranking web pages. Vertices
need not all be the same kind of thing. Facebook keeps one graph whose vertices are people, places, events,
check-ins and comments, and whose edges say who is friends with whom, who attended what, and which check-in happened
where.

There are several ways to structure and query graphs. This section covers property graphs and Cypher; section
2.5 covers triple-stores, SPARQL and Datalog. Imperative options also exist, such as the Gremlin traversal language
and graph processing frameworks like Pregel (Chapter 10).

The running example: Lucy, born in Idaho, and Alain, born in Beaune, France, are married and live in London.

**The property graph model** (Neo4j, Titan, InfiniteGraph). Each vertex has a unique ID, its outgoing and incoming
edges, and properties (key-value pairs). Each edge has a unique ID, a *tail* vertex where it starts, a *head* vertex
where it ends, a label naming the relationship, and its own properties. You could store it as two relational tables:
`vertices(vertex_id, properties)` and `edges(edge_id, tail_vertex, head_vertex, label, properties)`, with indexes on
both `tail_vertex` and `head_vertex`.

Three properties make it flexible:

1. **No schema on connections.** Any vertex can link to any other.
2. **Both directions are fast.** From any vertex you can find incoming and outgoing edges, so a
   [[graph-traversal|traversal]] can walk forwards or backwards (hence the two indexes).
3. **Labels keep mixed data clean.** Different kinds of relationships live in one graph, told apart by their labels.

That flexibility handles what a fixed relational schema struggles with. Countries are divided differently (France
has *départements* and *régions*; the US has counties and states). History is quirky (a country within a country). Detail
varies (Lucy lives in a *city* but was born in a *state*). And the graph grows with new features: add allergen
vertices, link people to their allergies and foods to the substances they contain, and you can ask what each person
can safely eat. Graphs are good for evolvability.

**Cypher** is Neo4j's [[declarative-query-language|declarative]] query language (named after a character in *The
Matrix*, not cryptography). Vertices get symbolic names and edges use arrows:

```
CREATE (Idaho:Location {name:'Idaho', type:'state'}),
       (USA:Location {name:'United States', type:'country'}),
       (Lucy:Person {name:'Lucy'}),
       (Idaho) -[:WITHIN]-> (USA),
       (Lucy) -[:BORN_IN]-> (Idaho)
```

The question: *who was born in the United States and now lives in Europe?* In Cypher, `MATCH` the pattern:
`(person) -[:BORN_IN]-> () -[:WITHIN*0..]-> (us:Location {name:'United States'})` and the matching `LIVES_IN … Europe`
pattern, then `RETURN person.name`. `-[:WITHIN*0..]->` means "follow WITHIN edges zero or more times", like `*` in
a regular expression. The birthplace may be a city, a county or the state itself.

The query says nothing about *how* to run it. The engine could scan every person and check their places, or start
from the two location vertices (found through an index on `name`), walk incoming `WITHIN` edges to collect every
place inside them, and then follow incoming `BORN_IN` and `LIVES_IN` edges. The [[query-optimizer|optimizer]]
chooses.

**Graph queries in SQL.** Graph data fits in relational tables, and SQL can query it, with difficulty. A normal SQL
query has a fixed number of joins, but a traversal needs a *variable* number. Since SQL:1999,
[[recursive-common-table-expression|recursive common table expressions]] (`WITH RECURSIVE`, supported by
PostgreSQL, DB2, Oracle and SQL Server) can express it. You build the set of places inside the US by starting with the
US vertex and repeatedly adding places with a `within` edge into the set, do the same for Europe, then intersect the
people born in one set with the people living in the other. It works, but it takes 29 lines against Cypher's 4. Each
data model is built for different uses, so choose the one that matches your queries.

## Diagram

Part of the example graph. A query for "born in the US" must reach `United States` through any number of `WITHIN`
edges.

```mermaid
flowchart LR
  Lucy([Person: Lucy]) -->|BORN_IN| Idaho[Idaho: state]
  Idaho -->|WITHIN| USA[United States: country]
  USA -->|WITHIN| NA[North America: continent]
  Lucy -->|LIVES_IN| London[London: city]
  London -->|WITHIN| UK[United Kingdom: country]
  UK -->|WITHIN| EU[Europe: continent]
  Lucy <-->|MARRIED| Alain([Person: Alain])
  Alain -->|BORN_IN| Beaune[Beaune: city]
  Alain -->|LIVES_IN| London
```

## Trade-offs

| | Property graph + Cypher | Relational tables + SQL |
| --- | --- | --- |
| Paths of unknown length | `-[:WITHIN*0..]->`: one short clause | `WITH RECURSIVE`: works but long and clumsy |
| Mixing many kinds of entities | Natural: labels on vertices and edges | One table per type, or a generic vertices/edges schema |
| Fixed, known joins over uniform rows | Possible, but not the strength | What SQL is built for |
| Constraints on what may link to what | None by default | Foreign keys and schema enforce them |
| Evolving the model | Add vertex and edge types freely | Migrations |

## In real systems

- Social networks, fraud detection (rings of accounts sharing devices or cards), recommendations and access-control
  graphs are typical property-graph workloads, because the questions are about paths and neighbourhoods.
- Since the book, graph querying has been standardised: ISO published GQL (ISO/IEC 39075) in 2024, and the SQL
  standard gained property graph queries (SQL/PGQ). Both use pattern syntax close to Cypher's.
- Recursive CTEs remain the everyday way to walk hierarchies (org charts, category trees, bills of materials) in
  ordinary relational databases.

## Pitfalls and misconceptions

- **"Graph databases are CODASYL again."** No: there is no schema on links, any vertex is reachable directly by ID or
  index, edges are unordered, and queries are declarative (see section 2.5).
- **Using a graph database for tree-shaped or tabular data.** If relationships are mostly one-to-many, documents or
  tables are simpler.
- **Unbounded traversals.** `*0..` on a dense graph can explode. Bound the depth or filter early when the data allows
  it.
- **Forgetting the direction.** Tail and head matter: `(Idaho) -[:WITHIN]-> (USA)` is not the same as the reverse,
  so index both ends if you traverse both ways.

## Interview angle

"When would you choose a graph database?" Answer with the shape of the queries: many-to-many links everywhere,
variable-length paths ("friends of friends", "everything inside this region"), and heterogeneous entities in one
model. Show you know the alternative: the same data in two relational tables queried with `WITH RECURSIVE`, which
works but grows long. Sketching the vertices/edges schema with indexes on both ends is a strong signal.

## Check yourself

<details><summary>Why does the relational representation of a property graph index both tail_vertex and head_vertex?</summary>So that from any vertex you can efficiently find both outgoing edges (by tail) and incoming edges (by head), letting traversals go forwards and backwards.</details>

<details><summary>What does -[:WITHIN*0..]-> mean in Cypher, and why is it hard in plain SQL?</summary>Follow WITHIN edges zero or more times. The number of joins is not known in advance, so SQL needs a recursive common table expression (WITH RECURSIVE) to express it.</details>

<details><summary>Name two things in the Lucy and Alain example that a fixed relational schema would struggle with.</summary>Any two of: different regional structures per country (départements/régions vs counties/states), a country within a country, and varying granularity (living in a city but born in a state). Adding new kinds of facts, such as allergies, also fits easily in the graph.</details>

## Read in the book

pp. 49–55 ("Graph-Like Data Models": Property Graphs, The Cypher Query Language, Graph Queries in SQL).
