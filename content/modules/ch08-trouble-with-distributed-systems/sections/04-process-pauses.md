## Big idea

A thread can stop at any line of code for seconds or minutes, through a garbage-collection pause, VM suspension,
swapping or a stray `SIGSTOP`, and when it resumes it does not know time has passed. Code that checks a
[[lease|lease]] and then acts can therefore act after the lease has expired. This is a
[[process-pause|process pause]]. [[hard-real-time|Hard real-time]] systems rule pauses out, but at a cost few
server systems can pay, so ordinary systems must assume pauses and limit their impact.

## Explanation

**A lease that looks safe.** In a database with one leader per partition, how does the leader know it is still the
leader and may accept writes? One option is a [[lease|lease]]: a lock with a timeout, granted by the other nodes. Only
one node holds it at a time; the holder must renew it before it expires, and if it fails, the lease runs out and
another node takes over. A request loop might renew the lease whenever fewer than 10 seconds remain, then process the
request if the lease is still valid. Two things are wrong with that:

- The expiry time was set by another machine and is compared with the local clock, so clock differences of a few
  seconds already break it.
- Even with only a local monotonic clock, the code assumes almost no time passes between checking the lease and
  processing the request. If the thread stops for 15 seconds right after the check, it processes the request with an
  expired lease while another node is already the leader, and only notices on the next loop iteration.

**Why a thread can pause that long.** Unfortunately, this is not far-fetched:

- *Garbage collection:* runtimes like the JVM have stop-the-world GC pauses, sometimes lasting minutes. Even
  "concurrent" collectors must stop the world occasionally. Tuning helps, but robust guarantees must assume the worst.
- *VM suspension:* a virtual machine can be suspended and resumed at any moment, for example during live migration,
  where the pause depends on how fast processes write to memory.
- *Laptops and devices:* execution stops when the user closes the lid.
- *Context switches:* the OS or hypervisor can switch away at any point; the time a VM spends waiting while other VMs
  run is called *steal time*. Under heavy load the thread may wait a while to run again.
- *Synchronous disk I/O:* a thread may wait for a slow disk, sometimes unexpectedly (Java loads class files lazily on
  first use). GC and I/O pauses can combine, and network block devices like EBS add network delay to disk access.
- *Swapping:* with paging enabled, a simple memory access can fault and wait for disk; under memory pressure the OS
  may spend most of its time swapping (*thrashing*), which is why servers often disable paging.
- *Signals:* `SIGSTOP` (Ctrl-Z) halts a process until `SIGCONT`, and an operator might send it by accident.

All of these can preempt a thread anywhere and resume it later without it noticing. It is like making multithreaded
code thread-safe on one machine, where you cannot assume anything about timing. But the single-machine tools (mutexes,
semaphores, atomic counters, lock-free structures, blocking queues) do not carry over: distributed nodes share no
memory, only messages over an unreliable network. A node must assume it can be paused for a long time at any point,
even mid-function, while the rest of the system moves on and may declare it dead.

**Response time guarantees.** These pauses *can* be eliminated if you try hard enough. Software controlling aircraft,
rockets, robots or cars must respond to sensors by a deadline, or the whole system may fail: these are
[[hard-real-time|hard real-time]] systems (you would not want an airbag delayed by a GC pause). "Real-time" here means
designed and tested to meet timing guarantees in all circumstances, unlike the vague web usage for pushing data to
clients. Providing it takes the whole stack:

- a real-time operating system that guarantees CPU time in specified intervals;
- library functions that document their worst-case execution times;
- restricted or no dynamic memory allocation (real-time GCs exist, but must not be given too much work);
- an enormous amount of testing and measurement.

This is expensive, limits languages and tools, and is mostly used in safety-critical embedded devices. Real-time is
also not "high performance": such systems may have *lower* throughput because they prioritise timely responses (the
latency vs utilisation trade-off again). For most server-side data systems real-time guarantees are uneconomical, so
they must live with pauses and clock instability.

**Limiting the impact of garbage collection.** Pauses can be softened without real-time scheduling, because runtimes
can predict when a GC is due from allocation rate and free memory:

- Treat a GC pause as a brief *planned outage*: the runtime warns the application, which stops sending new requests to
  that node, lets outstanding requests finish, then collects while idle. Clients never see the pause, which lowers
  high-percentile latency; some latency-sensitive trading systems do this.
- Use the GC only for short-lived objects, which are cheap to collect, and restart processes periodically before
  long-lived objects force a full collection, shifting traffic away first, like a [[rolling-upgrade|rolling upgrade]].

Neither prevents pauses completely, but both reduce their impact.

## Diagram

The lease check and the action are not atomic: a pause between them makes a stale leader act.

```mermaid
sequenceDiagram
  participant N1 as Node 1 (old leader)
  participant L as Lease holders
  participant N2 as Node 2
  N1->>L: renew lease (valid for 30 s)
  Note over N1: checks: lease still valid
  Note over N1: stop-the-world GC pause, 40 s
  L->>N2: lease expired, grant to node 2
  N2->>N2: accepts writes as leader
  Note over N1: resumes without noticing the pause
  N1->>N1: processes request as "leader": two leaders act
```

## Trade-offs

| Approach | Pauses | Cost |
| --- | --- | --- |
| Hard real-time (RTOS, bounded allocation, WCET) | Bounded by design | Very expensive; restricted tools; lower throughput |
| GC as planned outage (drain, then collect) | Hidden from clients | Needs runtime support and spare capacity |
| Short-lived-object GC plus periodic restarts | Full GCs avoided | Rolling restarts and traffic shifting |
| Disable swap | No thrashing | Processes are killed under memory pressure |
| Accept pauses, design for them | Unbounded | Algorithms must stay correct (fencing, quorums) |

## In real systems

- Low-pause collectors (ZGC and Shenandoah on the JVM, Go's concurrent GC) cut typical pauses to milliseconds, but
  safepoints, allocation stalls and the other pause sources in the list remain.
- Kubernetes and cloud hosts pause and migrate workloads; `steal` in `top` or `vmstat` shows how much CPU the
  hypervisor gave to other tenants.
- [[coordination-service|ZooKeeper]] session timeouts are commonly raised after GC pauses caused clients (such as HBase region servers) to
  lose their sessions and be declared dead.

## Pitfalls and misconceptions

- **"Check, then act" with a lease.** Nothing makes the check still true when the action happens.
- **Comparing a remote expiry time with the local clock.** Clock skew silently shortens or extends the lease.
- **"Our GC is concurrent, so no pauses."** Concurrent collectors still stop the world briefly, and GC is only one
  source.
- **Equating real-time with fast.** Real-time systems trade throughput for predictable deadlines.

## Interview angle

Expect "why is this leader-lease code unsafe?". Point out the clock comparison and the gap between the check and the
action, list pause sources (GC, VM suspension, I/O, swapping, `SIGSTOP`), and explain that the fix is not a better
check but making the *resource* reject stale holders: fencing tokens (section 8.5).

## Check yourself

<details><summary>Why is checking that a lease is valid immediately before processing a request not enough?</summary>The thread can be paused between the check and the action, for example by a GC pause, and resume after the lease has expired and another node has taken over, without knowing any time passed.</details>

<details><summary>Why don't most server systems simply use real-time guarantees to avoid pauses?</summary>Real-time requires a real-time OS, documented worst-case execution times, restricted memory allocation and extensive testing. That is very expensive, limits the tools you can use and lowers throughput, so it is only economical for safety-critical embedded systems.</details>

## Read in the book

pp. 295–300 (Process Pauses, Response time guarantees, Limiting the impact of garbage collection).
