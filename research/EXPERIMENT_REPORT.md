# Comparison of the four strategies for optional checks

**Research question.** Can SHIELD reduce waiting time and prompts while keeping every mandatory check and comparable error rates?

**Short answer.** Not shown.
- Every mandatory check was kept: no violation in any run.
- Asking only on suspicious visits cut prompts and time a great deal, but **error rates were not comparable**: it let through 60.6% of the attacks made with the student's own wallet, against 0.3% when everyone is checked.
- Ranking by information gain did **exactly** the same as a short hand-written rule, in all 36,703 sessions.
- Information gain per second was **worse**: more prompts, more time and more manual reviews, for the same attacks stopped.

**These are simulated sessions. They say nothing about real students or real attackers.** Times that people take are our assumptions.

## What was compared

After the mandatory checks pass, SHIELD can suggest an optional check: a face photo, or a comparison with the university card. The policy decides which are permitted, and decides the result. The strategies differ only in the order.

| | Strategy | Order in practice |
|---|---|---|
| A | Fixed order | Face, then card |
| B | Hand-written rules | Card, then face if there is no card |
| C | Information gain | Card, then face if there is no card |
| D | Information gain per second | Face, then card |

A failed optional check leads to `REVIEW`, where a person decides. No strategy can cause a grant.

## Method

- **The plan was fixed first.** Thresholds, measures, comparisons and seeds are in `research/experiments/protocol.json`. It was committed (`82d03e7`) before any held-out session was made. Before that commit, one rule for logistic regression was corrected, because its first version dropped every first visit at once.
- **Held-out sessions.** 36,703 simulated sessions that follow 4,315 people from group B of the public login data. Neither the simulator, the estimates nor the thresholds had used them. Phase 8 scored this group's logins once as an outside test, and nothing was chosen from that.
- **Same sessions for all.** Every strategy played every session. What each did is saved session by session.
- **Two operating points, chosen on validation sessions:**
  - *Usual:* suggest a check when the estimated chance of an attack is at least that of an average visit, 8.1%. This is what the service does.
  - *Strict:* the highest level at which at most 10% of wallet attacks were granted on validation. For all four, this means asking on every visit.
- **Intervals** are 95%, from drawing whole people again 2,000 times (500 times for the median and P95). Strategies are compared in pairs on the same draws. Nothing was corrected for making several comparisons.
- **100 repeated trials** of 10,000 new sessions draw both the people and the real account takeovers again.
- **The real service was checked too.** All 186 kinds of visit were played through the running application, with real signatures and rendered faces. Checks asked and decisions were the same as in the replay.

### What is measured and what is assumed

| Part | Basis |
|---|---|
| Decisions of the mandatory checks; computing time | Measured on the real service |
| QR scan, 4.2 s, added to every session | Measured with a test camera |
| Face results | Measured on computer-rendered faces |
| When people return, and from which network and country | Real patterns from a public login dataset |
| How often attacks happen | **Assumed** |
| Time to reply, take a photo or show a card | **Assumed** |
| How often the card check is right | **Assumed** |

### Words used in the tables

| Term | Counted over |
|---|---|
| Wallet attack | Borrowed wallet or relayed request. The mandatory checks pass, so only an optional check can stop it: 2,363 sessions |
| False acceptance | Attacks granted, of all 4,369 attacks or of the wallet attacks |
| False rejection | Genuine sessions denied, of all 32,334 |
| Genuine sent to review | The 30,469 genuine sessions that passed every mandatory check. Not counted as accepted or rejected. In another 759 genuine sessions there was no reply, and they go to review under every strategy. With them, and over all 32,334 genuine sessions, 5.9% becomes 7.9% and 0.6% becomes 2.9% at the usual level. `TABLES.md` gives both |
| Time and prompts | The 30,469 genuine sessions that passed every mandatory check. Time excludes the manual review |

## Results

Full tables with every interval: [`TABLES.md`](results/experiments/TABLES.md).

### Usual level

| Strategy | Wallet attacks granted | Genuine sent to review | Optional prompts per 100 | Extra seconds, mean | Seconds, median / P95 |
|---|---|---|---|---|---|
| A and D | 60.6% (58.5 to 62.5) | 5.9% (5.7 to 6.1) | 28.1 | 3.00 (2.93 to 3.07) | 12.1 / 51.9 |
| B and C | 60.6% (58.5 to 62.5) | 0.6% (0.5 to 0.7) | 15.0 | 2.30 (2.24 to 2.36) | 12.1 / 46.7 |

