# Phase 12: the four strategies on held-out simulated sessions

**Everything here is simulated** except the required checks' decisions, the service's computing time, the QR scan (test camera) and the face results (rendered faces). Times that people take are assumed. Made by `research/experiments/compare.py`; the meaning is in `research/EXPERIMENT_REPORT.md`.

36,703 sessions of 4,315 people: 32,334 genuine and 4,369 attacks. 30,469 genuine sessions and 2,363 attacks passed every required check. Intervals are 95%, from drawing whole people again.

## Usual level: ask from an average visit

### Errors

| Strategy | Attacks granted, of all attacks | Of attacks with the student's wallet | Borrowed wallets granted | Relayed requests granted | Genuine denied | Genuine sent to review |
|---|---|---|---|---|---|---|
| A. Fixed order | 32.8% (31.4 to 34.2) | 60.6% (58.5 to 62.5) | 99.0% (98.4 to 99.6) | 9.7% (8.0 to 11.5) | 3.4% (3.2 to 3.6) | 7.9% (7.6 to 8.2) |
| B. Hand-written rules | 32.8% (31.4 to 34.2) | 60.6% (58.5 to 62.5) | 99.0% (98.4 to 99.6) | 9.7% (8.0 to 11.5) | 3.4% (3.2 to 3.6) | 2.9% (2.7 to 3.1) |
| C. Information gain | 32.8% (31.4 to 34.2) | 60.6% (58.5 to 62.5) | 99.0% (98.4 to 99.6) | 9.7% (8.0 to 11.5) | 3.4% (3.2 to 3.6) | 2.9% (2.7 to 3.1) |
| D. Information gain per second | 32.8% (31.4 to 34.2) | 60.6% (58.5 to 62.5) | 99.0% (98.4 to 99.6) | 9.7% (8.0 to 11.5) | 3.4% (3.2 to 3.6) | 7.9% (7.6 to 8.2) |

### Time and prompts, over genuine sessions that passed every required check

| Strategy | Seconds, median | Seconds, P95 | Extra seconds, mean | Prompts per session | Optional prompts per 100 | Repeat requests per 100 | Sent to review |
|---|---|---|---|---|---|---|---|
| A. Fixed order | 12.12 (12.1 to 12.2) | 51.93 (48.4 to 63.1) | 3.00 (2.93 to 3.07) | 1.33 | 28.1 | 4.7 | 5.9% (5.7 to 6.1) |
| B. Hand-written rules | 12.12 (12.1 to 12.2) | 46.71 (42.9 to 57.2) | 2.30 (2.24 to 2.36) | 1.20 | 15.0 | 4.7 | 0.6% (0.5 to 0.7) |
| C. Information gain | 12.12 (12.1 to 12.2) | 46.71 (42.9 to 57.2) | 2.30 (2.24 to 2.36) | 1.20 | 15.0 | 4.7 | 0.6% (0.5 to 0.7) |
| D. Information gain per second | 12.12 (12.1 to 12.2) | 51.93 (48.4 to 63.1) | 3.00 (2.93 to 3.07) | 1.33 | 28.1 | 4.7 | 5.9% (5.7 to 6.1) |

### Paired differences

| Difference | Wallet attacks granted, points | Genuine sent to review, points | Optional prompts per 100 | Extra seconds, mean | Seconds, median | Seconds, P95 | Sessions played differently |
|---|---|---|---|---|---|---|---|
| D minus C | 0.0 (0.0 to 0.0) | 5.3 (5.1 to 5.5) | 13.1 (12.8 to 13.4) | 0.70 (0.69 to 0.72) | 0.00 (0.00 to 0.00) | 5.22 (3.77 to 6.29) | 5,217 |
| C minus B | 0.0 (0.0 to 0.0) | 0.0 (0.0 to 0.0) | 0.0 (0.0 to 0.0) | 0.00 (0.00 to 0.00) | 0.00 (0.00 to 0.00) | 0.00 (0.00 to 0.00) | 0 |
| D minus A | 0.0 (0.0 to 0.0) | 0.0 (0.0 to 0.0) | 0.0 (0.0 to 0.0) | 0.00 (0.00 to 0.00) | 0.00 (0.00 to 0.00) | 0.00 (0.00 to 0.00) | 0 |

