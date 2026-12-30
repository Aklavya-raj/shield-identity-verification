# Risk models

**Question.** Among sessions that already passed every compulsory check, how many simulated borrowed-wallet and relayed-request cases can we detect when at most 5% of genuine validation sessions may raise an alarm? How much of that depends on our assumed reply times?

**Answer**, on 1,607 simulated test sessions with 132 attacks:

| | Borrowed wallets caught | Relayed requests caught | False alarms per 100 genuine sessions |
|---|---|---|---|
| Simple rule | 0 of 75 | 48 of 57 | **0.7** |
| Best trained model for each | 9 of 75 | 51 of 57 | 5.1 to 5.3 |
| Best trained model for each, without reply time | 6 of 75 | 48 of 57 | 4.1 to 5.2 |

- The trained models catch 9 to 11 more attacks than the rule, and flag 65 to 68 more genuine sessions.
- **At the rule's own false alarm rate, no trained model catches more.** This is the fairer comparison: 5% is a ceiling, and two models can both stay under it while one raises far more alarms.
- Without the reply time, no model is clearly better than the rule at ranking sessions.
- **Borrowed wallets stay almost invisible** to every model.

The sessions are [simulated](../simulation/README.md). Nothing here describes real people at a records desk. A score is only advice: it cannot grant, deny or skip a compulsory check, and no policy or service code was changed.

## Statement for the report

> On held-out simulated records-desk sessions, the three learned models each detected 9–11 additional attacks at thresholds selected under a 5% validation false-alarm budget. They also flagged 65–68 additional genuine sessions. When compared at the simple rule's false-alarm rate, none detected more attacks than the rule. Removing reply timing left no clear advantage, indicating that much of the observed gain depended on a simulator assumption. A real records-desk study would be needed to estimate detection rates and false alarms in practice, and to establish whether reply timing carries a reliable signal.

**How the thresholds were chosen.** Both sets were selected on validation labels only, frozen in commit `fc58bc1`, and applied unchanged to the test sessions. No threshold used a test label. On the test sessions the matched thresholds gave 6 to 11 false alarms with all inputs and 4 to 11 without reply time, against 10 for the rule. The 5% budget was planned from the start. **The matched comparison was added after the test people had been used for earlier runs**, so its thresholds are sound but the decision to make it was not independent of the test data.

**Counts are sessions, not people.** One person can have several flagged sessions.

## Check the report yourself

This trains nothing, and does not need the login data:

```bash
backend/.venv/bin/python -m pip install -r research/requirements.txt
backend/.venv/bin/python -m research.risk_models.report           # makes every table and plot again
backend/.venv/bin/python -m research.risk_models.report --check   # only compares the numbers
```

It first checks each model against its SHA-256 value, then scores the frozen sessions in `frozen/`. The real-login results and timings are shown as recorded, because the login data is not in this repository.

| Where | What |
|---|---|
| [`research/results/risk_models/TABLES.md`](../results/risk_models/TABLES.md) | Every table: counts, false alarms, intervals, accuracy, precision, recall, F1, ROC-AUC, PR-AUC, Brier score, confusion counts, timings |
| `research/results/risk_models/comparison.csv` | The comparison table as data |
| [`model_cards/`](model_cards) | One card for each trained model |
| `protocol.json` | What was fixed before the test: data and file checksums, people, features, settings, seeds, versions, alarm levels |
| `development.json` | Every setting tried, training curves, importance, and the reply-time comparison |
| `research/results/risk_models/openings.json` | Every time the test people were used, and why |

## Method

| Step | People |
|---|---|
| Choose settings by 5-fold cross-validation, keeping each person's sessions together; then train | Train: 693 people, 4,751 sessions, 386 attacks |
| Fit the probability curve (Platt) and fix the alarm levels | Validation: 231 people, 1,544 sessions, 122 attacks |
| Measure | Test: 231 people, 1,607 sessions, 132 attacks |

No person is in two groups. The **positive class** is an attack: the person at the desk is not the student.

- **Which sessions:** those that passed every compulsory check, on return visits. A first visit has no history to compare with, so it gets no score. That leaves out 220 of the 1,827 test sessions that passed. The simulator never attacks a first visit, so attacks there are not measured at all.
- **Inputs:** hour, weekday, days since the last visit, new device, new network, new country, failed tries in 24 hours, and reply time. The second set leaves out only the reply time.
- **Simple rule:** one point for a new network, one for a new country. Two points raise an alarm.
- **Two alarm levels:** the 5% budget, set in advance; and the rule's own validation false alarm rate, added before the last opening so that models and rule can be compared fairly.
- **Few attacks:** training is not reweighted, so that probabilities keep their meaning. The alarm level sets the trade-off.
- **Intervals:** 95%, from drawing whole people 1,000 times.

## Results on simulated test sessions

