# Phase 9: the four strategies on simulated validation sessions

**A development run, not the final comparison.** The sessions are simulated, the times are provisional and no strategy is claimed to be better. Made by `research/adaptive/evaluate.py`.

1,938 sessions of 231 people. 1,639 genuine sessions passed every required check. Extra checks are suggested from an estimated 8.1% chance of an attack. Policy `records_desk-3.6b4d114d`.

## For reference

| Strategy | Genuine sessions asked | Prompts per 100 genuine | Extra seconds, mean / P95 (provisional) | Genuine sent to review | Borrowed wallets caught | Relayed requests caught |
|---|---|---|---|---|---|---|
| No optional check | 0 | 0.0 | 0.0 / 0.0 | 0 | 0 of 70 | 0 of 52 |
| Every permitted check, for everyone | 1639 | 217.9 | 27.32 / 59.06 | 707 | 70 of 70 | 52 of 52 |

## Starting estimate from the simple rule

| Strategy | Genuine sessions asked | Prompts per 100 genuine | Extra seconds, mean / P95 (provisional) | Genuine sent to review | Borrowed wallets caught | Relayed requests caught |
|---|---|---|---|---|---|---|
| Fixed order | 223 | 14.1 | 0.82 / 6.0 | 96 | 0 of 70 | 34 of 52 |
| Hand-written rules | 223 | 14.3 | 2.3 / 17.94 | 3 | 0 of 70 | 34 of 52 |
| Information gain | 223 | 14.1 | 2.24 / 17.51 | 3 | 0 of 70 | 34 of 52 |
| Information gain per second | 223 | 14.1 | 0.82 / 6.0 | 96 | 0 of 70 | 34 of 52 |

## Starting estimate from logistic regression, without reply time

| Strategy | Genuine sessions asked | Prompts per 100 genuine | Extra seconds, mean / P95 (provisional) | Genuine sent to review | Borrowed wallets caught | Relayed requests caught |
|---|---|---|---|---|---|---|
| Fixed order | 312 | 19.8 | 1.16 / 6.48 | 134 | 5 of 70 | 37 of 52 |
| Hand-written rules | 312 | 20.0 | 3.19 / 19.78 | 3 | 5 of 70 | 37 of 52 |
| Information gain | 312 | 19.7 | 3.12 / 19.55 | 3 | 5 of 70 | 37 of 52 |
| Information gain per second | 312 | 19.8 | 1.16 / 6.48 | 134 | 5 of 70 | 37 of 52 |

## Required checks

177 sessions had a failed or missing required check. In all 10 runs: grants without every required check: **0**; optional checks asked after a required one did not pass: **0**.