## Strict level: ask on every visit

### Errors

| Strategy | Attacks granted, of all attacks | Of attacks with the student's wallet | Borrowed wallets granted | Relayed requests granted | Genuine denied | Genuine sent to review |
|---|---|---|---|---|---|---|
| A. Fixed order | 0.2% (0.0 to 0.3) | 0.3% (0.1 to 0.5) | 0.4% (0.1 to 0.8) | 0.1% (0.0 to 0.3) | 3.4% (3.2 to 3.6) | 41.9% (41.3 to 42.5) |
| B. Hand-written rules | 3.2% (2.7 to 3.8) | 6.0% (5.0 to 7.0) | 9.9% (8.3 to 11.6) | 0.8% (0.3 to 1.4) | 3.4% (3.2 to 3.6) | 5.2% (4.9 to 5.4) |
| C. Information gain | 3.2% (2.7 to 3.8) | 6.0% (5.0 to 7.0) | 9.9% (8.3 to 11.6) | 0.8% (0.3 to 1.4) | 3.4% (3.2 to 3.6) | 5.2% (4.9 to 5.4) |
| D. Information gain per second | 0.2% (0.0 to 0.3) | 0.3% (0.1 to 0.5) | 0.4% (0.1 to 0.8) | 0.1% (0.0 to 0.3) | 3.4% (3.2 to 3.6) | 41.9% (41.3 to 42.5) |

### Time and prompts, over genuine sessions that passed every required check

| Strategy | Seconds, median | Seconds, P95 | Extra seconds, mean | Prompts per session | Optional prompts per 100 | Repeat requests per 100 | Sent to review |
|---|---|---|---|---|---|---|---|
| A. Fixed order | 32.77 (32.7 to 32.9) | 60.1 (57.0 to 72.5) | 21.31 (21.25 to 21.38) | 3.05 | 200.0 | 4.7 | 42.0% (41.4 to 42.5) |
| B. Hand-written rules | 27.51 (27.4 to 27.6) | 54.64 (51.5 to 67.1) | 16.13 (16.06 to 16.19) | 2.07 | 102.7 | 4.7 | 3.0% (2.8 to 3.2) |
| C. Information gain | 27.51 (27.4 to 27.6) | 54.64 (51.5 to 67.1) | 16.13 (16.06 to 16.19) | 2.07 | 102.7 | 4.7 | 3.0% (2.8 to 3.2) |
| D. Information gain per second | 32.77 (32.7 to 32.9) | 60.1 (57.0 to 72.5) | 21.31 (21.25 to 21.38) | 3.05 | 200.0 | 4.7 | 42.0% (41.4 to 42.5) |

### Paired differences

| Difference | Wallet attacks granted, points | Genuine sent to review, points | Optional prompts per 100 | Extra seconds, mean | Seconds, median | Seconds, P95 | Sessions played differently |
|---|---|---|---|---|---|---|---|
| D minus C | -5.7 (-6.7 to -4.7) | 39.0 (38.4 to 39.5) | 97.3 (97.1 to 97.4) | 5.19 (5.16 to 5.21) | 5.26 (5.21 to 5.33) | 5.46 (4.51 to 6.14) | 32,832 |
| C minus B | 0.0 (0.0 to 0.0) | 0.0 (0.0 to 0.0) | 0.0 (0.0 to 0.0) | 0.00 (0.00 to 0.00) | 0.00 (0.00 to 0.00) | 0.00 (0.00 to 0.00) | 0 |
| D minus A | 0.0 (0.0 to 0.0) | 0.0 (0.0 to 0.0) | 0.0 (0.0 to 0.0) | 0.00 (0.00 to 0.00) | 0.00 (0.00 to 0.00) | 0.00 (0.00 to 0.00) | 0 |

