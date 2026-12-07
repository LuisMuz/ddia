## Big idea

[[reliability|Reliability]] means the system keeps doing the right thing, at acceptable performance, even when things
go wrong. Things *will* go wrong: hardware breaks, software has bugs, and people make mistakes. The goal is not zero
[[fault|faults]] but stopping faults from turning into [[failure|failures]] that users see.

## Explanation

**Working correctly.** For software, "working" roughly means: it does what users expect, it tolerates users doing
odd things, it performs well enough for the expected load, and it keeps out unauthorised access. Reliability is
continuing to meet those expectations under adversity.

**Fault versus failure.** A *fault* is one component deviating from its spec: a disk dies, a process crashes, a
request times out. A *failure* is the whole system no longer serving users. You cannot make faults impossible, so
[[fault-tolerance|fault-tolerant]] (or resilient) systems are designed so that faults do not escalate into failures.
No system tolerates *every* fault (a planet-sized disaster beats any design), so a design always names *which*
faults it tolerates.

**Break things on purpose.** Error-handling code runs rarely, so it is often the buggiest code in a system. Deliberate
[[fault-injection|fault injection]], such as randomly killing processes in production as Netflix's Chaos Monkey does, keeps that code
exercised and gives you evidence that recovery works before a real fault tests it. The exception is security: a
leaked secret cannot be un-leaked, so there prevention beats recovery.

**Three sources of faults.**

1. **Hardware faults.** Disks, RAM, power and network cables fail all the time at scale. With a disk
   [[mean-time-to-failure|mean time to failure]] of roughly 10–50 years, a cluster of 10,000 disks loses about one disk a day. The classic
   answer is redundancy inside a machine: RAID, dual power supplies, hot-swappable CPUs, batteries and diesel
   generators. For most applications that used to be enough: a whole machine rarely died, and if it did, restoring a
   backup onto a new machine meant tolerable downtime. Only the few applications that needed high availability ran
   redundant machines. Now data volumes push applications onto many machines, and cloud platforms such as AWS favour
   flexibility over the reliability of any one virtual machine, which can vanish without warning. So systems
   increasingly tolerate the loss of *whole machines* in software. A bonus: such a system can be patched one node at
   a time, a [[rolling-upgrade|rolling upgrade]], with no planned downtime.
2. **Software errors.** Hardware faults are mostly independent; one disk failing says little about the next. Software
   faults are [[systematic-fault|systematic]]: the same bug sits on every node and fires everywhere at once. Examples
   from the chapter: the leap second of 30 June 2012, which made many applications hang at the same moment because
   of a Linux kernel bug; a runaway process that eats a shared resource; a dependency that slows down or returns
   garbage; and [[cascading-failure|cascading failures]], where one small fault knocks over the next component.
   These bugs hide behind an assumption about the environment that holds until one day it does not. There is no
   single cure, only many small habits: question assumptions, test thoroughly, isolate processes, let processes crash
   and restart, monitor production, and have the system check its own invariants (for example, messages in equals
   messages out) and alert on a mismatch.
3. **Human errors.** One study of large internet services found operator configuration errors were the leading
   cause of outages; hardware played a part in only 10–25% of them. Systems can be designed around people:
   - interfaces that make the right action easy (but not so restrictive that people route around them);
   - sandboxes with real data where people can experiment without touching production;
   - thorough testing, from unit tests to whole-system and manual tests;
   - fast recovery: quick config rollback, gradual rollouts that limit the blast radius, tools to recompute data;
   - clear monitoring of metrics and error rates ([[telemetry|telemetry]]), which gives early warning and helps diagnosis;
   - good management and training.

**Why bother outside "critical" software.** Bugs in business software cost money and can create legal risk; an
outage of a shop costs revenue and reputation. Even a photo app has users who would be devastated if its database lost
their children's pictures. You may knowingly trade reliability for cost (a prototype, a thin-margin service), but it
should be a conscious decision.

## Diagram

How a fault becomes, or does not become, a failure.

```mermaid
flowchart LR
  F1[Disk dies] --> T{Tolerated?}
  F2[Bug on every node] --> T
  F3[Bad config pushed] --> T
  T -->|"yes: replica, retry, restart, rollback"| OK[Users keep being served]
  T -->|no| FAIL[Failure: users affected]
  FAIL --> R[Recover: restore, roll back, recompute]
  R --> LEARN[Fix the gap and add a test or alert]
```

## Trade-offs

| Technique | Protects against | Cost or limit |
| --- | --- | --- |
| Hardware redundancy (RAID, dual PSUs, generators) | Single-component hardware faults | Does not survive losing the whole machine; planned downtime for patches |
| Software fault tolerance across machines | Loss of whole machines; enables rolling upgrades | More complex software; new distributed failure modes |
| Deliberate fault injection | Untested error-handling paths | Needs good monitoring and safe blast radius; can cause real incidents |
| Self-checking invariants and alerts | Silent systematic bugs | Only catches what you thought to check |
| Gradual rollout and fast rollback | Human and software errors reaching every user | Slower releases; needs tooling |

## In real systems

- Netflix's Chaos Monkey randomly terminates instances so services must survive it.
- Disks in storage servers often sit in RAID arrays: redundancy inside one machine, which survives a disk but not the
  loss of the machine.
- Cloud VMs can be retired or fail without warning, so deployments spread instances across machines and zones and
  replace failed ones automatically.
- Rolling upgrades (Chapter 4) let clusters such as databases and application fleets apply OS patches node by node.
- The 2012 leap second hit many Linux-based systems at once, a textbook correlated fault.

## Pitfalls and misconceptions

- **Fault-tolerant does not mean tolerant of everything.** Always state the fault model: which faults, how many at
  once.
- **Redundant hardware is not enough by itself.** It does nothing against software bugs, bad configuration, or a
  whole machine or zone disappearing.
- **Hardware faults are not the main cause of outages.** In the study the chapter cites, operator configuration errors
  led; correlated software faults also cause far more failures than independent hardware faults.
- **Restrictive admin tools are not automatically safer.** If they block legitimate work, people bypass them and the
  safety disappears.
- **"It's not critical software" is not a reason to skip reliability.** Users still lose data and trust.

## Interview angle

Interviewers probe how a design behaves when a node, a disk or a dependency fails. Distinguish fault from failure,
say which faults you tolerate (single node? whole zone?), and mention how you would *test* that, for example with fault
injection and alerts on invariants.

Sample question: *"Your storage cluster has 10,000 disks. How often do you expect a disk to fail, and what must the
system do automatically when it happens?"* (About one a day, given 10–50 year MTTFs; re-replicate the lost data
without operator action and alert only if redundancy stays degraded.)

## Check yourself

<details><summary>What is the difference between a fault and a failure?</summary>A fault is one component deviating from its spec; a failure is the system as a whole no longer providing service. Fault-tolerant design stops faults from becoming failures.</details>

<details><summary>Why can deliberately killing processes in production make a system more reliable?</summary>It continually exercises the error-handling and recovery paths, which are otherwise rarely run and often buggy, so you learn they work before a real fault arrives.</details>

<details><summary>Why do software faults tend to cause more outages than hardware faults?</summary>They are systematic: the same bug or bad assumption exists on every node and triggers everywhere at once, whereas hardware faults are mostly independent.</details>

## Read in the book

pp. 6–10 ("Reliability": Hardware Faults, Software Errors, Human Errors, How Important Is Reliability?).
