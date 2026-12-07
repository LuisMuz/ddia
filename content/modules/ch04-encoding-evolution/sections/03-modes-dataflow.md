## Big idea

Compatibility is a relationship between whoever encodes data and whoever decodes it, so it depends on how data flows.
Through a **database**, the writer sends a message to a future reader, and [[data-outlives-code|data outlives code]].
Through **services** ([[rest|REST]] and [[remote-procedure-call|RPC]]), a client waits for a server's reply over an
unreliable network. Through a [[message-broker|message broker]] or [[actor-model|actors]], messages flow one way and
asynchronously. Each mode needs backward and forward compatibility in its own way.

## Explanation

**Who encodes, who decodes?** Whenever data goes to a process that does not share your memory, over the network or
into a file, it is encoded. Backward and forward compatibility let you upgrade parts of a system independently. The
three common flows are databases, service calls, and asynchronous message passing.

**Dataflow through databases.** The process that writes encodes; the process that reads decodes. With one process,
storing data is like sending a message to your future self, and backward compatibility is plainly required. Usually
many processes share the database: different services, or several instances of one, some of them running new code
during a [[rolling-upgrade|rolling upgrade]]. So a value written by new code may be read by old code: forward compatibility is needed
too.

There is a subtle trap. New code adds a field and writes it. Old code reads the record, updates something, and
writes it back. The right outcome is that the new field survives, even though the old code could not interpret it.
The encodings from sections 4.1–4.2 can preserve unknown fields, but an application that decodes into its own model
objects and re-encodes them may silently drop the field. It is not hard to fix, but you have to know about it.

**Data outlives code.** A database can hold values written five milliseconds ago next to values written five years
ago. You can replace all application code within minutes, but old data stays in its original encoding unless you
rewrite it. Migrating a large dataset is expensive, so databases avoid it. Most relational databases add a column
with a null default without touching existing rows, filling in nulls when old rows are read (MySQL often rewrites the
table anyway). LinkedIn's Espresso stores [[avro|Avro]] and uses its evolution rules. Either way, the whole database *looks*
as if it had one schema although it holds records from many schema versions.

**Archival storage.** Snapshots for backup or for a [[data-warehouse|warehouse]] are usually re-encoded with the latest schema, since
the data is being copied anyway. A dump is written once and then immutable, so Avro object container files fit well,
and it is a good moment to switch to a column-oriented format such as Parquet (section 3.4).

**Dataflow through services.** The usual arrangement has clients and servers; the server's API over the network is a
*service*. The web is the model: browsers send `GET` and `POST` requests, using agreed standards (HTTP, URLs, TLS,
HTML), so any browser can reach any site. Native apps and in-browser JavaScript (Ajax) are clients too, usually
receiving JSON rather than HTML, over an application-specific API that both sides must agree on. A server can itself
be a client of another service (a web app calling its database). Splitting a large application into services by area
of functionality is [[service-oriented-architecture|service-oriented architecture]] (SOA), refined and rebranded as
microservices.

Services resemble databases, with one difference: instead of arbitrary queries, they expose only the inputs and
outputs their business logic allows, which encapsulates the data. A main goal is that each team can deploy its
service independently and often, without coordinating with others. So old and new clients and servers *will* run
at the same time, and the encoding must be compatible across API versions.

**Web services: REST and SOAP.** A service spoken over HTTP is a web service, used by apps on users' devices,
between services inside one organisation (middleware), and between organisations (payments, OAuth).

- **[[rest|REST]]** is a design philosophy, not a protocol. It builds on HTTP: simple data formats, URLs to identify
  resources, and HTTP's own features for caching, authentication and content negotiation. It is popular for
  cross-organisation integration and associated with microservices. OpenAPI (Swagger) can describe RESTful APIs and
  generate documentation. Even REST's own camp argues, for example over HATEOAS (hypermedia as the engine of
  application state).
- **[[soap|SOAP]]** is an XML-based protocol that aims to be independent of HTTP, with a sprawling family of WS-*
  standards. APIs are described in WSDL, which enables code generation of local classes. WSDL is not human-readable,
  messages are too complex to write by hand, and interoperability between vendors is often poor, so SOAP depends on
  tooling. Still used in large enterprises, it has fallen out of favour elsewhere. (SOAP is a technology; SOA is an
  architectural approach. They are unrelated despite the names.)

**The problem with RPC.** EJB and Java RMI (Java only), DCOM (Microsoft only) and CORBA (very complex, with no
compatibility story) all follow the [[remote-procedure-call|remote procedure call]] idea from the 1970s: make a
network request look like a local function call, called [[location-transparency|location transparency]]. That
abstraction is fundamentally flawed, because a network request differs from a function call:

