## Big idea

A node cannot know anything for sure about other nodes; it only has the messages it did or did not receive. So it
cannot trust even its own judgement: decisions such as "is that node dead?" or "who is the leader?" are made by a
[[quorum|quorum]], and a node voted out must step down. Because a demoted node may still believe it holds a lock, the
resource must check a [[fencing-token|fencing token]]. Nodes are assumed honest; tolerating nodes that lie is
[[byzantine-fault|Byzantine]] fault tolerance, rarely worth it inside a datacentre. To reason about correctness, we
state a [[system-model|system model]] and separate [[safety-property|safety]] (never violated) from
[[liveness-property|liveness]] (eventually satisfied).

## Explanation

**Knowing from messages alone.** Distributed systems have no shared memory, only message passing over an unreliable
network with variable delays, plus partial failures, unreliable clocks and pauses. A node learns another node's state
only by exchanging messages, and if there is no response it cannot tell a network problem from a node problem. That
sounds philosophical (what can we know, and how sure can we be?), but there is a practical answer: state the
assumptions about behaviour as a *system model*, design the system to meet them, and prove algorithms correct within
that model. Reliable behaviour is possible even when the model guarantees little, though it is not straightforward.

**The truth is defined by the majority.** Three unsettling scenarios:

- A node can receive every message but its outgoing messages are dropped (an asymmetric fault). It works perfectly,
  yet the others time out and declare it dead while it protests unheard.
- It may notice its messages are not acknowledged and realise the network is faulty, but it still cannot stop the
  others from declaring it dead.
- A node is frozen by a minute-long stop-the-world GC pause. The others declare it dead; then it resumes as if nothing
  happened, unaware that a minute passed.

The moral: a node cannot trust its own view of the situation, and a system cannot rely on any single node, which may
fail and leave it stuck. Many algorithms therefore decide by a [[quorum|quorum]], a vote among nodes, including the
decision that a node is dead: if a quorum says a node is dead, it is dead, even if it feels alive, and it must step
down. Usually the quorum is an absolute majority. With three nodes one failure is tolerated, with five two, and it is
safe because there can be only one majority at a time, so two majorities cannot make conflicting decisions (more in
Chapter 9).

**The leader and the lock.** Systems often need exactly one of something: one leader per partition (to avoid
[[split-brain|split brain]]), one holder of a lock on a resource, one user per username. A node that believes it is
"the chosen one" may be wrong: after a network interruption or a GC pause the others may have demoted it and elected
someone else. If it keeps acting in its self-appointed role and others believe it, the system misbehaves. HBase once
had exactly such a bug: a storage service lets only one client write a file at a time by requiring a lease from a lock
service. Client 1 gets the lease, pauses for a GC, and the lease expires; client 2 gets the lease and writes; client 1
wakes, believes it still holds the lease and writes too, corrupting the file. This is the process-pause problem from
section 8.4.

**[[fencing-token|Fencing tokens]].** Make sure a node under a false belief cannot disrupt the system. Every time the
lock service grants a lock or lease, it also returns a *fencing token*, a number that increases with every grant. Every
write to the storage service must include the current token. In the example, client 1 gets token 33 and pauses;
client 2 gets 34 and writes; when client 1 returns with 33, storage has already processed 34 and rejects 33. With
[[coordination-service|ZooKeeper]] as the lock service, the transaction ID `zxid` or the node version `cversion` can serve as the token, since
both increase monotonically.

- The *resource* must check tokens and reject older ones; clients checking their own lock status is not enough.
- Resources without built-in support can sometimes be adapted, for example by putting the token in a file name.
- Server-side checking is a good thing: a service should not assume its clients behave well, since they are often run
  by people with different priorities, so services should protect themselves from accidentally abusive clients.

