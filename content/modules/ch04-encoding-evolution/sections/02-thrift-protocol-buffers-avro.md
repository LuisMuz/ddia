## Big idea

With a schema, an encoding can leave field names out of the data and still evolve safely.
[[thrift|Thrift]] and [[protocol-buffers|Protocol Buffers]] name each field by a numeric [[field-tag|field tag]]
that must never change. [[avro|Avro]] has no tags at all: it resolves the [[writers-schema|writer's schema]]
against the [[readers-schema|reader's schema]] by field name. Both support [[schema-evolution|schema evolution]] if
you follow a few rules, and the schema doubles as documentation that cannot go out of date.

## Explanation

**Schema-based binary encodings.** Protocol Buffers (from Google) and Apache Thrift (from Facebook), both open
sourced in 2007–08, work on the same principle: every encoded record needs a schema, written in an
[[interface-definition-language|interface definition language]] (IDL). The example `Person` record from section 4.1
becomes, in Thrift, `struct Person { 1: required string userName, 2: optional i64 favoriteNumber, 3: optional
list<string> interests }`, and in Protocol Buffers `message Person { required string user_name = 1; optional int64
favorite_number = 2; repeated string interests = 3; }`. A code generator turns the schema into classes in many
languages, which your application calls to encode and decode.

**What the bytes look like.**

- **Thrift BinaryProtocol (59 bytes).** Each field has a type annotation and, where needed, a length; strings are
  UTF-8. The big difference from MessagePack: no field names, only the field tags 1, 2 and 3 from the schema. A tag
  is a compact alias for a field.
- **Thrift CompactProtocol (34 bytes).** Same meaning, but the field type and tag share one byte, and integers are
  [[variable-length-integer|variable-length]]: the top bit of each byte says whether more bytes follow, so 1337 takes
  two bytes instead of eight. Numbers from −64 to 63 fit in one byte, −8192 to 8191 in two, and so on.
- **Protocol Buffers (33 bytes).** One binary format, bit-packed a little differently but much like CompactProtocol.

(Thrift actually has more formats: a C++-only DenseProtocol and two JSON-based ones.) `required` and `optional` do
not change the encoding at all; `required` only adds a runtime check that fails if the field is missing, which
catches bugs.

**Field tags and schema evolution.** An encoded record is just its fields concatenated, each identified by tag and
datatype; unset fields are left out. So the *tag* carries the meaning. You may rename a field (names never appear
in the data), but never change its tag, or all existing data becomes wrong.

- **Adding a field:** give it a new tag. Old code meets an unknown tag and skips it (the datatype tells it how many
  bytes), so forward compatibility holds. New code can read old data because the old tags keep their meaning, so
  backward compatibility holds, *provided the new field is optional or has a default*. A new required field would
  fail the check whenever new code read old data.
- **Removing a field:** the mirror image. Only optional fields can be removed, and their tag number may never be
  reused, because old data containing it may still exist.

**Changing datatypes** may work (check the documentation) but can lose precision. Widen an `int32` to an `int64`
and new code reads old data fine, but old code still holds the value in 32 bits and truncates large numbers.
Protocol Buffers has no list type, only a `repeated` marker: the same tag simply appears several times. That allows
turning an optional single-valued field into a repeated one: new code sees a list of zero or one items in old data,
and old code sees only the last item of new data. Thrift's typed `list<…>` cannot evolve that way, but it supports
nested lists.

**Avro.** Apache Avro started in 2009 as part of Hadoop, because Thrift did not fit Hadoop's needs. It has two schema
languages: Avro IDL for humans and an equivalent JSON form for machines. The example record in IDL is `record Person
{ string userName; union { null, long } favoriteNumber = null; array<string> interests; }`. There are *no tag
numbers*, and the encoding is the smallest yet, 32 bytes: just the values one after another, with nothing to
identify fields or types. A string is a length prefix and UTF-8 bytes; an integer is a variable-length number. To
decode, you walk the fields in schema order and use the schema to know each type, so the bytes only make sense with
the right schema.

**Writer's schema and reader's schema.** An application encodes with the schema it knows, perhaps compiled into it:
the [[writers-schema|writer's schema]]. A reader expects data in its own schema, the one its code relies on: the
[[readers-schema|reader's schema]]. They need not be identical, only *compatible*. When decoding, the Avro library
looks at both side by side and translates from one to the other, as the Avro specification defines:

- fields are matched *by name*, so a different field order is fine;
- a field in the writer's schema but not the reader's is ignored;
- a field the reader expects but the writer's schema lacks is filled with the reader's declared default.

**Avro's evolution rules.** Forward compatibility means a new schema as writer and an old one as reader; backward
compatibility means the reverse. You may only add or remove fields that *have a default value*. Adding a field
without a default breaks backward compatibility (new readers cannot fill it in for old data); removing one without
a default breaks forward compatibility. Avro has no nullable-by-default: to allow null you use a union type such as
`union { null, long, string }`, and null can be the default only if it is a branch of the union (strictly, the
first branch). That is more verbose but makes nullability explicit, which prevents bugs. So Avro has no
required/optional markers, only unions and defaults. Changing a type works if Avro can convert it. Renaming uses
*aliases* in the reader's schema, which is backward compatible but not forward compatible. Adding a branch to a union
is the same.

**How does the reader know the writer's schema?** Sending the whole schema with every record would cost more than
the data. It depends on the context:

- **A large file of records** (common in Hadoop): write the schema once at the start of the file, in Avro's
  [[object-container-file|object container file]] format.
- **A database of records written at different times:** prefix each record with a schema version number and keep
  the schema versions in the database; the reader looks up the writer's schema by version. LinkedIn's Espresso works
  this way.
- **A network connection:** the two sides agree on a schema version when the connection opens and use it for its
  lifetime, as Avro RPC does.

A database of schema versions is worth having anyway: it documents the data and lets you check compatibility. The
version can be an incrementing integer or a hash of the schema.

**Dynamically generated schemas.** Because Avro has no tags, a schema can be generated automatically. To dump a
[[relational-model|relational database]] in a binary format, generate one record schema per table, one field per column, named after the
column. If columns are later added or removed, just generate a new schema at the next export; readers match fields by
name, so the old reader's schema still works with the new writer's schema. With Thrift or Protocol Buffers, someone
would have to assign tags by hand on every schema change, and an automatic generator would have to take care never to
reuse an old tag. Dynamic schemas simply were not their design goal.

**Code generation.** Thrift and Protocol Buffers rely on generating code. That suits statically typed languages
(Java, C++, C#): efficient in-memory structures, type checks and IDE autocompletion. In dynamically typed languages
(JavaScript, Ruby, Python) there is no compiler to satisfy, an extra build step is unwelcome, and with generated
schemas, code generation only gets in the way. Avro makes code generation optional. An object container file embeds
the writer's schema, so it is *self-describing*: open it with the Avro library and browse it like JSON. Dataflow
languages such as Apache Pig can read Avro files, analyse them and write Avro output without anyone thinking about
schemas.

**The merits of schemas.** These schema languages are far simpler than XML Schema or JSON Schema (no "must match this
regular expression" or "between 0 and 100"), which is why they are implemented in many languages. The idea is old:
ASN.1, standardised in 1984, evolves through tag numbers too, and its DER encoding still encodes X.509 (SSL/TLS)
certificates, but it is complex and badly documented, so not a good choice for new applications. Most databases also
use a proprietary binary network protocol, decoded by the vendor's driver (ODBC, JDBC). Schema-based binary encodings
offer:

- much more compactness than binary JSON, because field names are omitted;
- documentation that is guaranteed current, because decoding needs it;
- compatibility checks of schema changes against a schema database *before* deploying;
- generated code with compile-time type checks for statically typed languages.

Schema evolution gives the same flexibility as [[schema-on-read|schemaless]] JSON databases, with better guarantees and tooling.

## Diagram

Avro schema resolution: fields are matched by name, extras are ignored, missing fields take the reader's default.

```mermaid
flowchart LR
  subgraph W["Writer's schema (version 2)"]
    W1[userName]
    W2[favoriteNumber]
    W3[photoUrl]
  end
  subgraph R["Reader's schema (version 1)"]
    R1[userName]
    R2[favoriteNumber]
    R3["interests (default: empty)"]
  end
  W1 -->|matched by name| R1
  W2 -->|matched by name| R2
  W3 -.->|"not in reader"| X["ignored"]
  D["Missing from writer"] -.->|"filled with default"| R3
```

## Trade-offs

| | Thrift / Protocol Buffers | Avro |
| --- | --- | --- |
| Field identity in data | Numeric tag per field | None; schema order, resolved by name |
| Size of the example record | 34 (Thrift compact), 33 (protobuf) bytes | 32 bytes |
| Adding a field | New tag; must be optional or have a default | Must have a default |
| Removing a field | Only optional fields; never reuse the tag | Only fields with a default |
| Renaming a field | Free (names are not in the data) | Via reader aliases; backward compatible only |
| Decoding needs | The tags in any compatible schema | The exact writer's schema (by version, file header or handshake) |
| Generated schemas | Awkward: tags assigned by hand | Natural: generate from table definitions |
| Code generation | Central | Optional; files are self-describing |

## In real systems

- Protocol Buffers' newer proto3 syntax has no `required` label at all (fields are optional, implicit, repeated or
  map), which sidesteps the "a required field can never be removed" trap described above.
- Kafka deployments often keep Avro or Protobuf schemas in a schema registry, which stores each version, prefixes
  messages with a schema ID, and rejects incompatible changes: the "database of schema versions" in practice.
- Avro and Parquet files are common formats for dumps and data lakes because they carry their schema with them.

## Pitfalls and misconceptions

- **Reusing a deleted field's tag number.** Old data with that tag will be misread as the new field.
- **Adding a required field** (or, in Avro, a field without a default). New code can no longer read old data.
- **"Renaming a protobuf field is dangerous."** Renaming is safe; changing the *tag* is what breaks data.
- **Decoding Avro with the wrong schema.** Without the writer's schema, the bytes are meaningless or silently wrong.
- **Widening a number type carelessly.** Old readers still truncate values to the old width.

## Interview angle

"How would you evolve the message format between services without coordinated deploys?" Pick a schema-based format
and state the rules: new fields optional with defaults, never reuse tags, remove only optional fields, check
compatibility in CI against a schema registry. Being able to contrast tags (Protobuf/Thrift) with writer/reader
schema resolution (Avro), and say when Avro's tagless design helps (generated schemas, data dumps), is a strong
signal.

## Check yourself

<details><summary>Why can you rename a field in Protocol Buffers but not change its tag?</summary>The encoded data contains only tags and types, never names. Renaming changes nothing in existing data; changing the tag would make every stored record decode into the wrong field.</details>

<details><summary>Why must a field added after the first deployment be optional or have a default?</summary>New code will read records written by old code that lack the field. If the field were required, or had no default in Avro, decoding those old records would fail, breaking backward compatibility.</details>

<details><summary>Avro data has no tags or types in it. How does a reader decode it, and how does it learn the writer's schema?</summary>It walks the writer's schema in order to interpret the bytes, then resolves that schema against its own by field name. The writer's schema comes from the file header (object container file), a version number looked up in a schema database, or a negotiation when a connection opens.</details>

## Read in the book

pp. 117–128 (Thrift and Protocol Buffers, Avro, The Merits of Schemas).