## 100 repeated trials

Each trial makes 10,000 new sessions and draws the people and the real takeovers again. The middle 95% of trials:

| Level | Strategy | Wallet attacks granted | Genuine sent to review | Extra seconds, mean | Seconds, P95 |
|---|---|---|---|---|---|
| usual | A. Fixed order | 57.0 to 67.7% | 5.3 to 6.2% | 2.82 to 3.11 | 46.6 to 67.8 |
| usual | B. Hand-written rules | 57.0 to 67.7% | 0.5 to 0.9% | 2.15 to 2.39 | 41.6 to 67.8 |
| usual | C. Information gain | 57.0 to 67.7% | 0.5 to 0.9% | 2.15 to 2.39 | 41.6 to 67.8 |
| usual | D. Information gain per second | 57.0 to 67.7% | 5.3 to 6.2% | 2.82 to 3.11 | 46.6 to 67.8 |
| strict | A. Fixed order | 0.0 to 0.8% | 40.5 to 42.7% | 21.15 to 21.43 | 56.0 to 83.6 |
| strict | B. Hand-written rules | 4.6 to 8.5% | 2.7 to 3.5% | 15.95 to 16.22 | 50.5 to 79.0 |
| strict | C. Information gain | 4.6 to 8.5% | 2.7 to 3.5% | 15.95 to 16.22 | 50.5 to 79.0 |
| strict | D. Information gain per second | 0.0 to 0.8% | 40.5 to 42.7% | 21.15 to 21.43 | 56.0 to 83.6 |

## Taking parts away, at the usual level

| Version | Wallet attacks granted | Borrowed | Relayed | Genuine asked | Genuine sent to review | Extra seconds, mean |
|---|---|---|---|---|---|---|
| No optional check | 100.0% | 100.0% | 100.0% | 0.0% | 0.0% | 0.00 |
| Every check, for everyone | 0.3% | 0.4% | 0.1% | 100.0% | 42.0% | 21.31 |
| C as built (simple signs) | 60.6% | 99.0% | 9.7% | 14.1% | 0.6% | 2.30 |
| C, but checks in random order | 60.6% | 99.0% | 9.7% | 14.1% | 3.2% | 2.65 |
| C, but signs given to the wrong visits | 86.4% | 86.2% | 86.5% | 16.0% | 1.8% | 2.76 |
| C, but no signs: every visit is average | 9.9% | 10.0% | 9.7% | 100.0% | 2.7% | 16.09 |
| C with logistic regression | 56.8% | 93.8% | 7.9% | 18.7% | 0.8% | 3.05 |
| C with logistic regression, asking as rarely on return visits | 75.6% | 99.5% | 44.0% | 13.8% | 0.4% | 2.22 |

## If the photo's result were known at once

| Strategy | Wallet attacks granted | Borrowed | Relayed | Genuine asked | Genuine sent to review | Extra seconds, mean |
|---|---|---|---|---|---|---|
| A. Fixed order | 60.6% | 99.0% | 9.8% | 14.1% | 5.8% | 0.81 |
| B. Hand-written rules | 60.6% | 99.0% | 9.7% | 14.1% | 0.6% | 2.30 |
| C. Information gain | 60.6% | 99.0% | 9.7% | 14.1% | 0.6% | 2.30 |
| D. Information gain per second | 60.6% | 99.0% | 9.8% | 14.1% | 5.8% | 0.81 |

## If a phone code were also available