- **Unpredictable.** Requests or responses get lost and remote machines are slow or down, all outside your control,
  so you must expect failures and retry.
- **A fourth outcome.** Besides result, exception or hang, a request can time out, and then you do not know whether
  it happened (Chapter 8).
- **Retries can duplicate actions.** If only responses were lost, retrying repeats the action, unless the protocol
  has deduplication, or [[idempotence|idempotence]] (Chapter 11).
- **Variable [[latency|latency]].** Sub-millisecond on a good day, seconds when the network or server is overloaded.
- **No pointers.** All parameters must be encoded as bytes, which gets awkward for large objects.
- **Cross-language types.** Client and server may use different languages with different types (recall JavaScript
  and integers above 2⁵³).

So it is pointless to make a remote service look like a local object. Part of REST's appeal is that it does not hide
the network.

**Current RPC frameworks** are built on this chapter's encodings: [[thrift|Thrift]] and Avro include RPC, gRPC uses Protocol
Buffers, Finagle uses Thrift, Rest.li uses JSON over HTTP. They are more honest about remoteness: Finagle and Rest.li
return *futures* (promises) for asynchronous actions that may fail, which also simplifies calling several services
in parallel, and gRPC supports *streams* of requests and responses. Some offer service discovery (finding a service's
IP address and port, Chapter 6). Binary RPC can outperform JSON over REST, but REST is easy to experiment with and
debug (a browser or `curl`, no code generation), works on every platform, and has a huge ecosystem of servers,
caches, load balancers, proxies, firewalls and monitoring and testing tools. So REST dominates public APIs, while RPC
frameworks are mostly used between services of one organisation, typically in one datacenter.

**Evolving service APIs.** A useful simplification: servers are upgraded before clients. Then you need backward
compatibility for requests (new servers read old requests) and forward compatibility for responses (old clients read
new responses). Each RPC scheme inherits its rules from its encoding: Thrift, gRPC and Avro RPC follow their format's
rules; SOAP uses XML schemas, which can evolve but with subtle pitfalls; RESTful JSON APIs usually treat adding
optional request parameters and adding response fields as compatible changes. Across organisations, a provider cannot
force clients to upgrade, so compatibility must last a long time, perhaps forever, and breaking changes often mean
running several API versions side by side. There is no agreed way for a client to choose a version: a number in the
URL, the HTTP `Accept` header, or, with API keys, a version stored per client on the server and changed through an
admin interface.

**Message-passing dataflow.** Asynchronous message passing sits between RPC and databases. As with RPC, a client's
*message* reaches another process with low latency. As with a database, it does not go over a direct connection but
through an intermediary that stores it for a while: a [[message-broker|message broker]] (message queue,
message-oriented middleware). Compared with direct RPC, a broker:

- buffers messages when the recipient is unavailable or overloaded, improving reliability;
- redelivers messages to a process that crashed, so they are not lost;
- spares the sender from knowing the recipient's IP address and port, which helps in clouds where machines come and
  go;
- can deliver one message to several recipients;
- decouples sender from recipient logically: the sender publishes and does not care who consumes.

The communication is usually *one-way*: the sender does not wait for delivery or expect a reply (a reply, if any,
goes on a separate channel).

**Message brokers.** Commercial products (TIBCO, IBM WebSphere, webMethods) once dominated; open source brokers such as
RabbitMQ, ActiveMQ, HornetQ, NATS and Apache Kafka took over (compared in Chapter 11). Generally a producer sends a
message to a named *queue* or *topic*, and the broker delivers it to one or more consumers or subscribers; many
producers and consumers can share a topic. A consumer can publish to another topic (chaining) or to a reply queue
(request/response, like RPC). Brokers do not impose a data model: a message is bytes plus metadata, so any encoding
works. A backward- and forward-compatible encoding lets you deploy publishers and consumers independently in any
order. A consumer that republishes messages must preserve unknown fields, the same trap as with databases.

**Distributed actor frameworks.** The [[actor-model|actor model]] handles concurrency without threads, locks and
races: logic lives in *actors*, each usually one client or entity with private state, communicating only through
asynchronous messages, which may be lost. Each actor processes one message at a time and is scheduled independently.
Distributed actor frameworks use the same messaging across nodes, encoding messages transparently when they cross the
network. Location transparency works better here than in RPC, because actors already assume messages can be lost even
locally; there is less mismatch between local and remote. Such a framework combines a broker with the actor model, but
rolling upgrades still need forward and backward compatibility, because new and old nodes exchange messages. In 2017:

- **Akka** used Java's built-in serialization by default (no compatibility), replaceable with [[protocol-buffers|Protocol Buffers]] to allow
  rolling upgrades.
