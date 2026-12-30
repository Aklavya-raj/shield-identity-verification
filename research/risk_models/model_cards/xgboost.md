# Model card: XGBoost

Many small decision trees, each correcting the ones before.

- **Use:** Comparison only. It is no better than logistic regression here and harder to explain.
- **Not for:** deciding about real people, or skipping any compulsory check. A score is only advice.
- **Made:** 31 December 2026, seed 8, XGBoost 3.5.0
- **Data:** simulated sessions. Train 693 people, validation 231, test 231; nobody in two groups
- **Positive class:** attack, meaning the person at the desk is not the student

| | All inputs | Without reply time |
|---|---|---|
| Settings | trees 50, depth 2 | trees 100, depth 2 |
| Size | 50 trees, 344 nodes | 100 trees, 680 nodes |
| Threshold, 5% validation ceiling (score) | -2.2050 | -2.3565 |
| Threshold, matched to the rule (score) | -0.4892 | 0.3422 |
| ROC-AUC | 0.754 (0.700 to 0.806) | 0.694 (0.634 to 0.752) |
| PR-AUC | 0.486 (0.398 to 0.574) | 0.427 (0.340 to 0.515) |
| Brier score | 0.0534 | 0.0548 |
| False alarms per 100 genuine sessions | 5.1 (75 of 1,475) | 4.9 (72 of 1,475) |
| Borrowed wallets caught | 8 of 75 | 4 of 75 |
| Relayed requests caught | 51 of 57 | 48 of 57 |
| Precision, recall, F1 | 0.440, 0.447, 0.444 | 0.419, 0.394, 0.406 |
| File | `xgboost.all.json` | `xgboost.context.json` |
| SHA-256, first 16 | `91d30de2597a2514` | `1ff1c760c777786b` |

Results are for the test people at the 5% validation budget. The simple rule caught 0 of 75 and 48 of 57, with 0.7 false alarms per 100 genuine sessions.

- **Real website logins, without reply time:** 34 of 37 takeovers, 4.3 false alarms per 100 genuine sessions. The simple rule: 33 of 37 and 0.8.
- **Time for one session on an Apple M1:** median 0.058 ms, P95 0.064 ms
- **Relies most on** (ROC-AUC lost when shuffled): `reply_seconds` 0.080, `new_country` 0.040, `days_since_last` 0.008
- **Weakness:** With all inputs, its chances fit slightly worse than those of the other two supervised models.

**Limits.** The reply times and attack shares are assumed. Borrowed wallets are mostly missed. Someone travelling looks like an attacker, and nothing here shows whether some groups of students would be flagged more often. See the [guide](../README.md).
