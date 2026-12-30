# Model card: Logistic regression

A weighted sum of the inputs. The simplest trained model here, and the only one whose reasons can be read directly.

- **Use:** The one to try first in Phase 9, because it does as well as the others and can be explained. Beside it, always show the simple rule.
- **Not for:** deciding about real people, or skipping any compulsory check. A score is only advice.
- **Made:** 31 December 2026, seed 8, scikit-learn 1.10.0
- **Data:** simulated sessions. Train 693 people, validation 231, test 231; nobody in two groups
- **Positive class:** attack, meaning the person at the desk is not the student

| | All inputs | Without reply time |
|---|---|---|
| Settings | alpha 100.0 | alpha 100.0 |
| Size | 11 parameters | 10 parameters |
| Threshold, 5% validation ceiling (score) | -2.0954 | -2.3936 |
| Threshold, matched to the rule (score) | 0.0903 | 0.7311 |
| ROC-AUC | 0.749 (0.695 to 0.800) | 0.685 (0.625 to 0.746) |
| PR-AUC | 0.490 (0.405 to 0.580) | 0.446 (0.359 to 0.534) |
| Brier score | 0.0534 | 0.0548 |
| False alarms per 100 genuine sessions | 5.2 (77 of 1,475) | 5.2 (77 of 1,475) |
| Borrowed wallets caught | 6 of 75 | 4 of 75 |
| Relayed requests caught | 51 of 57 | 48 of 57 |
| Precision, recall, F1 | 0.425, 0.432, 0.429 | 0.403, 0.394, 0.399 |
| File | `logistic_regression.all.json` | `logistic_regression.context.json` |
| SHA-256, first 16 | `6ca35d3668197a1d` | `b5a0e6bd81fc3c3a` |

Results are for the test people at the 5% validation budget. The simple rule caught 0 of 75 and 48 of 57, with 0.7 false alarms per 100 genuine sessions.

- **Real website logins, without reply time:** 34 of 37 takeovers, 4.2 false alarms per 100 genuine sessions. The simple rule: 33 of 37 and 0.8.
- **Time for one session on an Apple M1:** median 0.015 ms, P95 0.016 ms
- **Relies most on** (ROC-AUC lost when shuffled): `reply_seconds` 0.083, `new_country` 0.029, `new_network` 0.006
- **Weakness:** It cannot learn that two inputs matter only together.

**Limits.** The reply times and attack shares are assumed. Borrowed wallets are mostly missed. Someone travelling looks like an attacker, and nothing here shows whether some groups of students would be flagged more often. See the [guide](../README.md).
