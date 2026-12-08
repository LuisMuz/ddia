## Big idea

Every machine has its own imperfect quartz clock, and messages take variable time, so "when did this happen?" is hard
across nodes. A [[time-of-day-clock|time-of-day clock]] tells the date but can jump backwards; a
[[monotonic-clock|monotonic clock]] measures durations but means nothing across machines.
[[ntp|NTP]] synchronisation is limited by [[clock-drift|drift]], network delay and misconfiguration, and broken
clocks fail silently. Ordering events by timestamps (last write wins) can lose data; [[logical-clock|logical clocks]]
are safer, and a clock reading is really an uncertainty interval, which Spanner's
[[truetime|TrueTime]] makes explicit.

## Explanation

**What clocks are used for.** Durations: has this request timed out, what is the p99 response time, how many queries
per second in the last five minutes, how long did the user stay. Points in time: when was this published, when should
the reminder go out, when does this cache entry expire, what time is on this log line. In a distributed system a
message always arrives after it was sent, but by an unknown amount, which makes ordering events across machines hard.
And each machine's clock is a quartz oscillator that runs a little fast or slow. Clocks can be synchronised to a degree,
usually with the [[ntp|Network Time Protocol (NTP)]], which adjusts a computer's clock from a group of servers that in
turn follow more accurate sources such as GPS receivers.

**[[time-of-day-clock|Time-of-day clocks]].** These return the current date and time (*wall-clock time*), for example
`clock_gettime(CLOCK_REALTIME)` on Linux or `System.currentTimeMillis()` in Java: seconds or milliseconds since the
epoch (midnight UTC, 1 January 1970), ignoring leap seconds. They are usually NTP-synchronised, so a timestamp should
mean the same on different machines, but a clock far ahead of the NTP server may be reset and *jump backwards*. Jumps
and ignored leap seconds make them unsuitable for measuring elapsed time. Older systems also had coarse resolution
(10 ms steps on older Windows).

**[[monotonic-clock|Monotonic clocks]].** These measure durations (timeouts, response times):
`clock_gettime(CLOCK_MONOTONIC)` or `System.nanoTime()`. They always move forward; take a reading, do something, read
again, and the difference is the elapsed time. Their absolute value is meaningless (perhaps nanoseconds since boot),
so comparing values from two machines makes no sense. Multi-socket servers may have a timer per CPU, which the OS tries
to present monotonically (take that with a pinch of salt). NTP may *slew* the rate, by up to 0.05% by default, but
cannot make a monotonic clock jump. Resolution is good (microseconds or better), and using monotonic clocks for
timeouts is fine in a distributed system because no cross-node synchronisation is assumed.

**Clock synchronisation and accuracy.** Time-of-day clocks are only useful if set from NTP or another source, and that
is less reliable than you might hope:

- Quartz [[clock-drift|drifts]], depending on temperature. Google assumes 200 ppm: about 6 ms of drift between syncs 30
  seconds apart, or 17 seconds if synced once a day.
- A clock too far from the NTP server may refuse to sync or be forcibly reset, so applications see time jump backwards
  or forwards.
- A node accidentally firewalled from its NTP servers can drift unnoticed for a while.
- NTP is only as good as the network delay: one experiment achieved a minimum error of 35 ms over the internet, with
  spikes to about a second; large delays can make the client give up.
- Some NTP servers are wrong by hours. Clients query several and drop outliers, but you are trusting strangers on the
  internet.
- Leap seconds make a minute 59 or 61 seconds long and have crashed many large systems. *Smearing* the adjustment over
  a day may be the best approach, but server behaviour varies.
- In virtual machines the hardware clock is virtualised, and a VM paused while another uses the core sees its clock
  jump forward.
- On devices you do not control (phones, embedded devices) the clock may be set wildly wrong, sometimes deliberately,
  for example to cheat at games.

