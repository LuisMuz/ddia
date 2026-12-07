# Exercises

## Exercise 1: One record, five encodings

**Goal:** reproduce the chapter's byte counts and see where the bytes go.

**Steps:**

1. Take the record `{"userName": "Martin", "favoriteNumber": 1337, "interests": ["daydreaming", "hacking"]}`.
2. Encode it as compact JSON and with [[messagepack|MessagePack]] (`pip install msgpack`). Print the lengths and a
   hex dump; find the field names in the MessagePack bytes.
3. Write the `Person` schema for [[protocol-buffers|Protocol Buffers]], compile it with `protoc --python_out`, encode
   the record and dump the bytes. Find the [[field-tag|field tags]] and the two-byte
   [[variable-length-integer|varint]] for 1337.
4. Write the [[avro|Avro]] schema in JSON form and encode the record with `fastavro`'s `schemaless_writer`. Explain
   why there is nothing that marks a field or its type.
5. Encode the number 2⁵³ + 1 in JSON, parse it in Node.js (`JSON.parse`) and in Python, and compare.

**Hints:** `bytes.hex(" ")` prints readable hex. In protobuf, each field starts with a key byte equal to
`(tag << 3) | wire_type`. In Avro, strings are a zigzag varint length followed by UTF-8 bytes, and arrays are blocks
with a count.

<details><summary>Solution outline</summary>

- Expect about 81 bytes for JSON, 66 for MessagePack (field names included), 33 for Protocol Buffers and 32 for Avro.
- Protobuf key bytes `0x0a`, `0x10`, `0x1a` encode tags 1, 2 and 3 with their wire types; 1337 becomes `b9 0a`.
- Avro bytes are just values in schema order, so decoding them requires the [[writers-schema|writer's schema]].
- JavaScript prints 9007199254740992 for 2⁵³ + 1; Python keeps the exact integer.

</details>

## Exercise 2: Break and keep compatibility on purpose

**Goal:** practise [[schema-evolution|schema evolution]] rules by testing old and new code against each other's data.

**Steps:**

1. Using Protocol Buffers (proto2 syntax, so `required` exists), create `v1` of `Person` and save some encoded
   records.
2. Make `v2`: add `optional string nickname = 4`. Check that v1 code reads v2 data
   ([[forward-compatibility|forward]]) and v2 code reads v1 data ([[backward-compatibility|backward]]).
3. Make a bad `v3` that adds `required string email = 5` and see which direction breaks. Make another that reuses tag 2
   for a string and observe what v1 data decodes into.
4. Repeat steps 2–3 in Avro with `fastavro`: add a field with a default, then one without, and decode with
   different [[readers-schema|reader's schema]] and writer's schema pairs.
5. Write a check script that, given two Avro schemas, reports whether they are backward compatible, forward
   compatible, or both. Use it as a CI gate.

**Hints:** `fastavro`'s `schemaless_reader(buf, writer_schema, reader_schema)` performs resolution. For the
compatibility check, the simplest approach is to try decoding sample records both ways.

<details><summary>Solution outline</summary>

- The optional field works in both directions. Old code skips tag 4, and new code sees it unset in old data.
- A new required field breaks backward compatibility: v3 code rejects v1 records that lack it. Reusing tag 2 makes old
  integer data fail to parse or decode as garbage.
- In Avro, a field with a default works both ways; without a default, new readers cannot read old data.
- A registry-style check (Confluent's rules, for instance) automates exactly these tests.

</details>

## Exercise 3: Dataflow failure drill

**Goal:** see the dataflow pitfalls from section 4.3 happen, then fix them.

**Steps:**

1. Build two versions of a tiny profile service sharing one SQLite table that stores profiles as JSON. In v2, add a
   `nickname` field. In v1, load each profile into a dataclass without `nickname` and save it back after an edit.
2. Run both versions at the same time and show that v1 edits delete nicknames written by v2. Fix v1 so it preserves
   unknown fields.
3. Add a `POST /charge` endpoint that appends a row to a `charges` table. Write a client that times out after 50 ms
   and retries, while the server sleeps 100 ms. Count the duplicate charges.
4. Make the endpoint [[idempotence|idempotent]] with an `Idempotency-Key` header stored under a unique constraint, and
   rerun the client.
5. Replace the direct call with a queue (a table or Redis list) that a worker consumes, and note what the client
   can and cannot know about the outcome.

**Hints:** keep unknown fields by merging the stored JSON with your changes rather than rebuilding the record from
the dataclass. For the key, `INSERT … ON CONFLICT DO NOTHING` and then return the stored result.

<details><summary>Solution outline</summary>

- Rebuilding the record from v1's model drops `nickname`; merging over the original record keeps it.
- Every timed-out request still ran on the server, so each retry adds a duplicate charge. With an idempotency key,
  retries return the first result.
- With a queue the call is one-way: the client knows the message was accepted, not when or whether it was processed,
  unless a reply channel is added.

</details>
