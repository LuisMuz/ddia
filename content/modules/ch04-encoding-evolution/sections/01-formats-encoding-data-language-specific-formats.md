## Big idea

Code and data change constantly, and during a [[rolling-upgrade|rolling upgrade]] old and new versions run side by
side. So every data format must stay readable in both directions: [[backward-compatibility|backward compatible]]
(new code reads old data) and [[forward-compatibility|forward compatible]] (old code reads new data). The first
choice is how to [[encoding|encode]] data into bytes. Language-specific formats are a trap, and JSON, XML and CSV are
popular but imprecise.

## Explanation

**Change is constant.** Applications evolve: features arrive, requirements become clearer, the business shifts
([[evolvability|evolvability]] from Chapter 1). Most feature changes also change the data stored: a new field, a new
record type, a new way to present existing data. [[data-model|Data models]] cope differently. A [[relational-model|relational database]] has exactly one
schema in force at any time, changed through migrations (`ALTER TABLE`). A [[schema-on-read|schema-on-read]]
database enforces none, so it can hold a mix of old and new formats written at different times.

**Old and new code coexist.** A data change usually needs a code change, but code cannot change everywhere at
once:

- On servers you roll out gradually, a few nodes at a time, checking that each batch runs well. This avoids
  downtime and encourages frequent releases.
- On clients you depend on the user, who may not install the update for a long time.

So old and new code, and old and new data, can all exist at the same time. Both directions of compatibility are
needed:

- **[[backward-compatibility|Backward compatibility]]:** newer code reads data written by older code. This is
  usually easy, because when you write the new code you know the old format and can handle it explicitly.
- **[[forward-compatibility|Forward compatibility]]:** older code reads data written by newer code. This is harder,
  because the old code must tolerate additions it has never seen, typically by ignoring them.

**Two representations of data.** In memory, programs use objects, structs, lists, hash tables and trees, built with
pointers for the CPU's convenience. To write to a file or send over a network, data must become a self-contained
sequence of bytes, since a pointer means nothing to another process (rare exceptions include some memory-mapped
files and engines that work directly on compressed data). Translating memory to bytes is
[[encoding|encoding]] (also called serialization or marshalling); the reverse is decoding (parsing,
deserialization, unmarshalling). The book says "encoding" because "serialization" also means something entirely
different in transactions (Chapter 7). Encoding has nothing to do with encryption.

**Language-specific formats.** Java's `java.io.Serializable`, Ruby's `Marshal`, Python's `pickle` and libraries such
as Kryo save and restore objects with almost no code. But:

- **Lock-in.** The bytes are tied to one language, so reading them elsewhere is hard. You commit to that language
  for a long time and make it hard to integrate with other organisations' systems.
- **Security.** To restore objects, the decoder must be able to instantiate arbitrary classes. If an attacker can
  feed it bytes, they can often make it build objects that run arbitrary code.
- **Versioning is an afterthought.** Forward and backward compatibility are often neglected.
- **Efficiency is an afterthought.** Java's built-in serialization is notorious for slow, bloated output.

Use them only for very short-lived purposes.

**JSON, XML and CSV.** These standard textual formats are readable by many languages and somewhat by humans. XML is
criticised as verbose and complicated; JSON won through browser support and relative simplicity; CSV is popular but
less powerful. Beyond arguments over syntax, they have subtler problems:

- **Numbers are ambiguous.** XML and CSV cannot tell a number from a string of digits without an external schema.
  JSON separates strings from numbers but not integers from floats, and specifies no precision. Integers above 2⁵³
  cannot be represented exactly in an IEEE 754 double, so JavaScript corrupts them. Twitter's 64-bit tweet IDs
  were therefore sent twice in its API, as a number and as a decimal string.
- **No binary strings.** Bytes must be smuggled in as Base64 text: hacky, and 33% larger, with a schema needed to
  say which fields are Base64.
- **Schemas are optional and complex.** XML Schema is fairly common, but many JSON tools ignore JSON Schema, so
  applications end up hard-coding how to interpret numbers and binary data.
- **CSV has no schema at all,** so the application defines what each row and column means and handles added columns
  by hand. Its escaping (commas or newlines inside values) is formally specified, but not every parser follows it.

They remain good enough for many purposes, especially for data interchange between organisations, where agreeing on
any format at all matters more than its beauty or efficiency.

