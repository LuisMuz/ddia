## Big idea

Every system has intended and unintended consequences, and many datasets are about people, so engineers share
responsibility for what their systems do. [[predictive-analytics|Predictive analytics]] makes consequential decisions
about individuals, opaquely. It can lock people out of society, codify past discrimination, and create harmful
[[feedback-loop|feedback loops]]. Pervasive behavioural tracking amounts to [[surveillance|surveillance]]: consent is
rarely meaningful, and [[privacy|privacy]] rights pass from individuals to companies. The author asks for a culture shift:
treat users as people, collect and keep less data, and protect it as carefully as the environment.

## Explanation

**Doing the right thing.** The book so far weighed architectures and techniques for reliable, scalable and maintainable
systems. The missing part is purpose: every system is built for some purpose, even just making money, and its
consequences can reach far beyond it. Many datasets describe people's behaviour, interests and identity, and should be
handled with humanity and respect. Codes such as the ACM Software Engineering Code of Ethics exist but are rarely
discussed, applied or enforced, and some engineers and product managers are cavalier about privacy and harm. A technology
is not good or bad in itself; what matters is how it is used and whom it affects, for a search engine as for a gun.
Engineers cannot focus only on the technology and ignore its consequences: ethical reasoning is hard, but too important
to skip.

**Predictive analytics.** Predicting the weather or the spread of disease is one thing; predicting whether a convict
will reoffend, a borrower default or an insurance customer make expensive claims directly affects individual lives.
Payment networks, banks, airlines and employers all want to avoid fraud, bad loans, hijackings and bad hires, and since
a missed opportunity seems cheap and a bad decision expensive, the safe answer is "no". But as algorithmic decisions
spread, someone labelled risky, rightly or wrongly, may collect "no" after "no". Systematic exclusion from jobs, travel,
insurance, housing and financial services has been called *algorithmic prison*. Criminal justice presumes innocence
until proof of guilt, while automated systems can exclude people arbitrarily, without proof and with little chance of
appeal.

**Bias and discrimination.** Algorithms are not inherently better or worse than people, who have biases even when they
try not to, and discrimination can become institutional. Data-driven decisions might be fairer and help people the old
system overlooked. But predictive systems infer the decision rules themselves from data, and the learned patterns are
opaque: we may see a correlation without knowing why. Systematic bias in the input is likely to be learned and
amplified. Anti-discrimination laws forbid using protected traits (ethnicity, age, gender, sexuality, disability,
beliefs), but other features can stand in for them: in segregated neighbourhoods, a postcode or even an IP address
predicts race. Expecting fair output from biased input is absurd, yet often implied, satirized as "machine learning is
like money laundering for bias". Predictive systems extrapolate from the past; if the past was discriminatory, they
codify it. A better future needs moral imagination, which only humans provide. Data and models should be tools, not
masters.

**Responsibility and accountability.** A person who errs can be held accountable and the decision appealed. Who is
accountable when an algorithm errs, a self-driving car crashes, or a credit model discriminates by race or religion? Can
you explain your model's decision to a judge? Credit scores are an old form of data-driven judgement, but they rest on
relevant facts (your own borrowing history), and errors can be corrected, if not easily. Machine-learned scores use far
wider inputs and are far more opaque. A credit score asks "how did you behave in the past?"; predictive analytics asks
"who is similar to you, and how did people like you behave?", which is stereotyping, for example by where you live, a
close proxy for race and class. People in the wrong bucket, or judged on erroneous data, have almost no recourse. And
predictions are statistical: an average life expectancy of 80 does not mean you will die on your 80th birthday, and a
distribution that is right overall can be wrong about individuals. Blind faith in data is not just delusional but
dangerous. We must make algorithms accountable and transparent, avoid reinforcing bias, fix their inevitable mistakes,
and stop data being used to harm people: the same analysis that could target aid can help predatory businesses find
vulnerable people to sell high-cost loans or worthless degrees.

**Feedback loops.** Even recommendation systems raise hard issues: services that are good at predicting what people
want may show them only opinions they already hold, creating echo chambers where stereotypes, misinformation and
polarization grow, already visible in elections. Self-reinforcing [[feedback-loop|feedback loops]] are worse when
predictions affect lives. Employers checking credit scores is an example: a good worker hit by misfortune misses bills,
their score drops, they struggle to find work, unemployment deepens their poverty, their score drops further. It is a
downward spiral of poisonous assumptions dressed in mathematical rigour. Not every loop can be foreseen, but many can
with [[systems-thinking|systems thinking]]: consider the whole system, including the people interacting with it. Does it
amplify existing differences (the rich get richer, the poor poorer) or fight injustice? Even with good intentions, watch
for unintended consequences.

**Privacy and tracking.** Data collection itself raises ethical questions. When a system stores only what users
deliberately enter so it will be processed for them, the user is the customer. When activity is tracked as a side
effect, the service takes on interests of its own that may conflict with the user's. Some tracking serves users:
clicks improve search ranking, "people who liked X also liked Y" helps discovery, and A/B tests improve interfaces. But
if the service is funded by advertising, the advertisers are the real customers. Tracking gets more detailed, analysis
reaches further, and data is kept for a long time to build marketing profiles of each person. The user gets a free
service designed to maximize engagement, and the tracking serves the advertisers. The author calls that relationship
[[surveillance|surveillance]].