- **Orleans** used a custom format that did not support rolling upgrades: you started a new cluster, moved traffic and
  shut the old one down, unless you plugged in another serializer.
- **Erlang OTP** made changing record schemas surprisingly hard; rolling upgrades needed careful planning, though the
  JSON-like maps type added in 2014 promised to help.

**Chapter summary.** Encodings affect efficiency, but above all your architecture and how you can deploy. Rolling
upgrades release without downtime and catch bad releases early, which is great for [[evolvability|evolvability]], but they mean
different nodes run different versions, so all data must be backward and forward compatible. Language-specific
formats usually fail at this; JSON, XML and CSV depend on how carefully you use them; Thrift, Protocol Buffers and
Avro give compact encodings with well-defined evolution rules, at the price of needing decoding before a human can
read them. Data flows through databases (writer encodes, reader decodes), through RPC
and REST (client encodes requests, server encodes responses), and through asynchronous messages (sender encodes,
recipient decodes).

## Diagram

Three modes of dataflow, and which direction of compatibility each needs.

```mermaid
flowchart LR
  subgraph DB["Through a database"]
    A1[Writer, any version] -->|encode| D[(Records from many schema versions)]
    D -->|decode| A2[Reader, any version]
  end
  subgraph SVC["Through services (servers upgraded first)"]
    C[Client] -->|"request: backward compatible"| S[Server]
    S -->|"response: forward compatible"| C
  end
  subgraph MSG["Through a message broker"]
    P[Producer] -->|"publish, no reply awaited"| B[(Queue or topic)]
    B -->|deliver| K1[Consumer 1]
    B -->|deliver| K2[Consumer 2]
  end
```

## Trade-offs

| Mode | Timing | Compatibility needed | Watch out for |
| --- | --- | --- | --- |
| Database | Writer and reader may be years apart | Both directions, for as long as old data exists | Old code dropping unknown fields on rewrite; costly migrations |
| REST / JSON over HTTP | Synchronous request and response | Backward on requests, forward on responses | Clients you cannot upgrade; versioning scheme |
| Binary RPC (gRPC, Thrift) | Synchronous; streams possible | The encoding's rules | Pretending the network is a local call; retries without idempotence |
| Message broker | Asynchronous, one-way, buffered | Both directions; deploy in any order | Consumers that republish and lose unknown fields |
| Distributed actors | Asynchronous messages | Both directions during rolling upgrades | Default serializers without compatibility |

## In real systems

- gRPC, built on Protocol Buffers and HTTP/2, has become a common default for calls between internal services, while
  public APIs remain mostly REST with JSON.
- Payment APIs such as Stripe's pin each account to an API version and let it upgrade on its own schedule, the
  "version stored per client" approach from the book.
- Online schema-change tools for MySQL and PostgreSQL's fast `ADD COLUMN` exist because rewriting a big table is
  exactly the cost the chapter warns about.

## Pitfalls and misconceptions

- **"An RPC is just a function call."** It can time out with an unknown outcome, take wildly variable time, and run
  twice if retried.
- **Retrying non-idempotent requests.** A lost response plus a retry can charge a customer twice.
- **Decode into model objects, re-encode, lose fields.** Old code silently deletes data written by new code.
- **"Once the code is deployed, the old format is gone."** Data outlives code; five-year-old records are still there.
- **"SOAP is required for SOA."** One is a protocol, the other an architectural style.

## Interview angle

In system design, say how each component talks: synchronous REST or gRPC calls where a reply is needed now, a
message broker where work can be buffered or fanned out, and the database as communication across time. Then cover
evolution: servers first (backward-compatible requests, forward-compatible responses), versioning for external
clients, idempotency keys for retried calls, and preserving unknown fields. Mentioning that RPC cannot hide the
network shows you know the failure modes.

## Check yourself

<details><summary>Why can an old version of an application destroy data written by a new version?</summary>If old code reads a record containing a field it does not know, decodes it into its own model objects, and writes it back, the unknown field can be dropped during re-encoding. The fix is to preserve unknown fields.</details>

<details><summary>Give three ways a network request differs from a local function call.</summary>Any three of: it can be lost or fail for reasons outside your control; it can time out with no way to know whether it took effect; retrying may perform the action twice unless it is idempotent; its latency varies wildly; parameters must be encoded into bytes; client and server may use different languages and types.</details>

<details><summary>If servers are always upgraded before clients, which compatibility does a service API need?</summary>Backward compatibility on requests (new servers must accept requests from old clients) and forward compatibility on responses (old clients must cope with responses from new servers).</details>

## Read in the book

pp. 128–139 (Modes of Dataflow: through databases, through services with REST and RPC, message passing), plus the
chapter summary on pp. 139–140.
