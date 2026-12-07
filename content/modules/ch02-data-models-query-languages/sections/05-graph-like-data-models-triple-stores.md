## Big idea

A [[triple-store]] says the same things as a property graph with one tiny shape: *(subject, predicate, object)*.
[[sparql|SPARQL]] queries triples with compact path patterns. [[datalog|Datalog]], an older academic language, builds
queries out of small reusable rules that derive new facts, and it underlies the others. The chapter ends with a map
of the whole territory: documents for self-contained data, graphs for data where anything may relate to anything,
relational in between.

## Explanation

**Triples.** Everything is a three-part statement, such as *(Jim, likes, bananas)*. The subject is a vertex. The
object is either:

1. a primitive value: then predicate and object act as a property, so *(lucy, age, 33)* means vertex `lucy` has
   `{"age": 33}`; or
2. another vertex: then the predicate is an edge label, so *(lucy, marriedTo, alain)* is an edge from `lucy` to
   `alain`.

Datomic and AllegroGraph are triple-stores. (Datomic technically stores 5-tuples, adding versioning metadata.) The
Turtle format (a subset of Notation3) writes triples readably, with `_:lucy`-style names that exist only to tie
statements about the same vertex together, and semicolons to say several things about one subject:

```
_:lucy  a :Person;   :name "Lucy";  :bornIn _:idaho.
_:idaho a :Location; :name "Idaho"; :type "state"; :within _:usa.
```

**The semantic web and RDF.** The [[semantic-web|semantic web]] idea: sites publish machine-readable data alongside
human-readable pages, so data from many sites can be merged into a web-wide "database of everything".
[[rdf|RDF]] (Resource Description Framework) is its data model. The idea was overhyped in the early 2000s and has not
happened in practice, and it gained a reputation for acronyms and over-complex standards. But triple-stores do not
depend on it (Datomic has nothing to do with the semantic web), and triples can be a good internal data model for an
application. RDF can be written as Turtle or, more verbosely, as RDF/XML. Tools such as Apache Jena convert between
the formats. Because RDF was designed for merging data across organisations, subjects, predicates and objects are
often URIs (`<http://my-company.com/namespace#within>`), so your `within` never collides with someone else's. The URI
is just a namespace and need not resolve; you declare the prefix once.

**SPARQL** (pronounced "sparkle") queries RDF triple-stores. It came before Cypher, and Cypher borrowed its pattern
matching from it. The emigration query is even shorter than in Cypher:

```
SELECT ?personName WHERE {
  ?person :name ?personName.
  ?person :bornIn / :within* / :name "United States".
  ?person :livesIn / :within* / :name "Europe".
}
```

Variables start with `?`; `/` chains predicates and `*` repeats one. Because RDF uses predicates for both properties
and edges, matching a property (`?usa :name "United States"`) uses the same syntax as following an edge.

**Graphs are not CODASYL again.** The network model also linked records freely, but graph databases differ in four
ways:

| CODASYL | Graph database |
| --- | --- |
| A schema fixed which record type could nest in which | Any vertex can link to any other |
| Records reachable only by an [[access-path|access path]] | Any vertex reachable directly by ID or through an index |
| Children were ordered sets the database had to maintain | Vertices and edges are unordered; you sort query results |
| Imperative queries, easily broken by schema changes | Declarative languages (Cypher, SPARQL), with imperative traversal optional |

**Datalog.** Studied heavily in the 1980s and a subset of Prolog, Datalog is used by Datomic and by Cascalog (for Hadoop), and it is the
foundation later languages build on. Facts are written `predicate(subject, object)`, for example
`within(idaho, usa).` and `name(usa, 'United States').`. A query is built from [[datalog-rule|rules]], written
`head :- body`. Capitalised words are variables, and a rule fires when every predicate in its body matches,
adding its head as a derived fact:

```
within_recursive(Loc, Name) :- name(Loc, Name).                                   % rule 1
within_recursive(Loc, Name) :- within(Loc, Via), within_recursive(Via, Name).    % rule 2
migrated(Name, BornIn, LivingIn) :- name(P, Name), born_in(P, B), within_recursive(B, BornIn),
                                    lives_in(P, L), within_recursive(L, LivingIn).  % rule 3
?- migrated(Who, 'United States', 'Europe').
```