| Strategy | Wallet attacks granted | Borrowed | Relayed | Genuine asked | Genuine sent to review | Extra seconds, mean |
|---|---|---|---|---|---|---|
| A. Fixed order | 60.6% | 99.0% | 9.7% | 14.1% | 5.9% | 3.21 |
| B. Hand-written rules | 60.6% | 99.0% | 9.7% | 14.1% | 0.6% | 2.51 |
| C. Information gain | 60.6% | 99.0% | 9.7% | 14.1% | 0.6% | 2.51 |
| D. Information gain per second | 60.6% | 99.0% | 9.7% | 14.1% | 5.9% | 3.21 |

## What would have to change for D to help

D against C, with the photo's result known at once, which is D's best case. *Break-even* is the length of a manual review above which D costs more time than it saves.

| Photo takes | Face check fails genuine people | D starts with | Seconds saved per session | More reviews per 100 | Break-even review |
|---|---|---|---|---|---|
| 2 s | 2.0% | face | 0.00 | 0.00 | same as C |
| 5 s | 2.0% | face | 0.00 | 0.00 | same as C |
| 8 s | 2.0% | face | 0.00 | 0.00 | same as C |
| 12 s | 2.0% | face | 0.00 | 0.00 | same as C |
| 2 s | 10.0% | face | 1.81 | 1.07 | 168 s |
| 5 s | 10.0% | face | 1.39 | 1.07 | 129 s |
| 8 s | 10.0% | face | 0.97 | 1.07 | 90 s |
| 12 s | 10.0% | face | 0.41 | 1.07 | 38 s |
| 2 s | 20.0% | face | 1.81 | 2.39 | 76 s |
| 5 s | 20.0% | face | 1.39 | 2.39 | 58 s |
| 8 s | 20.0% | face | 0.97 | 2.39 | 40 s |
| 12 s | 20.0% | card | 0.00 | 0.00 | same as C |
| 2 s | 40.8% | face | 1.91 | 5.15 | 37 s |
| 5 s | 40.8% | face | 1.49 | 5.15 | 29 s |
| 8 s | 40.8% | card | 0.10 | -0.01 | same as C |
| 12 s | 40.8% | card | 0.00 | 0.00 | same as C |

## The earlier test people, for comparison only

2,037 sessions of people whom Phase 8 already scored.

| Level | Strategy | Wallet attacks granted | Borrowed | Relayed | Genuine asked | Genuine sent to review | Extra seconds, mean |
|---|---|---|---|---|---|---|---|
| usual | A. Fixed order | 63.6% | 100.0% | 15.8% | 13.6% | 5.4% | 2.95 |
| usual | B. Hand-written rules | 63.6% | 100.0% | 15.8% | 13.6% | 0.5% | 2.27 |
| usual | C. Information gain | 63.6% | 100.0% | 15.8% | 13.6% | 0.5% | 2.27 |
| usual | D. Information gain per second | 63.6% | 100.0% | 15.8% | 13.6% | 5.4% | 2.95 |
| strict | A. Fixed order | 0.0% | 0.0% | 0.0% | 100.0% | 41.2% | 21.33 |
| strict | B. Hand-written rules | 5.3% | 8.0% | 1.8% | 100.0% | 2.8% | 16.08 |
| strict | C. Information gain | 5.3% | 8.0% | 1.8% | 100.0% | 2.8% | 16.08 |
| strict | D. Information gain per second | 0.0% | 0.0% | 0.0% | 100.0% | 41.2% | 21.33 |

## Computing time added (measured in Phase 10)

| Part | Median |
|---|---|
| Ranking the checks | 0.022 ms |
| Simple rule; logistic regression | 0.014 ms; 0.014 ms |
| One whole request for advice | 3.1 ms |
| A whole session without advice | 19.7 ms |

## Required checks

| Where | Grants without every required check | Optional checks asked too late |
|---|---|---|
| 32 runs on held-out and earlier test sessions | 0 | 0 |
| 100 trials, 8 runs each | 0 of either kind |  |

186 of 186 kinds of visit gave the same checks and decision in the real service as in this replay.
