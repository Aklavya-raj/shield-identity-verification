# Model card: Isolation forest

300 random trees that measure how easily a session can be told apart from the rest. **It is trained without labels**, so it finds unusual sessions, not attacks.

- **Use:** A separate experiment. It gives no reason to use it instead of the simple rule.
- **Not for:** deciding about real people, or skipping any compulsory check. A score is only advice.
- **Made:** 31 December 2026, seed 8, scikit-learn 1.10.0
- **Data:** simulated sessions. Train 693 people, validation 231, test 231; nobody in two groups
- **Positive class:** attack, meaning the person at the desk is not the student

| | All inputs | Without reply time |
|---|---|---|
| Settings | trees 300 (not tuned) | trees 300 (not tuned) |
| Size | 300 trees, 52,578 nodes | 300 trees, 56,250 nodes |
| Threshold, 5% validation ceiling (score) | 0.5810 | 0.5989 |
| Threshold, matched to the rule (score) | 0.6306 | 0.6466 |
| ROC-AUC | 0.675 (0.616 to 0.734) | 0.668 (0.605 to 0.731) |
| PR-AUC | 0.371 (0.279 to 0.478) | 0.346 (0.260 to 0.455) |
| Brier score | 0.0654 | 0.0674 |
| False alarms per 100 genuine sessions | 3.9 (58 of 1,475) | 4.1 (61 of 1,475) |
| Borrowed wallets caught | 3 of 75 | 1 of 75 |
| Relayed requests caught | 48 of 57 | 48 of 57 |
| Precision, recall, F1 | 0.468, 0.386, 0.423 | 0.446, 0.371, 0.405 |
| File | `isolation_forest.all.json.gz` | `isolation_forest.context.json.gz` |
| SHA-256, first 16 | `c071ee3a386189a0` | `5b95ac705e0a5ebf` |

Results are for the test people at the 5% validation budget. The simple rule caught 0 of 75 and 48 of 57, with 0.7 false alarms per 100 genuine sessions.

- **Real website logins, without reply time:** 33 of 37 takeovers, 4.8 false alarms per 100 genuine sessions. The simple rule: 33 of 37 and 0.8.
- **Time for one session on an Apple M1:** median 7.912 ms, P95 8.213 ms
- **Weakness:** Its training sessions include 8% attacks, as unlabelled data would. Its chances fit worst, and it is the slowest.

**Limits.** The reply times and attack shares are assumed. Borrowed wallets are mostly missed. Someone travelling looks like an attacker, and nothing here shows whether some groups of students would be flagged more often. See the [guide](../README.md).
