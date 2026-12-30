# Phase 8 tables

Made by `report.py`; do not edit. `*` marks a group with fewer than 50 cases. Ranges are 95% intervals from drawing whole people 1,000 times. Positive class: attack: the person at the desk is not the student (genuine = 0).

Both alarm levels were chosen on validation labels and applied unchanged. The second was added after the test people had been used for earlier runs. Counts are sessions, not people.

# A. Simulated records-desk sessions

Test people: 231 people, 1,607 scored sessions, 132 attacks, 1,475 genuine.

## All inputs: at the 5% validation budget

| Model | False alarms per 100 genuine sessions | Borrowed wallet caught | Relayed request caught |
|---|---|---|---|
| Simple rule | 0.7 (0.2 to 1.2); 10 of 1475 | 0 of 75, 0.0% (0.0% to 0.0%) | 48 of 57, 84.2% (73.1% to 93.0%) |
| Logistic regression | 5.2 (4.1 to 6.4); 77 of 1475 | 6 of 75, 8.0% (2.5% to 14.1%) | 51 of 57, 89.5% (80.7% to 96.7%) |
| XGBoost | 5.1 (4.0 to 6.2); 75 of 1475 | 8 of 75, 10.7% (4.4% to 17.2%) | 51 of 57, 89.5% (80.7% to 96.7%) |
| Neural network | 5.3 (4.1 to 6.6); 78 of 1475 | 9 of 75, 12.0% (5.3% to 18.4%) | 50 of 57, 87.7% (78.6% to 96.1%) |

| Model | ROC-AUC | PR-AUC | Brier | Accuracy | Precision | Recall | F1 | Caught / missed / false alarm / passed |
|---|---|---|---|---|---|---|---|---|
| Simple rule | 0.676 (0.626 to 0.727) | 0.364 (0.278 to 0.459) | 0.0592 | 0.942 | 0.828 | 0.364 | 0.505 | 48 / 84 / 10 / 1465 |
| Logistic regression | 0.749 (0.695 to 0.800) | 0.490 (0.405 to 0.580) | 0.0534 | 0.905 | 0.425 | 0.432 | 0.429 | 57 / 75 / 77 / 1398 |
| XGBoost | 0.754 (0.700 to 0.806) | 0.486 (0.398 to 0.574) | 0.0534 | 0.908 | 0.440 | 0.447 | 0.444 | 59 / 73 / 75 / 1400 |
| Neural network | 0.751 (0.702 to 0.800) | 0.490 (0.406 to 0.577) | 0.0533 | 0.906 | 0.431 | 0.447 | 0.439 | 59 / 73 / 78 / 1397 |

## All inputs: at the simple rule's own false alarm rate

| Model | False alarms per 100 genuine sessions | Borrowed wallet caught | Relayed request caught |
|---|---|---|---|
| Simple rule | 0.7 (0.2 to 1.2); 10 of 1475 | 0 of 75, 0.0% (0.0% to 0.0%) | 48 of 57, 84.2% (73.1% to 93.0%) |
| Logistic regression | 0.7 (0.2 to 1.2); 10 of 1475 | 0 of 75, 0.0% (0.0% to 0.0%) | 48 of 57, 84.2% (73.1% to 93.0%) |
| XGBoost | 0.8 (0.3 to 1.3); 11 of 1475 | 0 of 75, 0.0% (0.0% to 0.0%) | 48 of 57, 84.2% (73.1% to 93.0%) |
| Neural network | 0.4 (0.1 to 0.8); 6 of 1475 | 0 of 75, 0.0% (0.0% to 0.0%) | 46 of 57, 80.7% (68.8% to 90.2%) |

## Without reply time: at the 5% validation budget

| Model | False alarms per 100 genuine sessions | Borrowed wallet caught | Relayed request caught |
|---|---|---|---|
| Simple rule | 0.7 (0.2 to 1.2); 10 of 1475 | 0 of 75, 0.0% (0.0% to 0.0%) | 48 of 57, 84.2% (73.1% to 93.0%) |
| Logistic regression | 5.2 (4.1 to 6.4); 77 of 1475 | 4 of 75, 5.3% (1.2% to 10.3%) | 48 of 57, 84.2% (73.1% to 93.0%) |
| XGBoost | 4.9 (3.8 to 6.0); 72 of 1475 | 4 of 75, 5.3% (1.1% to 11.3%) | 48 of 57, 84.2% (73.1% to 93.0%) |
| Neural network | 4.1 (2.8 to 5.4); 60 of 1475 | 6 of 75, 8.0% (2.5% to 14.5%) | 48 of 57, 84.2% (73.1% to 93.0%) |

