## Big idea

[[scalability|Scalability]] is not a property a system has or lacks. It is a set of answers to "if load grows *this*
way, what are our options?" To ask that well you need two vocabularies: [[load-parameters|load parameters]] that describe the load,
and performance measures such as [[response-time|response time]] [[percentile|percentiles]] that describe how the system copes.

## Explanation

**"X is scalable" is meaningless on its own.** Systems degrade as load grows: ten times the users, a hundred times
the data. Scalability means having reasonable options for a specific kind of growth, and knowing how to add
resources to absorb it.

### Describing load

Pick the few numbers that drive your system's work; these are its *load parameters*. Depending on the architecture
they might be requests per second, the read/write ratio, concurrently active users, or cache hit rate. Sometimes the
average matters; sometimes a few extreme cases dominate.

**The Twitter example (data from November 2012).** Two operations dominate: posting a tweet (4.6k requests/s on
average, over 12k/s at peak) and reading the home timeline (300k requests/s). Raw write volume is easy. The hard
part is [[fan-out|fan-out]]: each user follows many people and is followed by many. There are two designs:

1. **Fan-out on read.** Store each tweet once in a global table. To show a timeline, look up everyone the user
   follows, fetch their tweets and merge them by time (a [[join|join]] across users, follows and tweets). Writes are cheap;
   reads are expensive.
2. **Fan-out on write.** Keep a per-user timeline cache, like a mailbox. When someone tweets, push the tweet into
   every follower's mailbox. Reads become a cheap lookup of precomputed results; writes do the heavy lifting.

Twitter started with approach 1, could not keep up with timeline reads, and moved to approach 2. That pays off
because timeline reads outnumber tweets by almost two orders of magnitude, so it is better to do work at write time.
The cost: an average of about 75 followers turns 4.6k tweets/s into 345k mailbox writes/s, and a user with over
30 million followers turns one tweet into 30 million writes, which Twitter aims to deliver within five seconds. So the
key load parameter is the **distribution of followers per user** (perhaps weighted by how often they tweet), not the
tweet rate. Twitter then moved to a **hybrid**: most tweets fan out on write, but tweets from accounts with huge
followings are fetched at read time and merged in. Chapter 12 returns to this example.

### Describing performance

Two questions, once load is described: if load rises and resources stay fixed, how does performance change? And how
much must resources grow to keep performance the same?

- Batch systems such as Hadoop care about [[throughput|throughput]]: records per second, or total job time.
- Online systems care about *response time*: from the client sending a request to receiving the answer.

**Response time is not latency.** Response time is what the client experiences: the service time plus network and
queueing delays. [[latency|Latency]] is strictly the time a request spends waiting to be handled. People often
blur the two; this course keeps them apart.

**Think in distributions, not single numbers.** Identical requests still take different times: a context switch, a
lost packet and TCP retransmission, a garbage-collection pause, a page fault, even vibration in the rack. The
*mean* hides how many users actually waited that long. Use percentiles instead: sort the response times; the
**median** (p50) is the halfway point, so half of requests are faster. Higher percentiles (p95, p99, p999) show the
outliers: if p95 is 1.5 s, 5 in 100 requests take 1.5 s or longer. A user who makes several requests (a page with
many resources, a session) is much more likely than 50% to hit at least one request slower than the median.

**Why the tail matters.** These high percentiles, the [[tail-latency|tail latency]], are what your unhappiest users feel. Amazon
sets internal targets at p999 because its slowest requests often come from customers with the most data, who are
often its most valuable. Amazon also observed that 100 ms of extra response time cut sales by 1%, and others report a
1-second slowdown cutting a satisfaction metric by 16%. But Amazon judged p9999 not worth optimising: the very top of
the tail is dominated by random events and the returns shrink.

**Percentiles in contracts.** [[service-level-agreement|SLOs and SLAs]] often state targets as percentiles; for
example, the service counts as up if the median is under 200 ms and p99 under 1 s, and it must be up 99.9% of the
time. Clients can then plan around the numbers, and claim a refund if they are missed.

**Queues create the tail.** A server handles only a few requests at once (limited by its CPU cores, for example), so a
few slow requests delay everything behind them: [[head-of-line-blocking|head-of-line blocking]]. The server sees fast requests; the client
sees slow ones. So **measure response time on the client side**, and when load-testing, keep sending requests at the
target rate regardless of responses. A load generator that waits for each reply keeps queues artificially short and
flatters the results.

**Fan-out makes the tail worse.** If one user request calls several backends in parallel, it waits for the slowest.
Even if few backend calls are slow, the more calls a request needs, the more likely one of them is slow. This is
[[tail-latency-amplification|tail latency amplification]].

**Computing percentiles in practice.** Dashboards usually keep a rolling window (say, the last 10 minutes) and
recompute percentiles every minute. Sorting every value works but is costly; approximation algorithms such as forward
decay, t-digest and HdrHistogram are cheap. **Never average percentiles** across time windows or machines: that is
mathematically meaningless. Add the histograms, then read percentiles from the sum.

### Approaches for coping with load

- **Expect to redesign.** An architecture suited to one load level rarely survives ten times that load; fast-growing
  services rethink at each order of magnitude, or sooner.