False acceptance is equal, so this comparison is fair. **D minus C:** 5.3 points more reviews (5.1 to 5.5), 13.1 more prompts per 100 (12.8 to 13.4) and 0.70 more seconds (0.69 to 0.72). The median does not change, because 86% of sessions are not asked anything.

### Strict level

| Strategy | Wallet attacks granted | Genuine sent to review | Optional prompts per 100 | Extra seconds, mean | Seconds, median / P95 |
|---|---|---|---|---|---|
| A and D | 0.3% (0.1 to 0.5) | 42.0% (41.4 to 42.5) | 200 | 21.3 (21.2 to 21.4) | 32.8 / 60.1 |
| B and C | 6.0% (5.0 to 7.0) | 3.0% (2.8 to 3.2) | 103 | 16.1 (16.1 to 16.2) | 27.5 / 54.6 |

**False acceptance differs by 5.7 points here, so neither group is simply better.** A and D stop more attacks because everyone gets two checks, and they send 42% of genuine students to review.

![The four strategies at both levels](results/experiments/strategies.png)

### The same for every strategy

- **Genuine sessions denied:** 3.4%, all with an expired credential or an outdated reference.
- **Repeat requests:** 4.7 per 100 genuine sessions, because the first one ran out. Waiting for those is a large part of the slowest 5%.
- **Attacks without the student's wallet:** all 2,006 were stopped by the mandatory checks.
- **Computing added:** 3.1 ms for each request for advice, of which the ranking is 0.02 ms and the risk estimate 0.01 ms.
- **Mandatory policy violations: 0**, in 32 runs on saved sessions and in 800 runs over the 100 trials.

### Repeated trials

The order of the strategies was the same. Across trials, the share of wallet attacks granted at the usual level ran from 57.0% to 67.7%. That is wider than the interval above, because few real takeovers exist and attackers copy them. The wider range is the fairer one to quote.

## Taking parts away

At the usual level, based on C.

| Version | Wallet attacks granted | Genuine asked | Sent to review | Extra seconds |
|---|---|---|---|---|
| No optional check | 100% | 0% | 0% | 0 |
| Every check, for everyone | 0.3% | 100% | 42.0% | 21.3 |
| **C as built** | 60.6% | 14.1% | 0.6% | 2.3 |
| Checks in random order | 60.6% | 14.1% | 3.2% | 2.7 |
| Signs given to the wrong visits | 86.4% | 16.0% | 1.8% | 2.8 |
| No signs: every visit counts as average | 9.9% | 100% | 2.7% | 16.1 |
| Logistic regression instead of signs | 56.8% | 18.7% | 0.8% | 3.1 |
| Logistic regression, asking about as rarely | 75.6% | 13.8% | 0.4% | 2.2 |

- **The order matters** for reviews: card first is better than random. But a hand-written rule finds that order too.
- **The signs matter.** New network and new country pick out relayed requests: only 9.7% of those are granted.
- **The trained model did not help.** It stopped slightly more attacks by asking more people. Asking about as rarely, it stopped fewer than the two simple signs.

![Taking parts away](results/experiments/ablations.png)

## Negative results

1. **AI ranking added nothing over a hand-written rule.** With two checks available, both always choose the card first.
2. **"Per second" backfires.** It prefers the face check because it is quick, but that check fails 41% of genuine people. The measure counts seconds and uncertainty, not the cost of a wrong review.
3. **Borrowed wallets are not caught.** At the usual level 99.0% are granted, because such a visit looks normal. Only asking everyone finds them.
4. **Phase 9 was too kind to D.** It assumed that a photo's result is known at once, which gave 0.8 extra seconds. The application compares the photo only when it decides, so staff are told to do the card check as well.

## When could D help?

Only if the application showed the photo's result at once. D would then save 1.5 seconds per session with the measured face check and assumed times, and send 5.2 more people per 100 to review. **If a review takes longer than about 29 seconds, D costs more time than it saves.** With a face check that failed only 10% of genuine people, the limit would be about 129 seconds. We have not measured how long a review takes.

## Limits

