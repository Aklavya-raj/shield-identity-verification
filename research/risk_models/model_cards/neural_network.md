# Model card: Neural network

A small feed-forward network with ReLU and 10% dropout, trained with AdamW.

- **Use:** Comparison only. It is no better than logistic regression here and the hardest to explain.
- **Not for:** deciding about real people, or skipping any compulsory check. A score is only advice.
- **Made:** 31 December 2026, seed 8, PyTorch 2.16.0
- **Data:** simulated sessions. Train 693 people, validation 231, test 231; nobody in two groups
- **Positive class:** attack, meaning the person at the desk is not the student

| | All inputs | Without reply time |
|---|---|---|
| Settings | hidden [16], epochs 60 | hidden [32, 16], epochs 10 |
| Size | 193 parameters | 865 parameters |
| Threshold, 5% validation ceiling (score) | -1.8369 | -2.2404 |
| Threshold, matched to the rule (score) | 0.3147 | 0.5309 |
| ROC-AUC | 0.751 (0.702 to 0.800) | 0.698 (0.637 to 0.754) |
| PR-AUC | 0.490 (0.406 to 0.577) | 0.416 (0.317 to 0.528) |
| Brier score | 0.0533 | 0.0551 |
| False alarms per 100 genuine sessions | 5.3 (78 of 1,475) | 4.1 (60 of 1,475) |
| Borrowed wallets caught | 9 of 75 | 6 of 75 |
| Relayed requests caught | 50 of 57 | 48 of 57 |
| Precision, recall, F1 | 0.431, 0.447, 0.439 | 0.474, 0.409, 0.439 |
| File | `neural_network.all.json` | `neural_network.context.json` |
| SHA-256, first 16 | `9f540add737157a6` | `0be25ee824ba7c10` |

Results are for the test people at the 5% validation budget. The simple rule caught 0 of 75 and 48 of 57, with 0.7 false alarms per 100 genuine sessions.

- **Real website logins, without reply time:** 33 of 37 takeovers, 4.2 false alarms per 100 genuine sessions. The simple rule: 33 of 37 and 0.8.
- **Time for one session on an Apple M1:** median 0.018 ms, P95 0.018 ms
- **Relies most on** (ROC-AUC lost when shuffled): `reply_seconds` 0.080, `new_country` 0.037, `hour_cos` 0.007
- **Weakness:** Its false alarm rate moved most between validation and test people when the reply time was left out.

**Limits.** The reply times and attack shares are assumed. Borrowed wallets are mostly missed. Someone travelling looks like an attacker, and nothing here shows whether some groups of students would be flagged more often. See the [guide](../README.md).