| Model | ROC-AUC | PR-AUC | Brier | Accuracy | Precision | Recall | F1 | Caught / missed / false alarm / passed |
|---|---|---|---|---|---|---|---|---|
| Simple rule | 0.676 (0.626 to 0.727) | 0.364 (0.278 to 0.459) | 0.0592 | 0.942 | 0.828 | 0.364 | 0.505 | 48 / 84 / 10 / 1465 |
| Logistic regression | 0.685 (0.625 to 0.746) | 0.446 (0.359 to 0.534) | 0.0548 | 0.902 | 0.403 | 0.394 | 0.399 | 52 / 80 / 77 / 1398 |
| XGBoost | 0.694 (0.634 to 0.752) | 0.427 (0.340 to 0.515) | 0.0548 | 0.905 | 0.419 | 0.394 | 0.406 | 52 / 80 / 72 / 1403 |
| Neural network | 0.698 (0.637 to 0.754) | 0.416 (0.317 to 0.528) | 0.0551 | 0.914 | 0.474 | 0.409 | 0.439 | 54 / 78 / 60 / 1415 |

## Without reply time: at the simple rule's own false alarm rate

| Model | False alarms per 100 genuine sessions | Borrowed wallet caught | Relayed request caught |
|---|---|---|---|
| Simple rule | 0.7 (0.2 to 1.2); 10 of 1475 | 0 of 75, 0.0% (0.0% to 0.0%) | 48 of 57, 84.2% (73.1% to 93.0%) |
| Logistic regression | 0.3 (0.1 to 0.5); 4 of 1475 | 0 of 75, 0.0% (0.0% to 0.0%) | 40 of 57, 70.2% (58.9% to 81.5%) |
| XGBoost | 0.8 (0.3 to 1.3); 11 of 1475 | 0 of 75, 0.0% (0.0% to 0.0%) | 47 of 57, 82.5% (71.2% to 91.5%) |
| Neural network | 0.8 (0.3 to 1.3); 11 of 1475 | 0 of 75, 0.0% (0.0% to 0.0%) | 48 of 57, 84.2% (73.1% to 93.0%) |

## Difference from the simple rule, same sessions

| Inputs | Model | Level | Extra attacks caught | Extra genuine flagged | Change in share caught | Change in ROC-AUC |
|---|---|---|---|---|---|---|
| all | Logistic regression | 5% budget | +9 | +67 | +3.0% to +11.5% | +0.028 to +0.118 |
| all | Logistic regression | rule's rate | +0 | +0 | +0.0% to +0.0% | +0.028 to +0.118 |
| all | XGBoost | 5% budget | +11 | +65 | +4.2% to +13.1% | +0.031 to +0.125 |
| all | XGBoost | rule's rate | +0 | +1 | +0.0% to +0.0% | +0.031 to +0.125 |
| all | Neural network | 5% budget | +11 | +68 | +4.4% to +12.6% | +0.031 to +0.117 |
| all | Neural network | rule's rate | -2 | -4 | -3.9% to +0.0% | +0.031 to +0.117 |
| context | Logistic regression | 5% budget | +4 | +67 | +0.7% to +5.8% | -0.026 to +0.045 |
| context | Logistic regression | rule's rate | -8 | -6 | -10.1% to -2.7% | -0.026 to +0.045 |
| context | XGBoost | 5% budget | +4 | +62 | +0.7% to +6.2% | -0.019 to +0.052 |
| context | XGBoost | rule's rate | -1 | +1 | -2.5% to +0.0% | -0.019 to +0.052 |
| context | Neural network | 5% budget | +6 | +50 | +1.5% to +8.0% | -0.022 to +0.065 |
| context | Neural network | rule's rate | +0 | +1 | +0.0% to +0.0% | -0.022 to +0.065 |

## What the timing assumption is worth: validation people, same settings

| Model | Inputs | ROC-AUC | Change from full | PR-AUC | Borrowed caught | Relayed caught | Genuine flagged |
|---|---|---|---|---|---|---|---|
| Logistic regression | full | 0.734 |  | 0.434 | 4 | 42 | 71 |
| Logistic regression | without reply_seconds | 0.681 | -0.106 to -0.005 | 0.382 | 3 | 37 | 71 |
| Logistic regression | with requests_sent added | 0.749 | +0.009 to +0.019 | 0.441 | 4 | 42 | 71 |
| XGBoost | full | 0.737 |  | 0.438 | 5 | 42 | 71 |
| XGBoost | without reply_seconds | 0.678 | -0.116 to -0.002 | 0.389 | 4 | 38 | 71 |
| XGBoost | with requests_sent added | 0.743 | -0.002 to +0.015 | 0.440 | 5 | 42 | 70 |
| Neural network | full | 0.723 |  | 0.416 | 3 | 42 | 71 |
| Neural network | without reply_seconds | 0.667 | -0.108 to -0.004 | 0.360 | 3 | 36 | 71 |
| Neural network | with requests_sent added | 0.729 | -0.015 to +0.026 | 0.427 | 3 | 42 | 71 |