- **Up or out.** [[vertical-scaling|Scaling up]] moves to a bigger machine; [[horizontal-scaling|scaling out]] spreads
  load across many smaller ones, a [[shared-nothing-architecture|shared-nothing architecture]]. One machine is simpler; top-end machines get very
  expensive; heavy workloads eventually must scale out. Real designs mix the two: a few powerful machines can be
  simpler and cheaper than a swarm of small VMs.
- **Elastic or manual.** An [[elasticity|elastic]] system adds resources automatically when load rises, which helps
  when load is unpredictable. Manually scaled systems are simpler and spring fewer operational surprises.
- **State is the hard part.** Spreading stateless services over machines is easy. Distributing a stateful data system
  adds a lot of complexity, so the long-standing advice was to keep the database on one node until cost or
  availability forced a change. The book expects that advice to weaken as distributed tools improve.
- **No magic scaling sauce.** Scalable architectures are specific to the application: reads, writes, data volume,
  complexity, latency targets and access patterns all differ. 100,000 requests/s of 1 kB each and 3 requests/min of
  2 GB each have the same throughput and look nothing alike. A design bakes in assumptions about which operations are
  common; if the assumptions are wrong, the effort is wasted or harmful. Early on, iterating on the product usually
  matters more than scaling for a load you may never see. The building blocks, at least, are general, and the rest of
  the book covers them.

## Diagram

The two ways to build a home timeline, and the hybrid Twitter settled on.

```mermaid
flowchart TB
  subgraph R["Approach 1: fan-out on read"]
    P1[Post tweet] --> T[(Global tweets table)]
    V1[Read timeline] -->|"join follows + tweets, merge by time"| T
  end
  subgraph W["Approach 2: fan-out on write"]
    P2[Post tweet] --> F{{"Look up followers"}}
    F -->|"one insert per follower (avg ~75)"| M1[(Timeline cache: follower A)]
    F --> M2[(Timeline cache: follower B)]
    V2[Read timeline] -->|cheap lookup| M1
  end
  H["Hybrid: fan out on write for most users; fetch huge accounts' tweets at read time and merge"]
  R -.-> H
  W -.-> H
```

## Trade-offs

| Choice | Strength | Weakness |
| --- | --- | --- |
| Fan-out on read | Cheap, fast writes; no duplicated data | Expensive reads; struggles when reads dominate |
| Fan-out on write | Reads are a cheap precomputed lookup | A post by a huge account means millions of writes |
| Hybrid | Consistently good performance | Two code paths to build and keep correct |
| Scale up (vertical) | Simple; no distributed-systems problems | Expensive at the top end; a hard ceiling |
| Scale out (horizontal, shared-nothing) | Grows past one machine; tolerates machine loss | Much more complex, especially for stateful systems |
| Elastic scaling | Absorbs unpredictable load automatically | More operational surprises |
| Manual scaling | Simple and predictable | A person must plan capacity ahead of growth |
| Mean response time | Easy to compute | Hides the slow requests users actually notice |
| Percentiles (p50, p99, p999) | Show typical and worst experience | Need histograms; cannot be averaged |

## In real systems

- Twitter's timeline architecture (as of 2012) is the chapter's worked example of choosing a load parameter.
- Hadoop batch jobs are judged by throughput; their running time often exceeds data size ÷ throughput because of skew
  and waiting for the slowest task.
- Amazon states internal service targets at the 99.9th percentile.
- Forward decay, t-digest and HdrHistogram are the chapter's examples of cheap ways to approximate percentiles on a
  live dashboard.
- SLAs commonly combine a percentile target with an uptime target, such as 99.9%.

## Pitfalls and misconceptions

- **Reporting the average.** It does not say how many users waited that long; report p50 and a high percentile.
- **Averaging p99s across servers or minutes.** Meaningless. Merge the histograms, then compute.
- **Measuring on the server only.** Queueing delay is invisible there; measure where the client is.
- **A closed-loop load test.** A client that waits for each response before sending the next keeps queues short and
  under-reports response times.
- **"Scalable" as a label.** Always say scalable *to what*: which load parameter, by how much.
- **Optimising the extreme tail by reflex.** p9999 can cost more than it is worth.
- **Building for hypothetical scale.** Wrong assumptions about the load make scaling work wasted or harmful.

## Interview angle

Almost every system-design interview has a "scale it" phase. Strong answers start by naming load parameters with
rough numbers, choose between doing work at write time or read time based on the read/write ratio, and state latency
goals as percentiles measured at the client. The celebrity problem in fan-out is a classic follow-up.

Sample question: *"Design a home feed for a social network with 300k feed reads/s and 5k posts/s, where some
accounts have tens of millions of followers. Where do you do the work, and what breaks first?"*

## Check yourself

<details><summary>Why did Twitter move from fan-out on read to fan-out on write, and why didn't it stop there?</summary>Timeline reads outnumber posts by about two orders of magnitude, so precomputing timelines at write time is cheaper overall. But accounts with tens of millions of followers made single posts explode into millions of writes, so those accounts' tweets are fetched at read time instead (a hybrid).</details>

<details><summary>What is the difference between response time and latency?</summary>Response time is what the client sees: service time plus network and queueing delays. Latency is the time a request spends waiting to be handled.</details>

<details><summary>You have p99 response times from 10 servers. How do you get the p99 for the whole service?</summary>Not by averaging them. Combine the servers' response-time histograms and read the 99th percentile from the combined histogram.</details>

## Read in the book

pp. 10–18 ("Scalability": Describing Load, Describing Performance, Approaches for Coping with Load).
