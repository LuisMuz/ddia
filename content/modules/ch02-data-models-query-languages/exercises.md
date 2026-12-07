# Exercises

## Exercise 1: One résumé, two models

**Goal:** feel where the document model is easy and where [[join|joins]] creep back in.

**Steps:**

1. In PostgreSQL (or SQLite), create the normalised schema: `users`, `positions`, `education`, `organizations`,
   `regions`. Insert three users who share one region and two employers.
2. In the same database, add a `profiles` table with a single JSON column holding each résumé as one document
   (positions and education nested inside, `region_id` and `organization_id` as references).
3. Write queries for both designs:
   - load the full profile of one user;
   - list every user who worked at a given organisation;
   - rename an organisation everywhere.
4. Add a "recommendations" feature: a user writes a recommendation that must show the author's *current* name.
   Change both designs to support it.

**Hints:** in PostgreSQL, use `jsonb`, the `->` and `->>` operators, and `jsonb_array_elements` to look inside a
list. Count round trips and the rows touched per query. For step 4, decide what the document stores: a copy of the
author's name, or a reference.

<details><summary>Solution outline</summary>

- Loading one profile: one read of the document versus a multi-way join (or several queries) in the normalised
  schema. This is the [[data-locality|locality]] win.
- "Who worked at X" and "rename X" are easy when organisations are referenced by ID, in both designs. If the
  documents had stored the organisation's *name*, renaming would touch every profile ([[normalization]]).
- Recommendations add a [[many-to-many-relationship|many-to-many]] link between users. Storing the author's name
  inside the document goes stale (denormalised); storing `author_id` needs a join at read time. The document design
  ends up doing the same reference resolution as the relational one.

</details>

## Exercise 2: The shark report three ways

**Goal:** compare imperative code, [[mapreduce|MapReduce]] and a [[declarative-query-language|declarative query]]
on the same question.

**Steps:**

1. Generate 100,000 observation records (timestamp over two years, `family` from a short list, `num_animals` from 1
   to 10) and load them into SQLite and into a list in Python.
2. Count sharks per month three ways:
   - a Python loop that filters, buckets by `YYYY-MM` and sums;
   - your own tiny MapReduce: `map(record) -> [(key, value)]`, a shuffle that groups by key, and
     `reduce(key, values)`;
   - one SQL query with `GROUP BY` (`strftime('%Y-%m', ts)` in SQLite).
3. Now parallelise the MapReduce version with `multiprocessing` (split the input into four chunks, map in parallel,
   then merge and reduce). Then add an index on `family` in SQLite and compare query plans with
   `EXPLAIN QUERY PLAN`.
4. Make the `map` function impure on purpose (for example, append to a global list or write to a file) and run the
   parallel version twice. What goes wrong?

**Hints:** keep map and reduce separate from the framework code. In step 3 the SQL text does not change at all; only
the plan does.

<details><summary>Solution outline</summary>

- All three give the same numbers. The loop fixes *how*; MapReduce fixes the per-record logic but lets the framework
  choose where and in what order to run it; SQL states only *what*.
- Parallelising MapReduce works without changing `map` or `reduce` because they are [[pure-function|pure]]. The loop
  has to be restructured by hand.
- Adding the index changes the SQL plan without touching the query: the optimizer chose a new access path.
- An impure `map` gives side effects that depend on scheduling (duplicates, missing entries, interleaved writes), which
  is why the chapter requires map and reduce to be pure.

</details>

## Exercise 3: Who emigrated? Four query languages, one graph

**Goal:** write the chapter's emigration query in SQL with a [[recursive-common-table-expression|recursive CTE]],
then in a [[datalog|Datalog]]-style rule engine, and compare.

**Steps:**

1. In SQLite or PostgreSQL, create the `vertices` and `edges` tables from section 2.4 (indexes on both
   `tail_vertex` and `head_vertex`). Load a small world: continents, countries, states or regions, cities, and five
   people with `born_in` and `lives_in` edges at different levels (one person born "in a state", another "in a
   city").
2. Write the `WITH RECURSIVE` query that returns the names of people born in the United States who live in Europe.
   Check the answer by hand.
3. Write the same logic in Python as rules over a set of facts: `within_recursive` (rules 1 and 2) and `migrated`
   (rule 3). Apply rules repeatedly until no new facts appear (a *fixpoint*), then answer the query.
4. Add a new fact, such as a city inside an existing region, and rerun both versions without changing the queries.
5. Optional: load the same data into Neo4j (or any engine that speaks Cypher) and run the four-line `MATCH` query.

**Hints:** in SQLite, `json_extract(properties, '$.name')` reads a property. For the rule engine, store facts as
tuples in a Python `set` and loop while the set keeps growing. Print the derived `within_recursive` facts to watch the
recursion unfold.

<details><summary>Solution outline</summary>

- The recursive CTE starts from the target location and repeatedly adds vertices with a `within` edge into the set,
  then joins `born_in` and `lives_in` edges against the two sets. It works for any depth, but it is long.
- The rule version derives `within_recursive(place, name)` for every place and every enclosing name, exactly as in the
  chapter's Idaho example, then `migrated` matches people against it. Rules are reusable: `within_recursive` also
  answers "everything in Europe".
- Adding a new city needs no query changes in any version. That is the [[graph-model|graph model's]] evolvability,
  and the declarative queries keep up.
- Cypher's `-[:WITHIN*0..]->` expresses the whole recursion in one clause, which is why the chapter compares 4 lines
  with 29.

</details>