High accuracy is possible with enough investment: the MiFID II draft regulation required high-frequency trading firms
to sync within 100 microseconds of UTC, using GPS receivers, the Precision Time Protocol (PTP) and careful monitoring.
A misconfigured daemon or a blocked firewall port still lets drift grow quickly.

**Relying on synchronised clocks.** Clocks look simple but are full of pitfalls: a day may not have 86,400 seconds,
time-of-day clocks can go backwards, and nodes can disagree widely. As with networks, robust software must expect
faulty clocks. The danger is that bad clocks go unnoticed: a broken CPU or network is obvious, but a drifting clock
leaves everything apparently working while correctness quietly degrades, so the failure mode is *silent data loss*
rather than a crash. If software needs synchronised clocks, monitor the offsets between machines and declare any node
that drifts too far dead.

**Timestamps for ordering events.** In [[multi-leader-replication|multi-leader replication]], client A writes x = 1 on node 1 and it replicates to
node 3; client B then increments x to 2 on node 3; both writes reach node 2. Writes carry the originating node's
time-of-day timestamp, and even with excellent sync (under 3 ms skew) A's write is stamped 42.004 s and B's later write
42.003 s. Node 2 keeps x = 1 and drops B's increment. This is [[last-write-wins|last write wins]] (LWW), widely used in
multi-leader and leaderless databases such as Cassandra and Riak; client-generated timestamps do not change the
problems:

- Writes mysteriously vanish: a node with a lagging clock cannot overwrite values written by a node with a fast clock
  until the skew has passed, so arbitrary data is dropped silently with no error.
- LWW cannot tell quick sequential writes (B's increment clearly came after A's write) from truly concurrent ones;
  that needs [[happens-before|causality]] tracking such as [[version-vector|version vectors]].
- Two nodes can generate the same timestamp, especially at millisecond resolution; a random tiebreaker resolves it but
  can also violate causality.

"Most recent" depends on a local clock that may be wrong: with well-synced clocks a packet can still be sent at 100 ms
by the sender's clock and arrive at 99 ms by the receiver's. NTP cannot fix this, because its own accuracy is limited
by network round-trip time, and correct ordering would need a clock much more accurate than the network delay.
[[logical-clock|Logical clocks]], based on incrementing counters rather than quartz, are safer: they capture only
relative order, not time of day or elapsed seconds. Time-of-day and monotonic clocks are *physical clocks*. (Ordering
returns in Chapter 9.)

**Clock readings have a confidence interval.** A clock may report microseconds or nanoseconds, but drift alone can be
several milliseconds even with a local NTP server polled every minute; over the public internet the best is tens of
milliseconds, spiking past 100 ms under congestion. So a reading is really a range: "95% confident it is between 10.3
and 10.5 seconds past the minute", and if you only know the time to ±100 ms the microsecond digits are meaningless.
The bound can be computed: a directly attached GPS receiver or caesium clock has a manufacturer-stated error; time from
a server is uncertain by the drift since the last sync, plus the server's uncertainty, plus the round-trip time.
Most APIs hide this: `clock_gettime()` does not say whether the error is five milliseconds or five years. Google's
[[truetime|TrueTime]] API in Spanner is the exception: it returns `[earliest, latest]`, an interval guaranteed to
contain the real time, whose width grows with the time since the last sync with an accurate source.

**Synchronised clocks for global snapshots.** [[snapshot-isolation|Snapshot isolation]] usually relies on
monotonically increasing transaction IDs: writes with a later ID are invisible to the snapshot. On one node a counter
suffices; across many machines and datacentres a global, causally correct ID (if B reads what A wrote, B's ID must be
higher) needs coordination and becomes a bottleneck with many small transactions. (Twitter's Snowflake generates
roughly ordered unique IDs, but not causally consistent ones.) Could synchronised timestamps serve as transaction IDs?
Only if their uncertainty is handled. Spanner does this: if two intervals do not overlap (A's latest is before B's
earliest), B definitely happened after A. So before a read-write transaction commits, Spanner deliberately
*waits* for as long as the uncertainty interval, so any later reader's interval cannot overlap. To keep that wait short, Google
puts a GPS receiver or atomic clock in each datacentre, keeping uncertainty to about 7 ms. In 2017 this was an active
research area not yet used in mainstream databases outside Google.

