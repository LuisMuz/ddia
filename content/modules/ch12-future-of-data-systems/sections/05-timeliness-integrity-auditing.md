## Big idea

"Consistency" mixes two requirements. [[timeliness|Timeliness]] means users see up-to-date state, and its violations
fix themselves if you wait. [[integrity|Integrity]] means no corruption, and its violations are permanent. Integrity
matters far more. Dataflow systems separate the two: exactly-once processing preserves integrity without atomic commit,
and many constraints can be checked after the fact and fixed with an apology, so
[[coordination-avoiding-system|coordination-avoiding]] systems can be fast and available yet correct. Because hardware
and software both fail, systems should also continually [[auditing|audit]] themselves: trust, but verify.

## Explanation

**Timeliness and integrity.** Transactions are usually [[linearizability|linearizable]]: once a writer's transaction
commits, every reader sees it. Unbundled stream stages are asynchronous, so a sender does not wait for consumers,
although it can wait for its result on an output stream, as the username check in section 12.4 did. That check is
correct whether or not anyone waits; waiting only tells the sender the result synchronously. So the author splits
consistency in two:

- *[[timeliness|Timeliness]]:* users observe the system in an up-to-date state. A stale replica shows an inconsistent
  state, but only temporarily; waiting and retrying fixes it. Linearizability, the "consistency" of the
  [[cap-theorem|CAP theorem]], is a strong form of timeliness; [[read-after-write-consistency|read-your-writes]] is a
  weaker, still useful one.
- *[[integrity|Integrity]]:* absence of corruption, meaning no lost data and no contradictory or false data. A derived
  dataset must be derived correctly; an index missing records is of little use. Violations are permanent and need
  explicit checking and repair. ACID's "consistency" is usually an application-specific notion of integrity, with
  atomicity and durability as the tools that preserve it.

In slogan form: timeliness violations are "eventual consistency", integrity violations are "perpetual inconsistency".
Integrity is much more important. A card transaction from the last day missing from your statement is normal, because
banks reconcile and settle asynchronously. A statement balance that does not equal the previous balance plus the
transactions, or a charge never paid to the merchant, would be a disaster.

**Correctness of dataflow systems.** ACID transactions provide both timeliness (linearizability) and integrity (atomic
commit), so the distinction rarely matters there. Event-based dataflow decouples them: there is no timeliness guarantee
unless consumers explicitly wait, but integrity is central. [[exactly-once-semantics|Exactly-once semantics]] is an
integrity mechanism, since a lost or doubled event can corrupt the system, so reliable delivery and duplicate
suppression (idempotence) matter. Reliable [[stream-processing|stream processing]] preserves integrity without distributed transactions,
potentially with much better performance and robustness, through four mechanisms:

- represent a write as a single message, written atomically (a natural fit for [[event-sourcing|event sourcing]]);
- derive all other state from it with deterministic functions, much like stored procedures;
- pass a client-generated request ID through every stage, for end-to-end duplicate suppression;
- keep messages immutable and reprocess [[derived-data|derived data]] when needed, which makes bugs recoverable.

**Loosely interpreted constraints.** A traditional uniqueness constraint needs consensus, usually by funnelling a
partition's events through one node, and stream processing cannot avoid that. But many applications can live with weaker
constraints:

- If two people register the same username or book the same seat, apologize to one and ask them to choose again: a
  [[compensating-transaction|compensating transaction]].
- If customers order more than is in stock, order more, apologize for the delay and offer a discount. You need that
  process anyway, for example when a forklift destroys some stock, so a linearizable stock constraint may be unnecessary.
- Airlines and hotels deliberately overbook, expecting no-shows and cancellations, and compensate when demand exceeds
  supply (refunds, upgrades, a room at another hotel). Cancelled flights from weather or strikes need the same
  processes; recovery is part of normal business.
- A bank lets you overdraw, charges a fee and asks you to repay, and bounds its risk with a daily withdrawal limit.

The cost of an apology varies but is often low: you cannot unsend an email, but you can send a correction; a double
card charge can be refunded for the fees and a complaint. Whether it is acceptable is a business decision. If it is,
checking every constraint before writing is needlessly strict: write optimistically and check afterwards, still
validating before anything expensive to undo. These applications still need integrity (no lost reservations, no
mismatched credits and debits), but not timeliness in enforcing the constraint, much like
[[conflict-resolution|conflict resolution]].

