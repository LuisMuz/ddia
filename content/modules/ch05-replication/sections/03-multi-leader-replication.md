## Big idea

[[multi-leader-replication|Multi-leader replication]] lets more than one node accept writes, each acting as a follower
of the others. It suits several datacenters, offline-capable clients and collaborative editing, but the same record
can be changed in two places at once, so [[write-conflict|write conflicts]] are inevitable. They must be avoided or
resolved so that every replica converges on the same value, and changes must flow along a
[[replication-topology|replication topology]] that copes with failures and reordering.

## Explanation

**Why more than one leader?** With a single leader, every write must reach that one node; if you cannot connect to it,
you cannot write. (In a partitioned database each partition has one leader, possibly on different nodes.) Letting
several nodes accept writes is multi-leader replication (also master–master or active/active): each leader forwards
its changes to all others. Inside one datacenter the extra complexity rarely pays off, but three situations justify it.

**Use case 1: multiple datacenters.** Put a leader in each datacenter, with ordinary leader–follower replication
inside each and leader-to-leader replication between them.

- *Performance:* with one leader, every write crosses the internet to the leader's datacenter, adding latency and
  defeating the point of several datacenters. With a leader per datacenter, writes complete locally and replicate
  asynchronously, hiding inter-datacenter delay from users.
- *Datacenter outages:* single-leader needs a failover to another datacenter; multi-leader keeps each datacenter
  running independently and catches up when the failed one returns.
- *Network problems:* links between datacenters (usually the public internet) are less reliable than local networks.
  Single-leader setups are sensitive to them because writes cross that link synchronously; asynchronous multi-leader
  setups ride out interruptions.

Some databases support this natively; others use external tools (Tungsten Replicator for MySQL, BDR for PostgreSQL,
GoldenGate for Oracle). The big downside is conflicts. Because multi-leader support is often retrofitted,
auto-increment keys, triggers and integrity constraints can misbehave, so it is often considered dangerous territory to
avoid if possible.

**Use case 2: clients that work offline.** A calendar on your phone, laptop and tablet must let you read and add
meetings without a connection, then sync later. Each device's local database is a leader, and syncing is asynchronous
multi-leader replication with lag of hours or days. Architecturally it is multi-datacenter replication taken to the
extreme: every device is a "datacenter" on a terrible network. The long history of broken calendar sync shows how hard
it is. CouchDB was designed for this mode.

**Use case 3: collaborative editing.** In Etherpad or Google Docs, each user's edits apply instantly to their local
copy (the document in the browser) and replicate asynchronously to the server and other editors. Locking the document
while one person edits avoids conflicts but equals single-leader replication with transactions. Small units of change
(a keystroke) without locks allow real simultaneous editing, with all the challenges of multi-leader replication,
including conflict resolution.

**Write conflicts.** Two users edit the same wiki page title at the same time, one from A to B, the other from A to C.
Each change succeeds on its local leader; the conflict appears only when the changes replicate. A single-leader
database would block or abort the second writer so the user could retry. Multi-leader systems detect conflicts
*asynchronously*, possibly too late to ask the user. Making detection synchronous (waiting for all replicas) would throw
away multi-leader's main benefit, so you might as well use a single leader.

**Conflict avoidance.** The simplest strategy is to route all writes for a given record through the same leader, for
example each user's requests to their "home" datacenter, so from that user's point of view it is single-leader.
Because many multi-leader implementations handle conflicts badly, this is often recommended. It breaks down when the
home leader must change, such as after a datacenter failure or when a user moves.

**Converging to one value.** A single leader applies writes in sequence, so the last write wins naturally. With several
leaders there is no defined order: leader 1 saw B then C, leader 2 saw C then B. Applying writes in arrival order would
leave the replicas disagreeing forever, which is unacceptable. Resolution must be *convergent*: all replicas end with
the same value once every change has propagated. Options:

- Give each write a unique ID (timestamp, random number, UUID, hash), keep the highest and discard the rest. With
  timestamps this is [[last-write-wins|last write wins]] (LWW), popular but dangerously prone to data loss (section
  5.5).
- Give each replica an ID and let the higher-numbered replica's writes always win. This also loses data.
- Merge the values, for example sort and concatenate them into "B/C".
- Record the conflict in a data structure that keeps everything, and let application code resolve it later, perhaps by
  asking the user.

**Custom [[conflict-resolution|conflict resolution]].** Most tools let you write application code to resolve
conflicts, run at one of two moments:

- **On write:** when the replication log reveals a conflict, a handler runs (Bucardo accepts a Perl snippet). It runs
  in the background, must be quick, and cannot ask the user.
- **On read:** all conflicting versions are stored and returned on the next read; the application resolves them,
  automatically or by asking the user, and writes the result back. CouchDB works this way.

Resolution usually applies per row or document, not per transaction, so each write of a multi-write transaction is
resolved separately.

**Automatic conflict resolution.** Handwritten rules get complicated and buggy. Amazon's shopping cart once preserved
items added but not items removed, so deleted items reappeared. Research directions:

- [[crdt|Conflict-free replicated datatypes]] (CRDTs): sets, maps, ordered lists, counters and more that several users
  can edit concurrently and that resolve conflicts sensibly by themselves (some in Riak 2.0).
- *Mergeable persistent data structures:* track history explicitly like Git and use three-way merges (CRDTs use
  two-way merges).
