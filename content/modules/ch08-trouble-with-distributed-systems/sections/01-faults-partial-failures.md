## Big idea

A single computer is built to be either fully working or clearly broken. A distributed system is not: some parts fail
in unpredictable ways while others work fine, which is a [[partial-failure|partial failure]]. Because partial
failures are nondeterministic, and you may not even know whether an operation succeeded, distributed systems are hard.
Internet services cannot stop the world to recover the way supercomputers do, so they must build reliable systems
from unreliable parts and assume that anything that can go wrong will.

## Explanation

**Even more pessimism.** Earlier chapters handled failover, [[replication-lag|replication lag]] and race conditions, but were still too
optimistic. This chapter assumes everything that can go wrong will (except deliberate lying, Byzantine faults, which
come later). Distributed systems have many new ways to fail; the job is to meet users' guarantees anyway. Chapter 9
shows algorithms that do so; first we need to know what we are up against: unreliable networks, unreliable clocks and
pauses, and how to reason about a system's state when nothing can be known for sure.

**One computer: all or nothing.** On a single machine with correct hardware, the same operation gives the same result
(it is deterministic); a hardware fault usually causes a *total* failure (kernel panic, a machine that will not boot).
That is a deliberate design choice: a crash is better than a wrong answer. Computers hide fuzzy physical reality behind
an idealised model in which instructions always behave and memory never silently changes.

**Many computers: partial failure.** Across a network, the idealised model is gone. Real datacentres suffer long-lived
network partitions, power distribution and switch failures, accidentally power-cycled racks, whole-datacentre power and
backbone failures, and once a driver crashing a truck into the cooling system. Some parts break while others work: a
[[partial-failure|partial failure]]. It is *nondeterministic*: an operation across nodes may sometimes work and
sometimes fail, and because message delivery times are also nondeterministic, you may not even know whether it
succeeded.

**Supercomputers vs cloud computing.** Large systems lie on a spectrum. *High-performance computing* (HPC) runs
supercomputers with thousands of CPUs for jobs like weather forecasting; *cloud computing* means multi-tenant
datacentres of commodity machines on IP networks with elastic resources and metered billing; enterprise datacentres sit
in between. A supercomputer job checkpoints periodically, and if a node fails the whole job stops and restarts from the
checkpoint after repair, turning partial failure into total failure, like a kernel panic. Internet services differ:

- They are *online*: users need low latency at all times, so stopping the cluster for repairs is unacceptable (batch
  jobs can restart cheaply).
- Supercomputers use reliable specialised hardware with shared memory and RDMA; cloud nodes are cheaper commodity
  machines that fail more often.
- Datacentre networks use IP and Ethernet in Clos topologies for high bisection bandwidth; supercomputers use
  specialised meshes and toruses suited to known communication patterns.
- With thousands of nodes something is *always* broken; if the strategy is to give up, the system spends its time
  recovering instead of working.
- Tolerating failed nodes enables [[rolling-upgrade|rolling upgrades]], and in the cloud a slow VM can simply be
  replaced.
- Geographically distributed deployments talk over the slow, unreliable internet; supercomputers assume nodes are close
  together.

So we must accept partial failure and build [[fault-tolerance|fault tolerance]] into software: a reliable system from
unreliable components, within realistic limits. Even small systems eventually hit faults, so fault handling must be
part of the design and operators must know what to expect. Do not assume faults are rare; consider unlikely ones too,
and inject them in testing ([[fault-injection|fault injection]]). In distributed systems, suspicion, pessimism and
paranoia pay off.

**Reliable from unreliable.** A system is not limited to its weakest link. Error-correcting codes deliver correct data
over a channel that flips bits, and TCP gives a reliable, ordered, deduplicated stream on top of IP, which may drop,
delay, duplicate or reorder packets. There are limits: codes cannot beat a channel swamped by noise, and TCP hides loss
and reordering but cannot remove delay. Still, handling the low-level faults leaves the remaining ones easier to reason
about (Chapter 12 revisits this with the end-to-end argument).

## Diagram

The same fault handled two ways: a supercomputer escalates it to total failure; an internet service contains it.

```mermaid
flowchart TB
  F["One node fails"] --> S["Supercomputer: stop the whole job"]
  S --> S2["Repair, restart from last checkpoint"]
  F --> C["Internet service: keep serving"]
  C --> C2["Detect, route around, replace the node"]
  C2 --> C3["Users see little or no disruption"]
```

## Trade-offs

| | Supercomputer (HPC) | Cloud / internet service |
| --- | --- | --- |
| Workload | Offline batch computation | Online, low latency at all times |
| Hardware | Specialised, reliable, shared memory, RDMA | Commodity, cheaper, fails more often |
| Network | Specialised mesh or torus | IP/Ethernet in Clos topologies, or the internet |
| Fault strategy | Checkpoint, stop everything, restart | Tolerate partial failure, keep running |
| Maintenance | Downtime acceptable | Rolling upgrades, replace bad nodes |

## In real systems

- Chaos engineering (Netflix's Chaos Monkey and successors) deliberately kills instances and injects network faults in
  production to prove that partial failures are tolerated.
- Large training jobs on GPU clusters still checkpoint and restart like classic HPC, which is why checkpoint frequency
  matters so much for them.
- Cloud providers expose failure domains (availability zones, placement groups) so applications can spread replicas
  and contain partial failures.

## Pitfalls and misconceptions

- **"It worked in testing, so the network is fine."** Partial failures are nondeterministic and rare until they are
  not.
- **"A system is only as reliable as its weakest component."** Redundancy and protocols can build reliability on top
  of unreliable parts, within limits.
- **Treating a timeout as a failure.** The operation may have succeeded; you just do not know.
- **Leaving fault handling undesigned.** Untested fault paths can do arbitrarily bad things.

## Interview angle

Explain partial failure and nondeterminism as the core difficulty of distributed systems, contrast the HPC "stop and
restart" approach with online services that must stay up, and describe how you would test fault handling (fault
injection, chaos experiments) rather than assume faults are rare.

## Check yourself

<details><summary>Why does a single computer tend to fail completely rather than partially?</summary>It is designed that way: if an internal fault occurs, crashing is preferred to returning wrong results, so computers present an idealised deterministic model and turn hardware faults into total failures such as kernel panics.</details>

<details><summary>Why can't internet services handle faults the way supercomputers do?</summary>Supercomputers stop the whole job and restart from a checkpoint, which is fine for offline batch work. Online services must serve users at all times, run on many commodity machines where something is always broken, and so must tolerate partial failure while continuing to run.</details>

## Read in the book

pp. 273–277 (chapter introduction, Faults and Partial Failures, Cloud Computing and Supercomputing).
