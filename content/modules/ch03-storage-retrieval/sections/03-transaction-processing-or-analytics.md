## Big idea

Databases serve two very different workloads. [[oltp|Transaction processing]] looks up and changes a few records
at a time, by key, for users. [[olap|Analytics]] scans millions of records, reads a few columns and aggregates them,
for analysts. Large companies therefore copy their operational data into a separate [[data-warehouse|data
warehouse]] through [[etl|ETL]], and model it as a [[star-schema|star schema]]: one huge table of events surrounded by
descriptive tables.

## Explanation

**Where "transaction" comes from.** Early database writes mostly were commercial transactions: a sale, an order, a
salary payment. The word stuck even as databases took on blog comments, game moves and address books. Here a
transaction just means a group of reads and writes that belong together. It does not imply the ACID guarantees
(Chapter 7), and *transaction processing* only means clients get low-latency reads and writes, as opposed to batch
jobs that run once a day (Chapter 10).

**Two access patterns.** Most applications look up a small number of records by key through an [[index|index]], and insert or
update records from user input. Because these applications are interactive, the pattern is called online transaction
processing ([[oltp|OLTP]]). Analytics looks different: a query scans a huge number of records, reads only a few
columns from each, and returns aggregates (count, sum, average) instead of raw rows. "What was each store's revenue in
January?" or "How many extra bananas did the promotion sell?" Such queries feed reports for business intelligence.
This pattern is online analytic processing ([[olap|OLAP]]); the "online" probably refers to analysts exploring
interactively rather than running only fixed reports.

| | OLTP | OLAP |
| --- | --- | --- |
| Main read pattern | A few records per query, fetched by key | Aggregates over a large number of records |
| Main write pattern | Random-access, low-latency writes from user input | Bulk import (ETL) or an event stream |
| Used by | End users, through a web application | Internal analysts, for decision support |
| Data represents | The latest state, now | The history of events over time |
| Dataset size | Gigabytes to terabytes | Terabytes to petabytes |

The line is not always sharp, but the differences are large enough to matter for storage.

**Data warehousing.** At first one database served both, and SQL handles both kinds of query well. From the late
1980s, companies started running analytics on a separate database instead. A large enterprise may run dozens of OLTP
systems (the website, shop tills, stock tracking, delivery routing, suppliers, staff), each run by its own team. These
systems must be highly available with low [[latency|latency]], so their administrators do not want analysts running expensive
ad hoc scans on them. A [[data-warehouse|data warehouse]] is a separate, read-only copy of data from all of them,
which analysts can query freely without hurting operations.

Data reaches it through [[etl|Extract–Transform–Load]]: extract from the OLTP databases (a periodic dump or a
continuous stream of changes), transform into an analysis-friendly schema, clean it up, and load it. Small companies
rarely need this: they have few systems and little data, which a normal SQL database or even a spreadsheet can
analyse. The real advantage of a separate warehouse is that it can be *optimised for analytic access patterns*. The
indexes from sections 3.1–3.2 suit OLTP but are poor at analytics, which is what section 3.4 addresses.

**Same SQL, different insides.** Warehouses are usually relational, because SQL suits analytic queries, and many
graphical tools generate SQL so analysts can drill down, slice and dice. A warehouse and an OLTP database may both
speak SQL, yet their internals differ because they are tuned for different query patterns. Vendors increasingly
specialise in one workload. Microsoft SQL Server and SAP HANA support both, but increasingly as two separate storage
and query engines behind one SQL interface. In 2017 the commercial warehouses were Teradata, Vertica, SAP HANA and
ParAccel (hosted by Amazon as Redshift). Open source "SQL-on-Hadoop" projects (Apache Hive, Spark SQL, Cloudera
Impala, Facebook Presto, Apache Tajo, Apache Drill) were young challengers, some based on Google's Dremel.

**Stars and snowflakes.** OLTP uses many data models (Chapter 2); analytics mostly uses one formula, the
[[star-schema|star schema]], also called dimensional modelling. Take a grocery chain:

- At the centre is a [[fact-table|fact table]], `fact_sales`. Each row is one event at a particular time, here one
  customer buying one product (for web analytics it might be one page view or click). Recording individual events
  keeps analysis flexible, so fact tables grow enormous: big enterprises such as Apple, Walmart or eBay hold tens of
  petabytes of transaction history, mostly in fact tables. A basket of several products becomes several fact rows.