**[[byzantine-fault|Byzantine faults]].** Fencing stops a node that is wrong by accident, but a node that wanted to
subvert the system could simply send a fake token. The book assumes nodes are *unreliable but honest*: they may be
slow, silent or outdated, but if they respond they follow the protocol to the best of their knowledge. If nodes may
"lie", sending arbitrary or corrupted responses (claiming to have received a message they never got), that is a
Byzantine fault, and reaching consensus despite it is the *Byzantine Generals Problem*. It generalises the *Two
Generals Problem*, where two generals coordinate a battle plan through messengers who may be delayed or lost; in the
Byzantine version some of *n* generals are unknown traitors sending false messages. (The name comes from "Byzantine"
meaning excessively complicated or devious, not from any historical evidence about Byzantium's generals.)

A system is *Byzantine fault-tolerant* if it keeps operating correctly despite nodes that disobey the protocol or
attackers interfering with the network. That matters in specific settings:

- *Aerospace:* radiation can corrupt memory or registers, making a node respond unpredictably, and failure is
  catastrophic, so flight control systems must tolerate Byzantine faults.
- *Several mutually distrusting organisations:* participants may cheat, so messages cannot be trusted. Peer-to-peer
  networks like Bitcoin and other blockchains get untrusting parties to agree whether a transaction happened without
  a central authority.

In a datacentre run by one organisation, with low radiation, you can usually assume no Byzantine faults: the protocols
are complicated, embedded systems rely on hardware support, and the cost is impractical for most server-side data
systems.

- Web apps must still expect arbitrary, malicious *clients* (browsers), hence input validation, sanitisation and
  output escaping against SQL injection and cross-site scripting. Rather than a Byzantine protocol, the server is
  simply the authority on what client behaviour is allowed.
- A software bug could count as a Byzantine fault, but if every node runs the same software, a Byzantine algorithm
  cannot help. Most need a supermajority of more than two-thirds correct nodes (of four, at most one faulty), so you
  would need four independent implementations and hope the bug appears in only one.
- Likewise, an attacker who compromises one node can usually compromise all of them, since they run the same software.
  Authentication, access control, encryption and firewalls remain the main protection.

**Weak forms of lying.** Without full Byzantine tolerance, cheap safeguards against invalid messages from hardware
faults, bugs and misconfiguration still pay off:

- Corrupted packets usually fail TCP and UDP checksums but occasionally slip through; application-level checksums are
  simple protection.
- Public applications must sanitise user input (range checks, size limits against memory-exhaustion denial of
  service); internal services can be less strict but should still sanity-check values, for example when parsing.
- NTP clients configured with several servers estimate each server's error, check that a majority agree, and exclude
  outliers, so one misconfigured server is detected.

**[[system-model|System models]].** Algorithms such as consensus (Chapter 9) must tolerate these faults without
depending on particular hardware, so the faults we expect are formalised as a system model, an abstraction of what an
algorithm may assume. For timing, three models are common:

- *Synchronous:* network delay, process pauses and clock error are bounded (not zero, but never above a known limit).
  Unrealistic for most practical systems, since unbounded delays and pauses do happen.
- *[[partial-synchrony|Partially synchronous]]:* the system behaves synchronously most of the time but sometimes
  exceeds the bounds arbitrarily. A realistic model for many systems.
- *Asynchronous:* no timing assumptions at all, not even a clock, so no timeouts. Some algorithms work here, but it is
  very restrictive.

For node failures, three models are common:

- *Crash-stop:* a node fails only by crashing, and never comes back.
- *[[crash-recovery|Crash-recovery]]:* a node may crash and perhaps respond again later; stable storage (disk)
  survives crashes, in-memory state is lost.
- *Byzantine (arbitrary):* nodes may do anything, including deceiving others.

For real systems, the partially synchronous model with crash-recovery faults is usually the most useful.

**Correctness, safety and liveness.** An algorithm's correctness is described by properties, just as a sorted list is
defined by every element being smaller than the one to its right. For a fencing-token generator:

- *Uniqueness:* no two requests get the same token.
- *Monotonic sequence:* if request *x* completed before request *y* began, *x*'s token is lower than *y*'s.
- *Availability:* a node that requests a token and does not crash eventually gets one.

An algorithm is correct in a system model if it always satisfies its properties in every situation the model allows.
But if all nodes crash, nothing can make progress, which is why properties come in two kinds. Uniqueness and monotonic
sequence are [[safety-property|safety]] properties; availability is a [[liveness-property|liveness]] property. A
giveaway is the word "eventually" (and yes, [[eventual-consistency|eventual consistency]] is a liveness property). Informally, safety means
"nothing bad happens" and liveness "something good eventually happens", but the precise definitions are better:

- A violated safety property can be pinned to a point in time (the operation that returned a duplicate token), and the
  damage cannot be undone.
- A liveness property may not hold now (a request without a response yet), but can still be satisfied later.

Distributed algorithms usually require safety always, in every situation of the model, even if all nodes crash or the
whole network fails, while liveness may come with caveats: a response is required only if a majority of nodes are up
and the network eventually recovers. The partially synchronous model indeed requires that any period of trouble is
finite and the system eventually returns to synchrony.

**Models vs reality.** Models simplify, and reality bites back. Crash-recovery algorithms assume stable storage
survives crashes, but disks get corrupted or wiped, and a firmware bug once left servers unable to recognise their
drives after reboot. Quorum algorithms rely on nodes remembering what they stored; a node with amnesia breaks the quorum
condition. A model where storage *mostly* survives would be harder to reason about. Implementations may still need code
for the "impossible" case, even if it only prints an error and exits for a human to clean up (arguably the difference
between computer science and software engineering). Abstract models are still invaluable: they reduce real complexity
to a manageable set of faults, and proving properties in a model can expose bugs that would otherwise hide for years
until an unusual circumstance defeats your assumptions. Theoretical analysis and empirical testing are equally
important.

**Chapter summary.** Packets may be lost or delayed, and so may replies, so without a reply you know nothing. Clocks
may be far out of sync or jump, and you rarely know their error interval. A process may pause at any time, be declared
dead and come back unaware. Such [[partial-failure|partial failures]] define distributed systems, and software must
tolerate them so the whole keeps working when parts break.

- Detecting faults is hard: most systems rely on timeouts, which cannot tell network from node failures, and variable
  delay causes false suspicion. A *limping* node (a gigabit interface that drops to 1 kb/s because of a driver bug)
  can be worse than a dead one.
- Tolerating faults is hard too: there is no shared state, nodes cannot even agree on the time, and information flows
  only over the unreliable network, so major decisions need a quorum rather than one node.
- If a single machine can do the job, it is generally worth avoiding distributed systems; but fault tolerance and low
  latency (data near users) cannot be achieved with one node.
- Unreliable networks, clocks and processes are not laws of nature: hard real-time and bounded network delay are
  possible, but costly and less efficient, so most non-safety-critical systems choose cheap and unreliable.
- Unlike supercomputers, distributed systems can run indefinitely at the service level, handling faults and
  maintenance node by node.

## Diagram

Fencing tokens: the storage service rejects a write from a client whose lease expired during a pause.

```mermaid
sequenceDiagram
  participant C1 as Client 1
  participant LS as Lock service
  participant C2 as Client 2
  participant S as Storage
  C1->>LS: acquire lease
  LS-->>C1: ok, token 33
  Note over C1: long GC pause, lease expires
  C2->>LS: acquire lease
  LS-->>C2: ok, token 34
  C2->>S: write (token 34)
  S-->>C2: ok, highest token now 34
  Note over C1: resumes, still believes it holds the lease
  C1->>S: write (token 33)
  S-->>C1: rejected: token 33 is older than 34
```

## Trade-offs

| Fault model | Assumes | Typical use |
| --- | --- | --- |
| Crash-stop | Failed nodes never return | Simplest proofs; rarely realistic |
| Crash-recovery | Nodes return; disk survives, memory lost | Most datacentre systems |
| Byzantine | Nodes may lie or be malicious | Aerospace, blockchains, mutually distrusting parties; needs > 2/3 correct |

| Timing model | Assumes | Realism |
| --- | --- | --- |
| Synchronous | Known bounds on delay, pauses, clock error | Unrealistic for most systems |
| Partially synchronous | Bounds hold most of the time, sometimes broken | Realistic; the usual choice |
| Asynchronous | No timing assumptions, no clocks | Very restrictive |

## In real systems

- etcd, ZooKeeper and Consul all expose a monotonically increasing revision or transaction ID that can be used as a
  fencing token, and Raft-based systems decide leadership by majority vote.
- Martin Kleppmann's analysis of Redlock argues that a Redis-based lock without fencing tokens is unsafe under process
  pauses and clock jumps, the exact scenario of this section.
- Byzantine fault tolerant consensus (PBFT and its descendants) appears in permissioned blockchains, where a minority
  of participants may be malicious.

## Pitfalls and misconceptions

- **Trusting a node's own belief that it is leader.** Only a quorum decides; a demoted node may not know yet.
- **Checking lock status only on the client.** The resource must reject stale fencing tokens.
- **"Byzantine fault tolerance will protect us from bugs and attackers."** Identical software fails identically, and
  one compromised node usually means all of them.
- **Weakening safety to get liveness.** Safety must hold in every situation; liveness may come with caveats.
- **Believing the system model is reality.** Disks lose data and "impossible" cases still need handling.

## Interview angle

A classic: "implement a distributed lock". Show the pause problem (a lease expires while the holder is paused), fix it
with fencing tokens checked by the resource, and note that leadership must be decided by a majority. Be ready to
define safety vs liveness with examples, name the system models (partial synchrony plus crash-recovery is the
realistic one) and explain when Byzantine tolerance is worth it.

## Check yourself

<details><summary>Why must the storage service, not the client, check fencing tokens?</summary>A paused client may wrongly believe its lease is still valid and cannot know otherwise. Only the resource sees every write, so it can remember the highest token processed and reject any write carrying an older one.</details>

<details><summary>Why is a majority quorum safe for deciding that a node is dead?</summary>There can be only one majority at a time, so two groups cannot reach conflicting decisions. The node that was declared dead must abide by the decision and step down, even if it feels alive.</details>

<details><summary>Is "every request eventually receives a response" a safety or a liveness property, and why?</summary>Liveness: it contains "eventually", and at any moment it may not yet hold while still being satisfiable in the future. A safety property, once violated at a specific point in time, cannot be undone.</details>

## Read in the book

pp. 300–311 (Knowledge, Truth, and Lies; The Truth Is Defined by the Majority; Byzantine Faults; System Model and
Reality; and the chapter summary).