**Binary encodings of JSON and XML.** Inside one organisation you can pick something more compact or faster to
parse, which matters once data reaches terabytes. That led to many binary JSON formats ([[messagepack|MessagePack]],
BSON, BJSON, UBJSON, BISON, Smile) and binary XML formats (WBXML, Fast Infoset), each used in niches. Some add data
types (integers vs floats, binary strings), but they keep the JSON or XML data model. Since they have no schema, they
must include every field name in the encoded data.

Take the record `{"userName": "Martin", "favoriteNumber": 1337, "interests": ["daydreaming", "hacking"]}`. In
MessagePack, the first byte `0x83` says "object with 3 fields" (top bits = object type, bottom bits = count); `0xa8`
says "string of 8 bytes"; then come the 8 bytes of `userName`, with no end marker or escaping needed; then `0xa6` and
the six bytes of `Martin`, and so on. The result is 66 bytes against 81 for compact textual JSON: a small saving,
perhaps not worth losing readability. Schema-based formats (section 4.2) get the same record down to 32 bytes.

## Diagram

Where compatibility matters during a rolling upgrade: old and new code share the same data.

```mermaid
flowchart LR
  OLD[Old code, version 1] -->|writes v1 records| DB[(Shared data)]
  NEW[New code, version 2] -->|writes v2 records| DB
  DB -->|"v1 data: backward compatibility"| NEW
  DB -->|"v2 data: forward compatibility"| OLD
```

## Trade-offs

| Format | Strengths | Weaknesses |
| --- | --- | --- |
| Language-specific (pickle, Java serialization) | Almost no code to save objects | Language lock-in; remote code execution risk; weak versioning; often slow and bulky |
| JSON | Universal, readable, simple, native to browsers | No integer/float distinction; no binary strings; schemas rarely used |
| XML | Mature schema support | Verbose and complicated; numbers vs strings ambiguous without a schema |
| CSV | Simple, everywhere | No schema; vague escaping; columns changed by hand |
| Binary JSON (MessagePack, BSON…) | More types; somewhat smaller and faster | Still carries field names; little saving; not human-readable |

## In real systems

- Python's documentation warns never to unpickle data from an untrusted source, and Java deserialization flaws in
  widely used libraries have led to real remote-code-execution attacks.
- APIs that return 64-bit IDs (Twitter's `id_str` is the classic case) still send them as strings for JavaScript
  clients.
- BSON is MongoDB's storage and wire format; MessagePack appears in caches and RPC systems that want JSON-like data in
  fewer bytes.

## Pitfalls and misconceptions

- **"Backward and forward compatibility are the same thing."** Backward: new code reads old data. Forward: old code
  reads new data.
- **Decoding untrusted bytes with `pickle` or Java serialization.** It can hand an attacker code execution.
- **Large integers in JSON.** Values above 2⁵³ silently lose precision in JavaScript and other float-based parsers.
- **"Encoding means encryption."** It only means turning data into bytes.
- **"Binary JSON saves a lot."** Without a schema, field names are still in every record; the saving is small.

## Interview angle

When an interviewer asks how you would deploy a schema change without downtime, start with the two compatibility
directions and why a rolling upgrade needs both. When asked to choose a format for an internal service, explain why
not language-native serialization (security, lock-in) and when JSON is fine (interchange, debugging) versus when a
schema-based binary format pays off (high volume, long-lived data).

## Check yourself

<details><summary>Define backward and forward compatibility, and say which is harder.</summary>Backward: newer code can read data written by older code. Forward: older code can read data written by newer code. Forward is harder, because old code must cope with additions it knows nothing about, usually by ignoring them.</details>

<details><summary>Give two reasons not to store data with Python's pickle or Java's built-in serialization.</summary>Any two of: it ties the data to one language; decoding can instantiate arbitrary classes, so untrusted input can lead to remote code execution; versioning is neglected; Java's version in particular is slow and bulky.</details>

<details><summary>Why can large integers in JSON be a problem?</summary>JSON does not distinguish integers from floating-point numbers, and parsers such as JavaScript's use IEEE 754 doubles, which cannot represent integers above 2⁵³ exactly. Such IDs become wrong unless sent as strings.</details>

## Read in the book

pp. 111–117 (chapter opening, Formats for Encoding Data, Language-Specific Formats, JSON, XML, and Binary Variants).