- [[operational-transformation|Operational transformation]]: the algorithm behind Etherpad and Google Docs, designed
  for concurrent edits to an ordered list such as the characters of a document.

In 2017 these were young in databases, but promised to make multi-leader sync much simpler.

**What counts as a conflict?** Two different values for the same field is obvious. Subtler: a meeting-room booking
system must never double-book a room, yet two bookings made on two different leaders can both pass the availability
check. There is no ready-made answer; Chapters 7 and 12 return to it.

**Replication topologies.** A [[replication-topology|replication topology]] is the set of paths writes take between
leaders. With two leaders there is only one; with more:

- **All-to-all:** every leader sends to every other.
- **Circular:** each node receives from one node and forwards (with its own writes) to the next. MySQL supported only
  this by default.
- **Star (or tree):** a root forwards writes to all others. (Not to be confused with a star schema.)

In circular and star topologies, writes hop through several nodes, so each node forwards changes. To avoid infinite
loops, each write is tagged with the IDs of the nodes it has passed through, and a node ignores changes already tagged
with its own ID. If one node fails, it can cut off replication between others until someone reconfigures the
topology, usually by hand. Denser topologies such as all-to-all tolerate failures better, but messages can overtake
each other on faster links. Client A inserts a row on leader 1 and client B updates it on leader 3, yet leader 2
receives the update first, for a row it does not have yet. This is a causality problem like consistent prefix reads.
Timestamps cannot fix it, because clocks are not reliably in sync (Chapter 8); *version vectors* can (section 5.5).
Conflict detection is poorly implemented in many systems: in 2017 PostgreSQL BDR did not provide causal ordering, and
Tungsten Replicator for MySQL did not even try to detect conflicts. Read the documentation and test that the
guarantees are real.

## Diagram

Multi-leader replication across two datacenters, each with local followers.

```mermaid
flowchart LR
  subgraph DC1["Datacenter 1"]
    L1[Leader 1] --> F1[Followers]
  end
  subgraph DC2["Datacenter 2"]
    L2[Leader 2] --> F2[Followers]
  end
  C1[Clients near DC1] -->|writes| L1
  C2[Clients near DC2] -->|writes| L2
  L1 <-->|"async replication + conflict resolution"| L2
```

## Trade-offs

| | Single leader across datacenters | Multi-leader, one per datacenter |
| --- | --- | --- |
| Write latency | Every write crosses to the leader's datacenter | Writes complete locally |
| Datacenter outage | Failover to another datacenter | Each keeps running; catches up later |
| Inter-datacenter network trouble | Writes affected | Writes continue; replication resumes |
| Conflicts | None (writes are ordered) | Must be avoided or resolved; LWW loses data |
| Interaction with auto-increment, triggers, constraints | Normal | Often surprising; "dangerous territory" |

| Topology | Strength | Weakness |
| --- | --- | --- |
| Circular | Simple; few links | One failed node breaks the ring |
| Star / tree | Simple routing | Root is a single point of failure |
| All-to-all | Many paths; fault tolerant | Messages can arrive out of causal order |

## In real systems

- Local-first and collaborative apps use CRDT libraries such as Automerge and Yjs to sync edits made offline or
  concurrently without a central lock.
- Multi-region databases often prefer conflict avoidance by giving each record a home region, falling back to LWW
  only for data where losing a concurrent write is acceptable.
- CouchDB and PouchDB still expose conflicting revisions to the application on read, the "on read" resolution model.

## Pitfalls and misconceptions

- **"Multi-leader is just more availability for free."** It brings conflicts and odd interactions with auto-increment
  keys, triggers and constraints.
- **Last write wins as a default.** Concurrent writes are silently discarded; clocks make the "last" one arbitrary.
- **Thinking conflicts are only same-field updates.** Double-booking a room on two leaders is a conflict too.
- **Assuming the topology delivers writes in order.** In all-to-all setups an update can arrive before its insert.
- **Trusting the documentation alone.** Many tools detect conflicts poorly; test the guarantees yourself.

## Interview angle

For a multi-region design, compare single leader (simple, consistent, slow cross-region writes) with leader per
region (fast local writes, conflicts). Show you know the resolution options (avoidance via home region, LWW and its
data loss, merging, CRDTs, resolving on read) and name an offline-sync or collaborative example where multi-leader is
inherent.

## Check yourself

<details><summary>Why rarely use multi-leader replication inside a single datacenter?</summary>Its benefits are local writes despite slow or unreliable links between datacenters and tolerance of datacenter outages. Within one datacenter those benefits are small, while write conflicts and surprising interactions with database features remain.</details>

<details><summary>What does "convergent" conflict resolution mean, and name two ways to achieve it.</summary>All replicas must reach the same final value once all changes have replicated. Options: highest write ID wins (last write wins with timestamps), higher replica ID wins, merging values, or recording the conflict for application code or the user to resolve.</details>

<details><summary>Why can an all-to-all topology deliver an update before the insert it depends on?</summary>Some network links are faster than others, so the update from one leader can overtake the insert from another on its way to a third leader. Timestamps cannot reorder them reliably because clocks are not synchronised; version vectors are needed.</details>

## Read in the book

pp. 168–177 (Multi-Leader Replication: Use Cases, Handling Write Conflicts, Multi-Leader Replication Topologies).