**Surveillance.** Try replacing "data" with "surveillance": "our surveillance-driven organization collects real-time
surveillance streams into a surveillance warehouse" (the book even jokes about being *Designing Surveillance-Intensive
Applications*). In making software "eat the world", we have built the largest mass surveillance infrastructure ever.
The Internet of Things is bringing internet-connected microphones into nearly every inhabited space (phones, smart TVs,
voice assistants, baby monitors, even toys), often with terrible security. Totalitarian regimes could only dream of a
microphone in every room and a tracking device in every pocket, yet we adopt them willingly; the difference is that
corporations, not governments, collect the data. Not all collection is surveillance, but viewing it that way clarifies
the relationship. "Nothing to hide" holds only for those aligned with existing power and not at risk of persecution. And
the purpose is not always benign: car insurance priced from in-car trackers and health cover tied to fitness trackers
reach into important parts of life, while analysis can reveal surprisingly intimate things (a smartwatch's motion sensor
can infer what you type, including passwords), and analysis keeps improving.

**Consent and freedom of choice.** "Users chose the service and accepted the privacy policy" is a weak argument:

- Users know little about what data they provide or how it is kept and processed, and privacy policies obscure more than
  they explain, so consent is not meaningful. Derived datasets that combine the whole user base with tracking and
  external sources are exactly what users cannot understand.
- Data about one user often reveals things about people who never agreed to anything.
- The exchange is one-way and asymmetric: no dialogue, no negotiation of what data is given for what service; the
  service sets the terms.
- Opting out is not free. A service regarded as essential for social participation is de facto mandatory, especially
  with network effects (carrying a smartphone, socializing on Facebook, searching with Google), and only the privileged
  can afford the time to read policies and the cost of missing out. For everyone else surveillance is inescapable.

**Privacy and use of data.** "Privacy is dead because people share everything online" misunderstands privacy. Privacy is
not secrecy; it is the freedom to choose what to reveal to whom, a *decision right* over where you sit between secrecy
and transparency in each situation, central to freedom and autonomy. Surveillance does not so much destroy privacy as
transfer it to the data collector ("trust us with your data"). Companies then keep most of what they learn secret,
because revealing it would seem creepy and hurt a business built on knowing more than competitors. Intimate information
surfaces indirectly, for instance as ad targeting for people with a particular illness. Even if no one is reidentified,
users have lost control over disclosing that information: the company exercises their privacy right for profit. Many
companies aim not to *seem* creepy rather than to be less intrusive, and manage even that poorly: a factually correct
reminder can bring back painful memories. Expect data to be wrong, unwanted or inappropriate, and build mechanisms to
handle that; whether something is inappropriate is a human judgement that algorithms ignore unless programmed to respect
human needs. Privacy settings give users some control over what *other users* see, but the service keeps unrestricted
internal access, usually beyond what users can see. Such a large-scale transfer of privacy rights is historically
unprecedented: surveillance used to be manual and costly, and trusted relationships (doctor and patient, lawyer and
client) were governed by ethics and law, whereas internet services amass sensitive data at massive scale without
meaningful consent.

**Data as assets and power.** Behavioural data is sometimes called "data exhaust", as if it were waste being recycled.
Economically it is the reverse: if targeted advertising pays for a service, behavioural data is its core asset, and the
application is a lure to feed more personal information into the surveillance machine, exploiting people's creativity
and relationships. Data brokers, a secretive industry that buys, aggregates, infers and resells personal data, confirm
its value, and startups are valued by their "eyeballs". Because data is valuable, many want it: companies, and
governments through secret deals, coercion, legal compulsion or theft. A bankrupt company's personal data is sold as an
asset, and breaches are frequent. Critics call data a "toxic asset" or "hazardous material". Every collection must weigh
benefits against the risk of the data falling into the wrong hands: criminals, hostile intelligence services, insiders,
future unscrupulous management, or a future regime. "It is poor civic hygiene to install technologies that could someday
facilitate a police state." Knowledge is power, and scrutinizing others while avoiding scrutiny is a major form of power;
technology companies hold much of it, largely outside public oversight.

**Remembering the Industrial Revolution.** The information age invites comparison with the Industrial Revolution, which
brought long-run growth and higher living standards but also dreadful air and water pollution, workers in poor housing
and harsh conditions, and child labour in mines. Safeguards came slowly: environmental regulation, workplace safety, bans
on child labour, food inspections. They raised the cost of business, but society gained hugely, and few would go back.
Bruce Schneier calls data the pollution problem of the information age, and protecting privacy its environmental
challenge: future generations will judge how we handled data collection and misuse.