# B. Isolation forest, trained without labels

Simulated test sessions, all inputs:

| Model | False alarms per 100 genuine sessions | Borrowed wallet caught | Relayed request caught |
|---|---|---|---|
| Isolation forest | 3.9 (2.7 to 5.1); 58 of 1475 | 3 of 75, 4.0% (0.0% to 8.9%) | 48 of 57, 84.2% (73.1% to 93.0%) |

| Model | ROC-AUC | PR-AUC | Brier | Accuracy | Precision | Recall | F1 | Caught / missed / false alarm / passed |
|---|---|---|---|---|---|---|---|---|
| Isolation forest | 0.675 (0.616 to 0.734) | 0.371 (0.279 to 0.478) | 0.0654 | 0.913 | 0.468 | 0.386 | 0.423 | 51 / 81 / 58 / 1417 |

Simulated test sessions, without reply time:

| Model | False alarms per 100 genuine sessions | Borrowed wallet caught | Relayed request caught |
|---|---|---|---|
| Isolation forest | 4.1 (2.9 to 5.3); 61 of 1475 | 1 of 75, 1.3% (0.0% to 4.4%) | 48 of 57, 84.2% (73.1% to 93.0%) |

| Model | ROC-AUC | PR-AUC | Brier | Accuracy | Precision | Recall | F1 | Caught / missed / false alarm / passed |
|---|---|---|---|---|---|---|---|---|
| Isolation forest | 0.668 (0.605 to 0.731) | 0.346 (0.260 to 0.455) | 0.0674 | 0.910 | 0.446 | 0.371 | 0.405 | 49 / 83 / 61 / 1414 |

# C. Real website logins, not desk visits

8,939 users of the public login data that the simulator never used. Models without reply time, trained on simulated sessions only. As recorded by `evaluate.py`.

| Model | False alarms per 100 genuine sessions | Takeover caught |
|---|---|---|
| Simple rule | 0.8 (0.7 to 0.9); 355 of 44283 | 33 of 37, 89.2% (77.8% to 97.5%) * |
| Logistic regression | 4.2 (4.0 to 4.5); 1878 of 44283 | 34 of 37, 91.9% (82.3% to 100.0%) * |
| XGBoost | 4.3 (4.1 to 4.6); 1906 of 44283 | 34 of 37, 91.9% (82.3% to 100.0%) * |
| Neural network | 4.2 (4.0 to 4.5); 1867 of 44283 | 33 of 37, 89.2% (77.8% to 97.5%) * |
| Isolation forest | 4.8 (4.5 to 5.1); 2132 of 44283 | 33 of 37, 89.2% (77.8% to 97.5%) * |

| Model | ROC-AUC | PR-AUC | Brier | Accuracy | Precision | Recall | F1 | Caught / missed / false alarm / passed |
|---|---|---|---|---|---|---|---|---|
| Simple rule | 0.950 (0.898 to 0.994) | 0.076 (0.050 to 0.104) | not calibrated | 0.992 | 0.085 | 0.892 | 0.155 | 33 / 4 / 355 / 43928 |
| Logistic regression | 0.976 (0.947 to 0.996) | 0.131 (0.077 to 0.222) | not calibrated | 0.958 | 0.018 | 0.919 | 0.035 | 34 / 3 / 1878 / 42405 |
| XGBoost | 0.953 (0.897 to 0.994) | 0.113 (0.058 to 0.210) | not calibrated | 0.957 | 0.018 | 0.919 | 0.034 | 34 / 3 / 1906 / 42377 |
| Neural network | 0.939 (0.872 to 0.989) | 0.068 (0.044 to 0.134) | not calibrated | 0.958 | 0.017 | 0.892 | 0.034 | 33 / 4 / 1867 / 42416 |
| Isolation forest | 0.948 (0.884 to 0.991) | 0.095 (0.050 to 0.191) | not calibrated | 0.952 | 0.015 | 0.892 | 0.030 | 33 / 4 / 2132 / 42151 |

# D. Time on this computer

Apple M1, one thread. Timed: raw values to features, score, probability and alarm; loading the model is not included.

| Model | One session: median (P95) | 1,544 sessions at once: median (P95) |
|---|---|---|
| Simple rule | 0.015 ms (0.017) | 1.15 ms (1.25) |
| Logistic regression | 0.015 ms (0.016) | 1.16 ms (1.22) |
| XGBoost | 0.058 ms (0.064) | 1.61 ms (1.71) |
| Neural network | 0.018 ms (0.018) | 1.20 ms (1.30) |
| Isolation forest | 7.912 ms (8.213) | 46.67 ms (49.75) |
