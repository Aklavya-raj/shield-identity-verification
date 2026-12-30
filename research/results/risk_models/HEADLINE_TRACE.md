# Headline numbers, one row at a time

Made by `review.py` from `protocol.json` and `metrics.json`; do not edit. Simulated test sessions. Every threshold was selected on validation labels and applied unchanged. 5% is a ceiling on the validation sessions, not a promise about new ones.

**The matched thresholds were frozen before the final run, but that comparison was added after the test people had been used for earlier runs.**

Differences are net: attacks caught by the model but not the rule, minus the reverse. The saved outputs do not hold the two parts separately. Counts are sessions, not people.

## All inputs

| Model | Operating point | Threshold (score) | Genuine flagged | Attacks caught | Borrowed | Relayed | Net genuine vs rule | Net attacks vs rule |
|---|---|---|---|---|---|---|---|---|
| Simple rule | 5% budget | 2.0000 | 10 of 1,475 | 48 of 132 | 0 of 75 | 48 of 57 | +0 | +0 |
| Logistic regression | 5% budget | -2.0954 | 77 of 1,475 | 57 of 132 | 6 of 75 | 51 of 57 | +67 | +9 |
| XGBoost | 5% budget | -2.2050 | 75 of 1,475 | 59 of 132 | 8 of 75 | 51 of 57 | +65 | +11 |
| Neural network | 5% budget | -1.8369 | 78 of 1,475 | 59 of 132 | 9 of 75 | 50 of 57 | +68 | +11 |
| Simple rule | matched | 2.0000 | 10 of 1,475 | 48 of 132 | 0 of 75 | 48 of 57 | +0 | +0 |
| Logistic regression | matched | 0.0903 | 10 of 1,475 | 48 of 132 | 0 of 75 | 48 of 57 | +0 | +0 |
| XGBoost | matched | -0.4892 | 11 of 1,475 | 48 of 132 | 0 of 75 | 48 of 57 | +1 | +0 |
| Neural network | matched | 0.3147 | 6 of 1,475 | 46 of 132 | 0 of 75 | 46 of 57 | -4 | -2 |

## All inputs: isolation forest, trained without labels

| Model | Operating point | Threshold (score) | Genuine flagged | Attacks caught | Borrowed | Relayed | Net genuine vs rule | Net attacks vs rule |
|---|---|---|---|---|---|---|---|---|
| Isolation forest | 5% budget | 0.5810 | 58 of 1,475 | 51 of 132 | 3 of 75 | 48 of 57 | +48 | +3 |
| Isolation forest | matched | 0.6306 | 13 of 1,475 | 28 of 132 | 0 of 75 | 28 of 57 | +3 | -20 |

## Without reply time

| Model | Operating point | Threshold (score) | Genuine flagged | Attacks caught | Borrowed | Relayed | Net genuine vs rule | Net attacks vs rule |
|---|---|---|---|---|---|---|---|---|
| Simple rule | 5% budget | 2.0000 | 10 of 1,475 | 48 of 132 | 0 of 75 | 48 of 57 | +0 | +0 |
| Logistic regression | 5% budget | -2.3936 | 77 of 1,475 | 52 of 132 | 4 of 75 | 48 of 57 | +67 | +4 |
| XGBoost | 5% budget | -2.3565 | 72 of 1,475 | 52 of 132 | 4 of 75 | 48 of 57 | +62 | +4 |
| Neural network | 5% budget | -2.2404 | 60 of 1,475 | 54 of 132 | 6 of 75 | 48 of 57 | +50 | +6 |
| Simple rule | matched | 2.0000 | 10 of 1,475 | 48 of 132 | 0 of 75 | 48 of 57 | +0 | +0 |
| Logistic regression | matched | 0.7311 | 4 of 1,475 | 40 of 132 | 0 of 75 | 40 of 57 | -6 | -8 |
| XGBoost | matched | 0.3422 | 11 of 1,475 | 47 of 132 | 0 of 75 | 47 of 57 | +1 | -1 |
| Neural network | matched | 0.5309 | 11 of 1,475 | 48 of 132 | 0 of 75 | 48 of 57 | +1 | +0 |

## Without reply time: isolation forest, trained without labels

| Model | Operating point | Threshold (score) | Genuine flagged | Attacks caught | Borrowed | Relayed | Net genuine vs rule | Net attacks vs rule |
|---|---|---|---|---|---|---|---|---|
| Isolation forest | 5% budget | 0.5989 | 61 of 1,475 | 49 of 132 | 1 of 75 | 48 of 57 | +51 | +1 |
| Isolation forest | matched | 0.6466 | 14 of 1,475 | 24 of 132 | 0 of 75 | 24 of 57 | +4 | -24 |

**Selection.** *5% budget*: lowest score with at most 5% of genuine validation sessions flagged. *matched*: lowest score with at most the simple rule's validation false alarms.