**Legislation and self-regulation.** The 1995 European Data Protection Directive requires personal data to be collected
for specified, explicit and legitimate purposes and not processed incompatibly with them, and to be adequate, relevant
and not excessive for those purposes ([[purpose-limitation|purpose limitation]] and data minimization). Its effectiveness
online is doubtful, since Big Data's philosophy is the opposite: collect as much as possible, combine datasets, and
explore for unforeseen uses. Updated regulation was being developed (it became the GDPR, in force since 2018). Data-heavy
companies call regulation a burden on innovation, which is partly fair: shared medical data carries privacy risks but
could improve diagnosis and treatment and save lives, so over-regulation has costs, and balancing them is hard. The
author's central ask is a culture shift: stop treating users as metrics to optimize, and treat them as people owed
respect, dignity and agency. Self-regulate collection and processing to keep users' trust, and educate them about how
their data is used. Let people keep control of their own data, like a national park that will be destroyed if no one
protects it (a tragedy of the commons). Ubiquitous surveillance is not inevitable. Concretely: do not keep data forever,
purge it when no longer needed (in tension with immutability, but solvable, as with [[excision|excision]]), and enforce
access control with cryptography, not just policy.

**Chapter summary.** No single tool serves every use case, so applications compose several, and [[batch-processing|batch processing]] and
event streams let changes flow between them. Some systems are systems of record, and indexes, materialized views,
models and summaries are derived from them; asynchronous, loosely coupled derivation keeps problems from spreading.
Dataflows as transformations help applications evolve (rerun new code over all input to rederive output) and recover
from bugs. This mirrors what databases do internally, hence unbundling the database. Derived state can be observed
downstream, all the way to user interfaces that update live and work offline. Strong integrity can be achieved scalably
with asynchronous event processing, end-to-end operation IDs for idempotence, and asynchronous constraint checks, where
clients either wait or proceed and risk an apology. That is more scalable and robust than distributed transactions and
matches how business works. Audits verify integrity and catch corruption. Finally, data can do great good but also
serious harm: hard-to-appeal decisions, discrimination, exploitation, normalized surveillance, exposed intimate details,
breaches and unintended consequences. Engineers carry responsibility for building a world that treats people with
humanity and respect.

## Diagram

A self-reinforcing feedback loop: a prediction changes a person's situation, which worsens the next prediction.

```mermaid
flowchart LR
  M["Misfortune: missed bills"] --> S["Credit score falls"]
  S --> J["Employers reject"]
  J --> P["Poverty deepens"]
  P --> S
```

## Trade-offs

| | User as customer | User as product (ad-funded tracking) |
| --- | --- | --- |
| Data collected | What the user enters for a service | Behaviour tracked as a side effect |
| Whom it serves | The user | Advertisers |
| Retention | As long as the service needs it | Long, to build profiles |
| Privacy decision | The user's | Effectively the company's |

| | Credit score | Predictive analytics score |
| --- | --- | --- |
| Question | How did you behave in the past? | How did people like you behave? |
| Inputs | Your borrowing history | Many signals, often proxies |
| Transparency | Fairly clear; errors correctable | Opaque; little recourse |
| Risk | Errors in the record | Stereotyping, proxy discrimination, feedback loops |

## In real systems

- The GDPR (in force since 2018) builds on the 1995 directive with purpose limitation, data minimization, storage
  limits, rights of access and erasure, and rules on solely automated decisions with significant effects.
- Retention policies and TTLs (Kafka retention, S3 lifecycle rules, database TTL indexes) implement "purge data when it is
  no longer needed".
- Crypto-shredding encrypts each person's data with its own key and deletes the key to erase it, even from immutable logs
  and backups.
- Fairness audits and model cards document a model's inputs, intended uses and performance across groups, so proxy
  discrimination can be found.

## Pitfalls and misconceptions

- **"Technology is neutral, so its uses are not my concern."** Engineers share responsibility for consequences.
- **"The model is fair because it does not use protected attributes."** Proxies such as postcode can encode them.
- **"Users consented in the privacy policy."** Consent without understanding or real choice is not meaningful.
- **"Privacy is dead because people post publicly."** Privacy is the right to choose what to reveal, not secrecy.
- **Keeping all data forever because storage is cheap.** Data is a liability as well as an asset; purge what you do not
  need.

## Interview angle

System design interviews increasingly ask about privacy: be ready to propose data minimization, retention limits,
deletion across logs and backups (for example crypto-shredding), and access control. For ML-backed decisions, discuss
proxy bias, explainability, appeal processes and feedback loops, and how to monitor outcomes across groups.

## Check yourself

<details><summary>How can a model discriminate without using any protected attribute?</summary>Other features act as proxies: in segregated areas a postcode or IP address predicts race. The model learns the bias in its historical data through those proxies and can amplify it.</details>

<details><summary>Why does the author argue that consent to tracking is often not meaningful?</summary>Users do not understand what is collected or how it is combined and used, the terms are set one-sidedly, data about one user reveals others, and opting out of essential services has a real social cost that only the privileged can bear.</details>

<details><summary>What practical steps does the author suggest for engineers?</summary>Treat users as people, not metrics; self-regulate collection and explain data use to users; do not keep data forever but purge it when no longer needed; and enforce access control with cryptographic protocols rather than policy alone.</details>

## Read in the book

pp. 533–544 (Doing the Right Thing: Predictive Analytics, Privacy and Tracking; chapter Summary).
