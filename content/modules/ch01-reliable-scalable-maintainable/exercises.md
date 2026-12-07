# Exercises

## Exercise 1: Fan-out on read, on write, and the hybrid

**Goal:** see why the follower distribution, not the tweet rate, is the [[load-parameters|load parameter]] that
matters for timelines.

**Steps:**

1. In Python, generate 10,000 users. Give each a follower count from a heavy-tailed distribution (for example
   `int(random.paretovariate(1.2))`, capped at 9,999) and pick that many random followers.
2. Implement both designs from section 1.3:
   - *fan-out on read*: `post()` appends to a global list; `timeline(u)` merges the latest tweets of everyone `u`
     follows;
   - *fan-out on write*: `post()` pushes the tweet into each follower's timeline list; `timeline(u)` reads one list.
3. Simulate a workload with 60 timeline reads per post (close to Twitter's 2012 ratio). Count *operations*
   (list appends and items scanned), not wall-clock time.
4. Add a hybrid: users above a follower threshold are not fanned out; their tweets are merged in at read time. Try
   thresholds of 100, 1,000 and 5,000.

**Hints:** report total work and the *worst single post*. Sort users by follower count to see who drives the cost.
Keep timelines capped (say, 800 entries) as a real cache would.

<details><summary>Solution outline</summary>

- Fan-out on read does little work per post but a lot per read; with 60 reads per post it loses overall.
- Fan-out on write wins on total work, but its worst single post equals the largest follower count, which with a
  heavy tail is thousands of times the average.
- The hybrid keeps most of the read savings while capping the worst post at the threshold. The right threshold
  depends on the tail of the follower distribution: that is the load parameter.

</details>

## Exercise 2: Percentiles, honest load tests and tail amplification

**Goal:** measure [[response-time|response time]] the way Chapter 1 recommends and watch
[[tail-latency-amplification|tail latency amplification]] happen.

**Steps:**

1. Write a tiny HTTP service (Flask, FastAPI or `http.server`) whose handler sleeps 5 ms, except 1% of requests that
   sleep 200 ms. Limit it to 4 workers.
2. Write two load generators:
   - *closed loop*: send a request, wait for the response, send the next;
   - *open loop*: send requests at a fixed rate (say 400/s) regardless of responses.
   Record client-side response times and compute p50, p95, p99 and p999 for each.
3. Run the open-loop generator against two servers separately. Compute each server's p99, then (a) average the two,
   and (b) merge the raw samples or histograms and compute p99 once. Compare.
4. Write a "frontend" endpoint that calls the slow-sometimes service 20 times in parallel and returns when all
   finish. Measure the frontend's p50 and p99.

**Hints:** use `time.perf_counter()` on the client. `numpy.percentile` is fine for raw samples; the `hdrhistogram`
package lets you merge histograms. Expect queueing in the open-loop run once the service is near capacity.

<details><summary>Solution outline</summary>

- The closed-loop test reports lower percentiles because it never lets a queue form; the open-loop test shows
  [[head-of-line-blocking|head-of-line blocking]] in p99 and p999.
- Averaging two p99s is not the p99 of the combined traffic; merging samples or histograms is.
- With 20 parallel calls and 1% slow calls, about 1 − 0.99²⁰ ≈ 18% of frontend requests include a slow call, so the
  frontend's p95 already sits near 200 ms even though the backend's p95 is about 5 ms.

</details>

## Exercise 3: Break it on purpose

**Goal:** practise [[fault-injection|fault injection]] and self-checking invariants on a small pipeline.

**Steps:**

1. Build a producer → queue → consumer pipeline with `multiprocessing`: the producer writes numbered messages, two
   consumers process them and record the IDs they finished.
2. Add a supervisor that restarts a consumer process if it dies.
3. Add a "chaos" thread that kills a random consumer every few seconds.
4. Add an invariant checker that runs every second: messages produced = messages completed + messages in flight.
   Alert (print loudly) on any mismatch.
5. Run for a few minutes. Then fix whatever the checker catches.

**Hints:** a consumer killed mid-message loses that message unless it is acknowledged only after processing. Think
about what "in flight" means and where it is recorded. Duplicates are possible after a restart; decide whether that
is acceptable.

<details><summary>Solution outline</summary>

- Without acknowledgements, kills silently lose messages, and only the invariant check notices: the chapter's point
  that systems should check their own guarantees while running.
- Acknowledging after processing and redelivering unacknowledged messages fixes loss but introduces duplicates
  (handled properly in Chapter 11).
- The supervisor turns a process crash (a [[fault|fault]]) into a short delay instead of a [[failure|failure]]; the chaos thread
  is what proves it.

</details>