**Coordination-avoiding data systems.** Two observations combine:

1. Dataflow systems keep integrity on derived data without atomic commit, linearizability or synchronous
   cross-partition coordination.
2. Strict constraints need timeliness and coordination, but many applications are fine with loose constraints that are
   temporarily violated and fixed later, as long as integrity holds throughout.

So dataflow systems can serve many applications without coordination while keeping strong integrity, and such
[[coordination-avoiding-system|coordination-avoiding systems]] perform better and tolerate faults better. They can run
across datacentres as [[multi-leader-replication|multi-leader]] systems replicating asynchronously, each region working
independently: weak timeliness (no linearizability without coordination) but strong integrity. Serializable
transactions remain useful at small scope for maintaining derived state, and XA is not needed. Coordination can still be
added where it matters, such as strict checks before an irreversible operation, without every part of the application
paying for it. Coordination reduces apologies for inconsistencies but may reduce performance and availability, and so
increase apologies for outages. You cannot reach zero apologies; find the sweet spot between too many inconsistencies
and too many outages.

**Trust, but verify.** All this assumes a [[system-model|system model]]: processes crash, power fails, networks delay
or drop messages, but data survives `fsync`, memory is not corrupted, and the CPU multiplies correctly. Those
assumptions are usually true, but faults are really a matter of probability, not a binary of possible and impossible.
Data rots on disk, network corruption sometimes slips past TCP checksums, and the author once received client crash
reports explainable only by random bit flips in memory. With enough devices, unlikely things happen. Some memory access
patterns can flip bits even in healthy memory (*rowhammer*), which can break operating system security. Bit flips are
still very rare on modern hardware, but not impossible.

**Integrity despite software bugs.** Software bugs escape network, memory and filesystem checksums. Even MySQL and
PostgreSQL, mature and heavily tested, have had bugs: MySQL failing to maintain a uniqueness constraint, and PostgreSQL's
serializable isolation showing write skew. Application code gets far less review and testing, so assume many more bugs;
many applications do not even use foreign key or uniqueness constraints properly. ACID consistency assumes the database
starts consistent and each transaction preserves that, which only holds if transactions are bug-free. Using a weak
isolation level unsafely, for example, voids the guarantee.

**Don't blindly trust what they promise.** Since corruption will happen sooner or later, you need a way to detect it,
fix it and trace its cause. Checking data integrity is [[auditing|auditing]]. Finance values it because everyone knows
mistakes happen. Mature systems manage unlikely risks too: [[distributed-filesystem|HDFS]] and Amazon S3 do not fully trust disks, and continually
read back files, compare them with replicas, and move them between disks to catch silent corruption. To be sure data is
still there, read it and check. Likewise, test restoring from backups occasionally, or you may find a broken backup only
after losing data.

**A culture of verification.** HDFS and S3 assume disks work most of the time, not always. Few systems audit themselves
continually; many treat their guarantees as absolute. The author hopes for more self-validating systems and worries that
ACID culture taught us to trust technology blindly and skip auditability, since transactions worked well enough. Then
NoSQL normalized weaker guarantees and less mature storage spread, yet without audit mechanisms we kept building on
blind trust, which had become more dangerous.

**Designing for auditability.** After a transaction mutates several objects, it is hard to tell what it meant: even
captured transaction logs show inserts, updates and deletes, not why, and the application logic that decided them was
transient. Event-based systems do better. With event sourcing, user input is one immutable event and every state update
is derived from it, deterministically and repeatably: the same events through the same code give the same state.
Explicit dataflow makes data provenance clear, so integrity checks become feasible: hash the event log to detect
corrupted storage, and rerun the batch and stream processors (or a redundant derivation in parallel) to check derived
state. Deterministic dataflow also makes debugging easier, with the ability to reproduce exactly what led to an
unexpected event, a kind of time-travel debugging.

**The end-to-end argument again.** If no component can be fully trusted, check data integrity periodically, or you will
learn about corruption only after it has caused downstream damage, when it is harder and costlier to trace. Check end to
end: the more systems a check covers, the fewer places corruption can hide, and checking a whole derived pipeline
implicitly checks every disk, network, service and algorithm along it. Continuous end-to-end checks give confidence to
move faster, like automated tests: bugs are found quickly, changes and new storage technologies are less risky, and an
application can evolve.