- **Nearly all prompts at the usual level come from first visits:** 4,078 of 4,284. The simulator never attacks a first visit, so these look wasted here but may not be in real life. A level of 10% would avoid them and look almost free on this data. We did not choose it, because it would only exploit our own simulator.
- **People's times are assumed,** so every number of seconds is too. The direction of D minus C at the usual level does not depend on them, since D does the same checks as C and usually one more.
- **The estimates fit the simulator,** because both come from it. Real estimates would be worse.
- **The attacks are less varied than their number suggests.** Attackers reuse 37 real takeovers.
- **Review is treated as stopping an attack.** A person could still be fooled.
- **Errors of the two checks are independent** in the simulator. In real life they may go together.
- **Advice can come before the holder replies.** In the application an attacker with a copied credential may therefore be asked for a card before being refused. It does not change the decision, and is not counted here.
- Face results come from rendered faces. No real person was tested.
- The what-if table had an error when first run: it ignored changes in the photo's time. It was corrected and has a test. No other result was affected.
- Ablations and what-ifs are exploratory. Only the three comparisons in the plan were fixed beforehand.

## Open questions

1. How long do people really take to reply, have a photo taken and show a card, and how long is a review?
2. Would better signs find a borrowed wallet, such as a PIN or fingerprint on the phone for each request?
3. Would a ranking that counts the cost of a wrong review do better than the hand-written rule once there are more checks?
4. How often does the face check fail for real, consenting people?

## Repeat it

```bash
backend/.venv/bin/python -m research.experiments.compare --check   # every number, about 12 seconds, no login data needed
backend/.venv/bin/python -m research.experiments.live              # the real service, about 10 seconds; needs the face files
backend/.venv/bin/python -m research.experiments.compare           # also the 100 trials, about 2 minutes; needs research/simulation/data/
```

| File | Contents |
|---|---|
| `experiments/protocol.json` | The plan: levels, measures, comparisons, seeds, and checksums of its inputs |
| `experiments/frozen/` | The validation, held-out and earlier test sessions. Columns are explained in `simulation/README.md` |
| `results/experiments/each_session.csv.gz` | What each strategy did in each held-out session. `f` is face, `c` is card |
| `results/experiments/trials.csv`, `live.csv` | Every trial, and every visit to the real service |
| `results/experiments/metrics.json`, `environment.json` | All measures with intervals; versions used |
| `results/simulation/TABLES.md` | Missing values and class sizes of the earlier simulated sessions |

The earlier test people, whom Phase 8 had scored, give the same picture. They are in `TABLES.md` for comparison only.

## Every experiment in this project

| Experiment | Kind | Report | Tables and plots | Raw results | Check, no downloads needed |
|---|---|---|---|---|---|
| ML-KEM-768 messages | Measured | [Report](key_establishment/README.md) | In the report | [results.json](key_establishment/results.json) | `research.key_establishment.experiment`; overwrites the file |
| Face comparison | Measured, rendered faces | [Report](face_comparison/README.md) | In the report | [results.json](face_comparison/results.json) | Needs the pictures: `research/face_comparison/evaluate.py` |
| Simulated sessions | Simulated, from real login patterns | [Report](simulation/README.md) | [Tables](results/simulation/TABLES.md), [classes](results/simulation/classes.png) | [Summary](simulation/simulation_summary.json) | Needs the login data: `research/simulation/simulate.py` |
| Risk models | Simulated | [Report](risk_models/README.md) | [Tables](results/risk_models/TABLES.md), [calibration](results/risk_models/calibration.png), [training](results/risk_models/training_curves.png), [importance](results/risk_models/feature_importance.png) | [metrics.json](results/risk_models/metrics.json), [comparison.csv](results/risk_models/comparison.csv) | `research.risk_models.report --check` |
| Ranking, development run | Simulated | [Report](adaptive/README.md) | [Tables](results/adaptive/TABLES.md) | [metrics.json](results/adaptive/metrics.json) | `research.adaptive.evaluate --check` |
| Computing times | Measured | [Report](benchmarks/README.md) | [Tables](results/benchmarks/TABLES.md), [latency](results/benchmarks/latency.png), [steps](results/benchmarks/session_steps.png), [timing model](results/benchmarks/timing_model.png) | [timings.csv](benchmarks/raw/timings.csv), [memory.csv](benchmarks/raw/memory.csv), [qr_scans.csv](benchmarks/raw/qr_scans.csv) | `research.benchmarks.analyse --check` |
| The four strategies | Simulated | This page | [Tables](results/experiments/TABLES.md), [strategies](results/experiments/strategies.png), [ablations](results/experiments/ablations.png) | [Each session](results/experiments/each_session.csv.gz), [trials.csv](results/experiments/trials.csv), [live.csv](results/experiments/live.csv) | `research.experiments.compare --check` |

Run each with `backend/.venv/bin/python -m`, or without `-m` for a file name. All were repeated on 1 January 2027; see the [completion report](../docs/COMPLETION_REPORT.md).