## Diagram

Last write wins with slightly skewed clocks drops a write that clearly happened later.

```mermaid
sequenceDiagram
  participant A as Client A
  participant N1 as Node 1 (clock slightly ahead)
  participant N3 as Node 3
  participant N2 as Node 2
  participant B as Client B
  A->>N1: x = 1 (stamped 42.004)
  N1->>N3: replicate x = 1 @ 42.004
  B->>N3: increment x, now 2 (stamped 42.003)
  N1->>N2: x = 1 @ 42.004
  N3->>N2: x = 2 @ 42.003
  Note over N2: keeps x = 1 as "latest": B's increment silently lost
```

## Trade-offs

| Clock | Good for | Not good for |
| --- | --- | --- |
| Time-of-day (wall clock) | Timestamps meaningful to humans and across machines (roughly) | Elapsed time: can jump backwards; ordering events across nodes |
| Monotonic | Timeouts, response times, durations on one machine | Comparing between machines; dates |
| Logical (counters) | Ordering events and causality | Measuring real time |
| TrueTime-style interval | Ordering with known uncertainty (commit-wait) | Needs GPS or atomic clocks to keep the wait short |

## In real systems

- Linux exposes `CLOCK_MONOTONIC` and `CLOCK_BOOTTIME`; Go's `time.Now()` carries a monotonic reading so that
  `time.Since` is safe across wall-clock jumps.
- chrony has largely replaced classic ntpd on Linux, and cloud providers offer local time services (for example Amazon
  Time Sync, with leap-second smearing) to reduce drift and NTP network error.
- CockroachDB and YugabyteDB use hybrid logical clocks and a configured maximum clock offset, and nodes shut themselves
  down if their clock drifts beyond it: the "declare a node with a broken clock dead" advice, automated.

## Pitfalls and misconceptions

- **Measuring durations with the wall clock.** NTP resets and leap seconds make elapsed time wrong or negative.
- **Last write wins with physical timestamps.** Lagging clocks silently drop later writes.
- **Trusting timestamp precision.** Nanosecond digits mean nothing when the uncertainty is tens of milliseconds.
- **Not monitoring clock offset.** Broken clocks cause silent data loss rather than crashes.
- **Trusting device clocks.** Users set them to anything.

## Interview angle

Distinguish time-of-day and monotonic clocks and say which to use for timeouts. Explain why timestamps cannot order
events across nodes (drift, NTP limits, skew compared with network delay), how LWW loses data, and the alternatives:
logical clocks and version vectors, or Spanner's TrueTime with commit-wait backed by GPS and atomic clocks.

## Check yourself

<details><summary>Why is a monotonic clock right for timeouts but useless for comparing events on two machines?</summary>It always moves forward and measures elapsed time accurately on one machine, but its absolute value is arbitrary (for example, time since boot), so values from different machines cannot be compared.</details>

<details><summary>How can last write wins drop a write that clearly happened later?</summary>If the later write's node has a slightly slower clock, it gets an earlier timestamp than the write it follows, so replicas keep the earlier write as "latest" and silently discard the later one. LWW also cannot tell sequential writes from concurrent ones.</details>

<details><summary>Why does Spanner wait before committing a read-write transaction?</summary>TrueTime gives each timestamp an uncertainty interval. By waiting out the interval's width before committing, Spanner ensures that any transaction that could read the data gets a non-overlapping, definitely later interval, so timestamp order matches causal order.</details>

## Read in the book

pp. 287–295 (Unreliable Clocks, Monotonic Versus Time-of-Day Clocks, Clock Synchronization and Accuracy, Relying on
Synchronized Clocks).