- Some fact columns are attributes, such as the sale price and the supplier cost (so margins can be computed).
- The others are [[foreign-key|foreign keys]] to [[dimension-table|dimension tables]], which describe the who, what,
  where, when, how and why of each event. `dim_product` holds each product's SKU, description, brand, category, fat
  content and package size. Even the date is usually a dimension, so extra facts about a day, such as whether it was
  a public holiday, can be used in queries.

Drawn out, the fact table sits in the middle with dimension tables around it like the rays of a star. A
[[snowflake-schema|snowflake schema]] breaks dimensions further into sub-dimensions (separate brand and category
tables referenced from `dim_product`). Snowflakes are more [[normalization|normalised]], but analysts usually prefer
stars because they are simpler to query.

**Wide tables.** Warehouse tables are wide. Fact tables often have more than 100 columns, sometimes several hundred,
and dimension tables carry every detail that might matter for analysis: whether a store has a bakery, its floor
area, when it opened or was remodelled, how far it is from a highway.

## Diagram

Getting data into a warehouse, and the shape it takes there.

```mermaid
flowchart LR
  WEB[(Website DB)] --> E[Extract]
  POS[(Till systems DB)] --> E
  STOCK[(Inventory DB)] --> E
  E --> T[Transform and clean]
  T --> L[Load]
  L --> F[(fact_sales)]
  F --- DD[dim_date]
  F --- DP[dim_product]
  F --- DS[dim_store]
  F --- DC[dim_customer]
  F --- DPR[dim_promotion]
  A[Analysts and BI tools] -->|SQL| F
```

## Trade-offs

| Choice | Gains | Costs |
| --- | --- | --- |
| Run analytics on the OLTP database | No pipeline; data always current | Expensive scans slow down user-facing transactions |
| Separate data warehouse via ETL | Free querying; storage tuned for analytics; one place for all sources | A pipeline to build and run; data lags behind the source |
| Star schema | Simple to query; few joins from fact to dimension | Dimensions repeat values (brand and category as strings) |
| Snowflake schema | More normalised dimensions | More joins; harder for analysts |
| Store individual events as facts | Any question can be asked later | Fact tables become enormous |

## In real systems

- Cloud warehouses such as Amazon Redshift, Google BigQuery (which grew out of Dremel) and Snowflake now dominate.
  They are column stores, the subject of section 3.4.
- Many teams now load raw data first and transform it inside the warehouse ("ELT"), but the purpose is the same:
  keep analytic queries off the OLTP systems.
- Event-tracking tools for web and product analytics produce exactly the chapter's fact tables: one row per page view
  or click, with foreign keys to user, page and campaign dimensions.

## Pitfalls and misconceptions

- **"Transaction means ACID."** In "transaction processing" it only means low-latency reads and writes for clients.
- **"A warehouse is just a bigger copy of the production database."** Its schema is reshaped for analysis (stars) and
  its [[storage-engine|storage engine]] is built for scans.
- **Running ad hoc analytics on production.** One large scan can hurt every user-facing request.
- **"Every company needs a warehouse."** With a few systems and little data, a normal SQL database may be enough.
- **Over-normalising for analysts.** A snowflake saves a little space but makes every query harder to write.

## Interview angle

When asked to design analytics or reporting for a product, separate the paths: keep the OLTP database serving users,
stream or batch changes into a warehouse, and model them as a fact table of events with dimension tables. Explain why
(different access patterns, protecting latency) and what it costs (pipeline work, data delay). Being able to sketch a
star schema for the domain on the spot is a common follow-up.

## Check yourself

<details><summary>Give three ways OLTP and OLAP workloads differ.</summary>OLTP reads a few records by key, writes randomly with low latency from user input, serves end users and holds the current state. OLAP aggregates over many records, loads in bulk or from a stream, serves analysts and holds the history of events. OLAP datasets are also usually far larger.</details>

<details><summary>Why do companies keep a separate data warehouse instead of querying their OLTP databases?</summary>Analytic scans are expensive and would hurt the low-latency transactions users depend on, and data is spread over many OLTP systems. A separate warehouse combines them through ETL and can use storage tuned for analytic queries.</details>

<details><summary>In a star schema, what goes in the fact table and what goes in the dimension tables?</summary>Each fact table row is one event (a sale, a click) with attributes such as price, plus foreign keys. Dimension tables describe the who, what, where, when, how and why of events, such as products, stores, customers and dates.</details>

## Read in the book

pp. 90–95 (Transaction Processing or Analytics?, Data Warehousing, Stars and Snowflakes: Schemas for Analytics).