| At the 5% budget | Actual false alarms per 100 genuine sessions | Borrowed caught | Relayed caught | ROC-AUC |
|---|---|---|---|---|
| Simple rule | 0.7 (10 of 1,475) | 0 of 75 | 48 of 57, 84% | 0.676 (0.626 to 0.727) |
| Logistic regression | **5.2** (77) | 6 of 75, 8% | 51 of 57, 89% | 0.749 (0.695 to 0.800) |
| XGBoost | **5.1** (75) | 8 of 75, 11% | 51 of 57, 89% | 0.754 (0.700 to 0.806) |
| Neural network | **5.3** (78) | 9 of 75, 12% | 50 of 57, 88% | 0.751 (0.702 to 0.800) |

All three models went slightly over the 5% budget on new people. Flagging as many extra sessions at random would find about 4 more attacks than the rule; the models find 9 to 11 more.

| At the rule's false alarm rate | False alarms | Borrowed caught | Relayed caught |
|---|---|---|---|
| Simple rule | 10 | 0 | 48 |
| Logistic regression | 10 | 0 | 48 |
| XGBoost | 11 | 0 | 48 |
| Neural network | 6 | 0 | 46 |

### What the reply time is worth

On the validation people, we removed **only** the reply time and kept the people, settings and other inputs:

| | ROC-AUC with | ROC-AUC without | Change, 95% interval | Relayed caught, of 52 | Borrowed caught, of 70 |
|---|---|---|---|---|---|
| Logistic regression | 0.734 | 0.681 | -0.106 to -0.005 | 42, then 37 | 4, then 3 |
| XGBoost | 0.737 | 0.678 | -0.116 to -0.002 | 42, then 38 | 5, then 4 |
| Neural network | 0.723 | 0.667 | -0.108 to -0.004 | 42, then 36 | 3, then 3 |

The rule has 0.659 on the same people. So most of the models' advantage comes from reply times that we made up. On the test people, the models without reply time differ from the rule by between -0.026 and +0.065 in ROC-AUC: no clear difference.

![Calibration](../results/risk_models/calibration.png)
![Training curves](../results/risk_models/training_curves.png)
![Importance of each input](../results/risk_models/feature_importance.png)

The predicted chances are about right on average, but only for this mix, in which 8% of sessions are attacks.

## Isolation forest, kept separate

It is trained without labels, so it answers another question: which sessions are unusual? At its alarm level it caught 48 of 57 relayed requests, the same as the rule, and 3 of 75 borrowed wallets, with 3.9 false alarms per 100 genuine sessions. It gives no reason to use it instead of the rule.

## Real website logins, kept separate

The models without reply time, trained only on simulated sessions, also scored 44,320 real return logins that the simulator never used. Only **37** are confirmed takeovers, so this group is sparse.

| | Takeovers caught | False alarms |
|---|---|---|
| Simple rule | 33 of 37 | 355 (0.8 per 100) |
| Logistic regression, XGBoost | 34 of 37 | 1,878 and 1,906 (4.2 and 4.3 per 100) |
| Neural network | 33 of 37 | 1,867 (4.2 per 100) |
| Isolation forest | 33 of 37 | 2,132 (4.8 per 100) |

This looks better than it is. The service's team confirmed these takeovers, and an unusual country may be how they noticed them. We also kept every takeover but only 1 normal user in 100, so the full data would have about 100 times the false alarms. And these are website logins, not desk visits.

## Speed

On the Apple M1, one thread, one session at a time, from raw values to alarm: 0.015 ms for logistic regression, 0.018 ms for the neural network, 0.058 ms for XGBoost and 7.9 ms for the isolation forest (medians of 2,000 runs, model already loaded). The forest is slow because our own simple code reads its 300 trees.

## The test people were used five times

`openings.json` lists each time. The important one: the first models also used `first_visit` and `requests_sent`, and their weights showed that these were the two strongest signals. Both only repeat **rules of our own simulator**, which never attacks a first visit and gives a second request only to genuine students. We removed them, and ROC-AUC fell from 0.79 to 0.75. The inputs were wrong; the change was not made to improve a score.

The trained models have not changed since. The last opening added measures and the second alarm level. Because the test people were seen before, treat small differences between models as undecided.

## Limits

- Reply times and the share of each attack are our assumptions. Real ones could make the models better or useless.
- Relayed attacks in the test group copy the network and country of at most 9 real takeovers. The intervals treat them as separate, so they are too narrow.
- The rule and the relayed attacks are closely tied: the attacks take their network and country from real takeovers, which is what the rule looks at. An attacker on a local network would escape every model here.
- Someone travelling looks like an attacker. No data here shows whether some groups of students would be flagged more often.

## Train again

After the steps in the [simulation guide](../simulation/README.md):

```bash
backend/.venv/bin/python -m research.risk_models.train      # about 35 seconds
backend/.venv/bin/python -m research.risk_models.latency    # about 25 seconds
backend/.venv/bin/python -m research.risk_models.evaluate   # opens the test people, and records it
```

Training repeats exactly on this Mac. Another computer may differ slightly, and would then need a reason to open the test people. The frozen sessions follow login patterns from the RBA dataset by Wiefling and others (CC BY 4.0); see the simulation guide.
