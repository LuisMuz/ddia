## Big idea

A [[declarative-query-language|declarative query language]] says *what* result you want; an
[[imperative-query|imperative]] program says *how* to compute it, step by step. Saying less gives the system freedom
to reorder, [[index|index]], move data around and parallelise without breaking your query. That is why SQL beat the cursor-based
APIs of IMS and CODASYL, why CSS beats styling by hand in JavaScript, and why MongoDB added a declarative pipeline next
to [[mapreduce|MapReduce]].

## Explanation

**Two ways to find the sharks.** Imperatively, you loop over a list of animals, test each one and push the matches
into a new list. In relational algebra you write a selection, σ<sub>family = "Sharks"</sub>(animals), and SQL follows
it closely: `SELECT * FROM animals WHERE family = 'Sharks'`. The imperative version fixes an order of operations; the
declarative one only states conditions, plus how to sort, group or aggregate.

**Why declarative wins.**

- *Concise and easier to work with.*
- *It hides the engine.* The optimizer picks indexes, join methods and execution order, and the database can improve
  performance without anyone changing queries.
- *Fewer promises.* The loop above returns animals in list order. If the database compacts storage and moves records,
  can it tell whether your code depended on that order? It cannot. SQL never promised an order, so the database is
  free to move records. Being less powerful is exactly what gives the database room to optimise.
- *Parallel execution.* CPUs now gain speed by adding cores rather than clock speed. Imperative code fixes a sequence
  of steps and is hard to spread across cores or machines; a declarative query only describes the result, so the
  engine may run it in parallel.

**Declarative on the web.** To highlight the title of the selected navigation item, CSS says `li.selected > p {
background-color: blue; }`, and XSL/XPath can say the same (`li[@class='selected']/p`). The imperative alternative walks
the DOM with nested loops and sets a style attribute. It is longer and harder to read, and it is also wrong in two ways:

1. When the user selects another page, the blue stays until reload. The browser removes a CSS rule's effect
   automatically once it no longer matches.
2. To use a faster DOM API you must rewrite the code. Browser vendors can speed up CSS and XPath without breaking
   anyone.

IMS and CODASYL forced the DOM-loop style on databases: COBOL code iterating one record at a time.

**MapReduce querying.** MapReduce is a model for bulk processing across many machines, popularised by Google. Some
NoSQL stores (MongoDB, CouchDB) offered a limited form for read-only queries across documents. It sits between
declarative and imperative: you supply snippets of code, and the framework calls them repeatedly.

The example is a monthly count of shark sightings. In SQL it is a `WHERE family = 'Sharks'` filter, `GROUP BY`
the month (from `date_trunc('month', …)`) and `sum(num_animals)`. In MongoDB's MapReduce:

- a declarative `query` filter selects shark documents (a MongoDB extension);
- `map` runs once per matching document and *emits* a key such as `"1995-12"` with that document's animal count;
- emitted pairs are grouped by key, and `reduce` runs once per key, summing the counts: two sightings of 3 and 4 in
  December 1995 become `reduce("1995-12", [3, 4])`, which returns 7;
- the result is written to an output collection.

`map` and `reduce` must be [[pure-function|pure functions]]: they use only their inputs, make no extra database
queries and have no side effects. That lets the database run them anywhere, in any order, and rerun them after a
failure. They can still parse strings, call libraries and compute.

**MapReduce's limits.** It is low-level. You must write two carefully coordinated functions, which is often harder
than one query, and opaque code gives an optimizer little to work with. SQL can be compiled into a pipeline of
MapReduce jobs, but distributed SQL does not need MapReduce at all: nothing in SQL ties it to one machine. So MongoDB
2.2 added the [[aggregation-pipeline|aggregation pipeline]], a declarative language with stages such as `$match` and
`$group`. It is roughly as expressive as a subset of SQL, written as JSON instead of English-like sentences. A NoSQL
system can end up reinventing SQL in disguise.

## Diagram

The shark report as MapReduce: filter, map per document, group by key, reduce per group.

```mermaid
flowchart LR
  D1["Sighting: 25 Dec 1995, 3 sharks"] --> M1["map: emit('1995-12', 3)"]
  D2["Sighting: 12 Dec 1995, 4 sharks"] --> M2["map: emit('1995-12', 4)"]
  M1 --> G["group by key: '1995-12' → [3, 4]"]
  M2 --> G
  G --> R["reduce: sum → 7"]
  R --> OUT[("report collection")]
```

## Trade-offs

| Approach | Strength | Weakness |
| --- | --- | --- |
| Imperative code over records | Full control; any logic | Fixes order and method; hard to parallelise or optimise; breaks when storage changes |
| Declarative query (SQL, CSS, aggregation pipeline) | Concise; the engine optimises and parallelises; survives engine changes | Only expresses what the language supports |
| MapReduce | Arbitrary code inside a distributed framework; restartable because functions are pure | Two coordinated functions; little room for an optimizer |

## In real systems

- MongoDB later deprecated its `mapReduce` command in favour of the aggregation pipeline (from version 5.0), which
  is where the chapter's argument leads.
- Some SQL databases let you add JavaScript functions to queries, so custom code in a query is not unique to
  MapReduce.
- The same idea runs through modern tools: React's declarative rendering, SQL on data lakes and dataframe query
  planners all let the engine choose *how*.

## Pitfalls and misconceptions

- **"SQL only runs on one machine; MapReduce is for clusters."** Nothing in SQL limits it to one machine, and many
  distributed SQL engines do not use MapReduce.
- **Relying on unspecified order.** If a query has no `ORDER BY`, the row order is not part of the result. Code that
  depends on it breaks when storage or plans change.
- **Side effects in map or reduce.** Functions may run more than once and in any order; a side effect may run twice
  or not at all.
- **"Declarative" does not mean "slow to write".** It is usually shorter; the cost is that you can only say what the
  language can express.

## Interview angle

"Why are declarative query languages preferred?" Give the three reasons: the optimizer chooses the plan, fewer
guarantees leave room for the engine to optimise, and the work can run in parallel. Then show the trade-off with
MapReduce: arbitrary code is flexible, but a [[query-optimizer|query optimizer]] cannot see inside it. Bonus: explain why map and reduce
must be pure (so they can be retried and run in any order).

## Check yourself

<details><summary>Why can a database reorganise records safely under SQL but not under imperative access code?</summary>SQL never promised an order (without ORDER BY), so moving records cannot break a query. Imperative code might depend on the order it saw, and the database cannot know whether it does.</details>

<details><summary>Why must MapReduce's map and reduce functions be pure?</summary>So the framework can run them on any machine, in any order, and rerun them after failures without changing the result: they use only their inputs, make no extra queries and have no side effects.</details>

<details><summary>What problem with MapReduce did MongoDB's aggregation pipeline address?</summary>Writing two carefully coordinated functions is harder than writing one query, and opaque code gives the optimizer little to work with. The declarative pipeline is easier to write and easier to optimise.</details>

## Read in the book

pp. 42–49 ("Query Languages for Data": Declarative Queries on the Web, MapReduce Querying).
