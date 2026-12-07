## Big idea

Shared-nothing machines talk only over an [[asynchronous-network|asynchronous packet network]], which promises nothing
about whether or when a message arrives. If no response comes, you cannot tell whether the request was lost, the node
is down or the reply was lost, so the only tool is a [[timeout|timeout]], and choosing one is a trade-off between
slow detection and false alarms. Delays are unbounded because of [[network-congestion|queueing]]. Networks could be
[[synchronous-network|synchronous]] with bounded delay, as telephone circuits are, but packet switching wins on cost
for bursty traffic, so delays must be measured, not assumed.

## Explanation

**Asynchronous packet networks.** The book focuses on [[shared-nothing-architecture|shared-nothing]] systems: each
machine has its own memory and disk and communicates only via the network. That design dominates because it needs no
special hardware, uses commodity cloud services and gains reliability through redundancy across datacentres. The
internet and most datacentre networks (often Ethernet) are asynchronous: a node can send a packet, but there is no
guarantee when, or whether, it arrives. When you send a request and expect a response:

1. the request may be lost (an unplugged cable);
2. it may be queued and delivered later (an overloaded network or recipient);
3. the remote node may have failed (crashed or powered off);
4. the remote node may have paused (a long garbage collection) and will respond later;
5. the remote node may have processed the request, but the response was lost (a misconfigured switch);
6. the response may be delayed (an overloaded network or sender).

These cases are indistinguishable: all you know is that no response has arrived. The usual answer is a
[[timeout|timeout]], giving up after a while, but even then you do not know whether the request was processed, and a
queued request may still be delivered after you gave up.

**Network faults in practice.** Decades of networking have not made networks reliable. One study of a medium-sized
datacentre found about 12 network faults a month, half disconnecting one machine and half a whole rack. Another found
that redundant gear helps less than hoped, because human error (misconfigured switches) is a major cause. Public clouds
such as EC2 are known for frequent transient glitches; well-run private networks are stabler, but nobody is immune: a
switch software upgrade can delay packets for over a minute while the topology reconfigures, sharks have bitten
undersea cables, and an interface once dropped all inbound packets while sending outbound fine (a link working in one
direction says nothing about the other). When part of the network is cut off, that is a
[[network-partition|network partition]] or netsplit; the book says *network fault* to avoid confusion with data
partitions.

- Faults can happen, so software must handle them; untested handling can deadlock a cluster permanently or even delete
  all its data.
- *Handling* need not mean *tolerating*: on a reliable network, showing users an error during problems is valid, as
  long as you know how the system reacts and that it recovers.
- Deliberately triggering network faults in testing, as Chaos Monkey does, is worthwhile.

**Detecting faults.** Load balancers must stop sending to dead nodes, and single-leader databases must promote a
follower when the leader dies. Sometimes you get explicit feedback:

- If the machine is reachable but no process listens on the port, the OS refuses the connection (RST or FIN), though if
  the process crashed mid-request you do not know how much it processed.
- If the process crashed but the OS is alive, a script can tell other nodes so they take over without waiting for a
  timeout (HBase does this).
- With access to datacentre switches' management interfaces you can detect link failures at the hardware level (not
  over the internet, in shared datacentres, or when the management network is down).
- A router sure an address is unreachable may send ICMP Destination Unreachable, but it has no magic knowledge either.

Useful, but not dependable. Even a TCP acknowledgement does not mean the application handled the request; only a
positive application-level response proves success. In general assume no response at all: retry a few times, wait for
a timeout, and declare the node dead if nothing arrives.

**Timeouts and unbounded delays.** How long should the timeout be?

- *Long:* a long wait before a dead node is declared dead, while users wait or see errors.
- *Short:* faster detection, but a node that is only temporarily slow may be declared dead. If it is mid-action
  (sending an email) and another node takes over, the action may happen twice.
- *Load:* declaring a node dead moves its work to others. If it was only slow because of overload, the extra load can
  cascade into a [[cascading-failure|cascading failure]], in the extreme with every node declaring the others dead.

If the network guaranteed delivery within *d* (or loss) and nodes always handled requests within *r*, a timeout of
2*d* + *r* would be exact. Real asynchronous networks have *unbounded delays*, and most servers cannot bound their
processing time. For failure detection it is not enough to be fast most of the time: with a low timeout, one transient
spike in round-trip time throws the system off balance.

**Congestion and queueing.** As with road traffic, delay variability mostly comes from
[[network-congestion|queueing]]:

- Several senders to one destination fill the switch's queue for that link; a full queue drops packets, which must be
  resent even though the network works.
- At the destination, if every CPU core is busy, the OS queues the request until the application is ready, for an
  arbitrary time.
- Virtual machines are paused for tens of milliseconds while others use the core, and incoming data is buffered by the
  hypervisor meanwhile.
- TCP flow control (congestion avoidance, backpressure) makes the sender queue data before it even enters the network.
- TCP retransmits packets not acknowledged within a timeout; the application never sees the loss but does see the
  delay.

Latency-sensitive applications such as video calls and VoIP use UDP instead: no flow control and no retransmission,
so less delay variability (though switch queues and scheduling still apply). It suits data that is worthless when
late, like audio that is due to play; the "retry" happens at the human layer ("could you repeat that?"). Queueing is
worst near maximum capacity: spare capacity drains queues, while busy systems build long ones fast. In public clouds and
multi-tenant datacentres, links, switches, network interfaces and CPUs are shared, batch jobs can saturate links, and a
*noisy neighbour* you cannot see can make your delays highly variable.