**Tools for auditable data systems.** Few systems make auditability a priority. Some applications log changes to an
audit table, but keeping the audit log and the database state consistent is hard. Periodically signing a transaction
log with a hardware security module makes it tamper-evident but does not prove the right transactions went in.
Cryptographic tools could prove integrity robustly against hardware faults, bugs and even malicious actors.
Cryptocurrencies and distributed ledgers (Bitcoin, Ethereum, Ripple, Stellar) explore this. From a data systems view they
are distributed databases whose replicas are run by mutually untrusting organizations, continually check each other's
integrity, and use consensus to agree on transactions. The author is sceptical of their
[[byzantine-fault|Byzantine fault]] tolerance, finds proof of work extraordinarily wasteful, and notes Bitcoin's low
throughput (for political and economic more than technical reasons), but finds the integrity checking interesting.
Cryptographic auditing often uses [[merkle-tree|Merkle trees]], trees of hashes that efficiently prove a record is in a
dataset. Certificate transparency uses them to check TLS certificates. Such algorithms may spread to data systems
generally, once they scale and their performance cost is kept low.

## Diagram

Two halves of "consistency": stream systems give up guaranteed timeliness but keep integrity.

```mermaid
flowchart LR
  T["Timeliness violated: stale read"] -- "wait and retry" --> OK["Resolved"]
  I["Integrity violated: corruption"] -- "audit and repair" --> FX["Explicit fix needed"]
```

## Trade-offs

| | Timeliness | Integrity |
| --- | --- | --- |
| Means | Users see up-to-date state | No lost, contradictory or false data |
| Violation | Temporary ("eventual consistency") | Permanent ("perpetual inconsistency") |
| Fix | Wait and retry | Detect, repair, trace the cause |
| Provided by | Linearizability, read-your-writes | Atomicity, durability, exactly-once, idempotence |
| In dataflow systems | Only if consumers wait | Central |

| | Strict, coordinated constraint | Loose constraint with compensation |
| --- | --- | --- |
| Enforcement | Before the write, synchronously | After the write, asynchronously |
| Cost | Coordination, lower availability | Occasional apology or compensation |
| Fits | Irreversible actions | Overbooking, stock, usernames |

## In real systems

- HDFS's block scanner and S3's background integrity checks reread stored data and repair it from replicas.
- ZFS and Btrfs keep checksums for every block and scrub disks periodically to find silent corruption.
- Certificate Transparency logs, Git commit hashes and many ledger databases use Merkle trees or hash chains to make
  tampering detectable.
- Airlines overbook, and e-commerce sites accept orders before final stock checks, handling the rare shortfall with
  apologies and refunds.

## Pitfalls and misconceptions

- **Treating "consistency" as one property.** Ask separately how stale reads may be and whether data can be corrupted.
- **Coordinating everything to avoid every apology.** The resulting outages cause apologies too.
- **Trusting guarantees as absolute.** Hardware and mature databases both fail rarely; check.
- **Never testing restores.** An unverified backup may be broken when you need it.
- **Auditing only the database.** End-to-end checks over whole pipelines catch more.

## Interview angle

Distinguish timeliness from integrity with an example, and explain why stream systems can keep integrity without
atomic commit. Discuss when constraints can be enforced after the fact with compensation, and the idea of
coordination-avoiding systems across datacentres. Be ready to argue for continuous auditing and to describe how
deterministic dataflow and Merkle trees make data auditable.

## Check yourself

<details><summary>What is the difference between timeliness and integrity?</summary>Timeliness means users see up-to-date state; violations are temporary and fixed by waiting. Integrity means no lost, contradictory or false data; violations are permanent and need explicit repair.</details>

<details><summary>Why might an online shop not need a linearizable stock constraint?</summary>It already needs an apology process for stock that disappears for other reasons. If overselling occasionally is cheap to fix (order more, apologize, offer a discount), checking after the fact avoids coordination while integrity (no lost orders or money) is preserved.</details>

<details><summary>How does event sourcing make a system easier to audit?</summary>Each input is one immutable event and derived state comes from deterministic code, so you can hash the log to detect corruption, rerun the derivation to check derived state, and reproduce what led to any outcome.</details>

## Read in the book

pp. 524–533 (Timeliness and Integrity; Trust, but Verify).