How it unfolds: rule 1 turns `name(namerica, 'North America')` into `within_recursive(namerica, 'North America')`.
Rule 2 with `within(usa, namerica)` derives `within_recursive(usa, 'North America')`, and again with
`within(idaho, usa)` derives `within_recursive(idaho, 'North America')`. Rule 3 then finds people whose birthplace
and residence derive to the requested names. Where Cypher and SPARQL start with `SELECT`, Datalog takes small steps
that can be named, combined and reused, like functions that call each other, recursion included. It is less handy
for one-off queries but copes better with complex data.

**The chapter in one picture.** Data began as one big tree (hierarchical), and the relational model was invented to
handle many-to-many. NoSQL then split two ways: document databases for self-contained documents with rare links, and
graph databases where anything may be related to everything. Each model can be emulated in another (a graph in
tables), but the result is often awkward, which is why there are different systems for different purposes. Document
and graph stores usually skip schema enforcement, yet the application still assumes a structure; the question is
only whether the schema is explicit (on write) or implicit (on read). Other models exist too: genome
sequence-similarity search (e.g. GenBank), particle-physics analysis at hundreds of petabytes, and full-text search.

## Diagram

The three query styles side by side for the same question.

```mermaid
flowchart TB
  Q["Who was born in the US and lives in Europe?"]
  Q --> C["Cypher: MATCH (p)-[:BORN_IN]->()-[:WITHIN*0..]->(us), (p)-[:LIVES_IN]->()-[:WITHIN*0..]->(eu)"]
  Q --> S["SPARQL: ?p :bornIn / :within* / :name 'United States'"]
  Q --> D["Datalog: rules within_recursive and migrated, then ?- migrated(Who, US, Europe)"]
  Q --> R["SQL: WITH RECURSIVE in_usa, in_europe, ... then join"]
```

## Trade-offs

| Language | Style | Best for | Weak at |
| --- | --- | --- | --- |
| Cypher | Declarative pattern matching | Property graphs, path queries | Exchange of data across organisations |
| SPARQL | Declarative triple patterns | RDF data, merging datasets with URIs | Readability of verbose RDF tooling |
| Datalog | Rules building on rules | Complex, reusable logic; recursion | Quick one-off queries |
| SQL (recursive CTE) | Declarative, fixed joins + recursion | Data already in relational tables | Long, clumsy traversal queries |

## In real systems

- RDF and SPARQL are used for public linked data; Wikidata, for example, offers a public SPARQL query service.
- Datalog-style rules live on in Datomic and in other rule and logic engines, wherever queries are composed from
  named, reusable derivations.
- Many teams keep triples or a property graph *inside* one product (a knowledge graph of entities) without
  publishing anything to the semantic web, which is exactly the chapter's point.

## Pitfalls and misconceptions

- **"Triple-stores are the semantic web."** The data model stands on its own; you can use triples with no interest in
  publishing RDF.
- **Treating URIs as links that must resolve.** In RDF they are namespaces to avoid name clashes, not pages.
- **"Datalog is just odd syntax."** Its strength is composition: rules derive new predicates that other rules and
  queries reuse.
- **"Schemaless graph or document store, so no schema."** The structure still lives in your code (schema-on-read).

## Interview angle

You may be asked to compare data models at the end of a design discussion. Give the chapter's summary in one breath:
document for self-contained records with rare links, relational for structured data with joins, graph when
everything relates to everything; each can emulate the others, but awkwardly. Knowing that SPARQL inspired Cypher's
patterns, and that Datalog's rules underpin recursive queries, shows depth beyond SQL.

## Check yourself

<details><summary>How can one triple shape express both properties and edges?</summary>If the object is a primitive value, the predicate and object act as a property of the subject (lucy, age, 33). If the object is another vertex, the predicate is an edge label from subject to object (lucy, marriedTo, alain).</details>

<details><summary>Give two differences between graph databases and the CODASYL network model.</summary>Any two of: no schema restricting which records may link; any vertex reachable directly by ID or index rather than only by access paths; edges are unordered rather than ordered sets; declarative query languages are available instead of only imperative navigation.</details>

<details><summary>How does Datalog work out that Idaho is in North America?</summary>Rule 1 derives within_recursive(namerica, 'North America') from the name fact. Rule 2 combines within(usa, namerica) with it to derive within_recursive(usa, 'North America'), then within(idaho, usa) to derive within_recursive(idaho, 'North America').</details>

## Read in the book

pp. 55–64 (Triple-Stores and SPARQL, The Foundation: Datalog, and the chapter summary).
