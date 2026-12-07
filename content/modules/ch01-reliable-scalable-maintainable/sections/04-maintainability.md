## Big idea

Most of a system's cost comes after launch: fixing bugs, running it, investigating failures, porting it, adapting it,
paying down technical debt. [[maintainability|Maintainability]] is designing so that work stays bearable, through
three principles: [[operability|operability]] (easy to run), [[simplicity|simplicity]] (easy to understand), and [[evolvability|evolvability]] (easy to
change).

## Explanation

**Avoid writing tomorrow's legacy system.** People dislike maintaining legacy code: other people's mistakes,
outdated platforms, systems bent to jobs they were never built for. Each legacy system is unpleasant in its own way,
so general advice is hard, but you *can* design new systems to hurt less later. As with [[reliability|reliability]] and [[scalability|scalability]],
there is no recipe, only principles to keep in mind.

### Operability: make life easy for operations

A line the chapter quotes: good operations can often work around bad software, but good software cannot run reliably
with bad operations. Automation helps, yet people still set it up and check that it works.

Operations teams monitor health and restore service, track down causes of failures and slowdowns, keep software and
platforms patched, watch how systems affect each other, plan capacity ahead of problems, own deployment and
configuration tooling, carry out big migrations, keep the system secure as configuration changes, define processes
that keep production stable, and preserve knowledge as people come and go.

A data system makes routine work easy, freeing the team for high-value work, when it:

- shows its runtime behaviour and internals through good monitoring;
- supports automation and integrates with standard tools;
- does not depend on any single machine, so machines can be taken down while the system keeps running;
- has good documentation and an easy mental model ("if I do X, Y happens");
- ships good defaults but lets administrators override them;
- heals itself where sensible but still gives administrators manual control;
- behaves predictably, with few surprises.

### Simplicity: manage complexity

Small projects can be simple and expressive; large ones drift towards a [[big-ball-of-mud|big ball of mud]]. Symptoms include an
exploding state space, tight coupling, tangled dependencies, inconsistent naming, performance hacks and special cases
working around problems elsewhere. Complexity overruns budgets and schedules, and makes every change riskier because
hidden assumptions and unexpected interactions go unnoticed.

Simpler does not mean fewer features. The target is [[accidental-complexity|accidental complexity]]: complexity that comes from the
implementation rather than from the problem users need solved (a definition from Moseley and Marks).

The best tool against it is [[abstraction|abstraction]]: a clean façade over a lot of detail, reusable across many applications,
so improvements to the shared component benefit everyone using it. High-level languages hide machine code, registers
and syscalls. SQL hides on-disk and in-memory structures, concurrent clients and the mess left by crashes. The
machine code is still there; you just do not have to think about it. Good abstractions are hard to find, especially
in distributed systems, where there are many good algorithms but less clarity on how to package them. The book keeps
looking for them.

### Evolvability: make change easy

Requirements never sit still: you learn new facts, new use cases appear, priorities shift, users ask for features,
platforms change, regulation changes, and growth forces architectural change. Agile practices (and tools such as
test-driven development and refactoring) help at the scale of a few source files. The book asks the same question at
the scale of a whole data system, for example: how would you "refactor" Twitter's timelines from fan-out on read to
fan-out on write? Ease of change follows from simplicity and good abstractions; the book calls this system-level
agility *evolvability*.

### The chapter in one breath

Applications have **functional requirements** (what they do: store, retrieve, search, process data) and
[[nonfunctional-requirements|nonfunctional requirements]] (general properties such as security, reliability, compliance, scalability,
compatibility and maintainability). Chapter 1 covered three of the latter:

- **Reliability:** work correctly when faults happen. Hardware faults are random and independent, software bugs are
  systematic, and humans will make mistakes. Fault tolerance hides some kinds of faults from users.
- **Scalability:** have strategies to keep performance good as load grows. Describe load and performance with numbers
  ([[load-parameters|load parameters]], response-time percentiles), then add capacity to stay reliable under higher load.
- **Maintainability:** make life better for the engineers and operators who work with the system. Good abstractions
  reduce complexity and ease change; good operability means visibility and effective control.

Part III returns to systems built from several components, like the one in section 1.1.

## Diagram

Maintainability's three principles and what each one buys.

```mermaid
flowchart LR
  M[Maintainability] --> O[Operability]
  M --> S[Simplicity]
  M --> E[Evolvability]
  O --> O1["Visibility: monitoring and internals"]
  O --> O2["Automation; no single-machine dependency"]
  O --> O3["Predictable, overridable defaults"]
  S --> S1["Remove accidental complexity"]
  S1 --> S2["Good abstractions: SQL, high-level languages"]
  E --> E1["Adapt to new requirements"]
  S2 --> E1
```

## Trade-offs

| Choice | Helps | Costs |
| --- | --- | --- |
| Self-healing automation | Fewer pages, faster recovery | Surprising actions unless administrators keep manual control |
| Strong defaults, no overrides | Fewer misconfigurations | Admins work around the system when the defaults do not fit |
| Defaults with overrides | Easy common case, flexibility when needed | More configuration surface to document and test |
| A new abstraction layer | Hides detail; reuse across applications | Hard to design well; a leaky one adds complexity instead |
| Performance hacks and special cases | Quick local wins | Accidental complexity that slows every later change |

## In real systems

- SQL databases are the chapter's model abstraction: queries hide storage structures, concurrency and crash
  recovery.
- Rolling upgrades and node-by-node maintenance (Chapter 4) are operability in practice: no single machine is
  essential.
- Monitoring dashboards with response-time percentiles (section 1.3) give operators the visibility this section asks
  for.
- Twitter's move between timeline designs is the chapter's example of evolving a data system's architecture.

## Pitfalls and misconceptions

- **"Simple" meaning a simple user interface.** Simplicity here is about the system's internals being easy to
  understand.
- **"Simpler" meaning fewer features.** The aim is removing accidental complexity, not functionality.
- **Treating maintenance as an afterthought.** It is where most of the cost lies, so design for it from the start.
- **Automating away human control.** Self-healing should still let operators take over.
- **Thinking agility is only about code.** Evolvability asks how easily the whole data system's architecture can
  change.

## Interview angle

Interviewers rarely ask "is it maintainable?" directly; they ask how you would operate, monitor, deploy or change the
design. Mention what you would monitor (percentiles, error rates), how you would deploy without downtime (rolling
upgrades), and which abstraction keeps the design understandable.

Sample question: *"Your team owns a service three other teams depend on. What would you build in so it can be
patched, debugged and changed without coordinated downtime?"*

## Check yourself

<details><summary>Name the three design principles behind maintainability and the person each one serves.</summary>Operability (the operations team running it), simplicity (engineers who need to understand it), evolvability (engineers who need to change it).</details>

<details><summary>What makes complexity "accidental"?</summary>It is not inherent in the problem as users see it; it arises only from the implementation.</details>

<details><summary>Give two things a data system can do to make routine operations easy.</summary>Any two of: good monitoring of internals, support for automation, no dependence on single machines, clear docs and operational model, good but overridable defaults, self-healing with manual control, predictable behaviour.</details>

## Read in the book

pp. 18–22 ("Maintainability": Operability, Simplicity, Evolvability), plus the chapter summary on pp. 22–23.