**Choosing timeouts.** Measure round-trip time distributions over a long period and many machines, then trade off
detection delay against premature timeouts for your application. Better still, adapt continuously to observed response
times and their variability (jitter), as a [[phi-accrual-failure-detector|Phi Accrual failure detector]] does (used
in Akka and Cassandra); TCP's retransmission timeout works similarly.

**Synchronous vs asynchronous networks.** Why not make the network reliable in hardware? The fixed-line telephone
network rarely drops calls or delays audio. A call sets up a *circuit*: a fixed bandwidth reserved along the whole
route for the call's duration (in ISDN, 16 bits in each of 4,000 frames per second, each direction). Such a
[[synchronous-network|synchronous network]] has no queueing, because space is reserved at every hop, so its maximum
latency is fixed: a *bounded delay*.

- A circuit reserves bandwidth nobody else can use; a TCP connection opportunistically uses whatever is available and
  nothing when idle (apart from optional keepalives).
- Ethernet and IP are *packet-switched*: no circuits, so queueing and unbounded delays.
- Packet switching is optimised for *bursty* traffic. Web pages, emails and file transfers want to finish as fast as
  possible, with no fixed rate. On a circuit you would have to guess a bandwidth: too low wastes capacity and is slow,
  too high cannot be set up. TCP adapts to available capacity instead.
- Hybrids exist: ATM (a 1980s Ethernet competitor, unrelated to cash machines) and, partly, InfiniBand's link-level
  flow control. Quality of service and admission control can emulate circuits or give statistically bounded delay, but
  they are not enabled in multi-tenant datacentres, public clouds or the internet. (Internet peering and BGP routes
  resemble circuits more than IP does, but work between networks, not hosts.)

**Latency vs utilisation.** Variable delay is the price of *dynamic resource partitioning*. A wire carrying 10,000
calls gives each call a fixed slot even if it is the only call; the internet lets senders jostle for the whole wire,
which causes queueing but maximises utilisation, so each byte is cheaper. CPUs are the same: threads wait in the run
queue, but the hardware is used better than with fixed CPU allocations, which is also a reason for virtual machines.
Static partitioning (dedicated hardware, reserved bandwidth) gives latency guarantees at higher cost; multi-tenancy is
cheaper with variable delays. Variable network delay is not a law of nature but a cost/benefit choice. With today's
technology, assume congestion, queueing and unbounded delays: there is no "correct" timeout, only one determined
experimentally.

## Diagram

No response is ambiguous: three different failures look identical to the sender.

```mermaid
sequenceDiagram
  participant C as Client
  participant N as Node
  C-xN: (a) request lost on the way
  C->>N: (b) request arrives, but the node has crashed
  C->>N: (c) request processed
  N--xC: response lost on the way back
  Note over C: All three: no response. Only a timeout, and still no certainty.
```

## Trade-offs

| Timeout | Benefit | Risk |
| --- | --- | --- |
| Long | Few false alarms | Slow failover; users wait or see errors meanwhile |
| Short | Fast detection | Slow-but-alive nodes declared dead; duplicate actions; cascading overload |
| Adaptive (Phi Accrual) | Tracks real round-trip distribution and jitter | More complex; still probabilistic |

| Network | Delay | Utilisation | Suited to |
| --- | --- | --- | --- |
| Circuit-switched (synchronous) | Bounded | Low: reserved even when idle | Constant-rate calls |
| Packet-switched (asynchronous) | Unbounded (queueing) | High: shared dynamically | Bursty traffic: web, email, files |

## In real systems

- gRPC and most HTTP clients make you set deadlines or timeouts per call; without them, a stuck request can hang
  forever.
- Cassandra's failure detector is a Phi Accrual detector (tuned by `phi_convict_threshold`), and Akka exposes the same
  idea for cluster membership.
- Cloud providers publish tail latency guidance and offer placement groups or dedicated hosts precisely because noisy
  neighbours make shared-tenancy delays variable.

## Pitfalls and misconceptions

- **"No response means the node is down."** It may be slow, paused, or have processed the request and lost the reply.
- **"TCP acknowledged it, so it was handled."** The application may have crashed before processing it.
- **Fixed timeouts copied from a blog post.** Measure your own round-trip distribution.
- **Aggressive failure detection under load.** Moving load off a slow node can cascade.
- **Assuming network links fail symmetrically.** A link can work in one direction only.

## Interview angle

Asked "how do you detect a dead node?", explain why it is fundamentally ambiguous, then discuss timeouts (too short vs
too long, cascading failures), adaptive detectors like Phi Accrual, and why queueing makes delays unbounded. Mention
idempotent retries, since a timed-out request may still have been executed.

## Check yourself

<details><summary>Why can't a sender distinguish a lost request from a lost response?</summary>In an asynchronous network the only evidence of delivery is a reply, and the reply can also be lost or delayed. In every case the sender just sees no response yet, so it cannot know whether the request was processed.</details>

<details><summary>Why is declaring a node dead too quickly dangerous?</summary>A slow but alive node may still be performing an action, so a takeover can duplicate it. Its load moves to other nodes, and if it was slow because of overload, this can cause a cascading failure.</details>

<details><summary>Why don't datacentre networks use circuit switching to get bounded delays?</summary>Circuits reserve fixed bandwidth, which wastes capacity for bursty traffic like web requests and file transfers and forces a bandwidth guess. Packet switching shares bandwidth dynamically for higher utilisation and lower cost, at the price of queueing and unbounded delays.</details>

## Read in the book

pp. 277–287 (Unreliable Networks, Network Faults in Practice, Detecting Faults, Timeouts and Unbounded Delays,
Synchronous Versus Asynchronous Networks).
