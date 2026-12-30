# Risk models

**Question.** Among sessions that already passed every compulsory check, how many simulated borrowed-wallet and relayed-request cases can we detect when at most 5% of genuine validation sessions may raise an alarm? How much of that depends on our assumed reply times?

**Answer**, on 1,607 simulated test sessions with 132 attacks:

| | Borrowed wallets caught | Relayed requests caught | False alarms per 100 genuine sessions |
|---|---|---|---|
| Simple rule | 0 of 75 | 48 of 57 | **0.7** |
| Three trained models | 6 to 9 of 75 | 50 to 51 of 57 | 5.1 to 5.3 |
| Three trained models, without reply time | 4 to 6 of 75 | 48 of 57 | 4.1 to 5.2 |

- The trained models catch a net 9 to 11 more attacks than the rule, and flag a net 65 to 68 more genuine sessions.
- **At thresholds matched to the rule's validation false alarm rate, no trained model catches more.** We added this comparison after the test people had been used for earlier runs. It is the fairer one: 5% is a ceiling, and two models can both stay under it while one raises far more alarms.
- Without the reply time, no model is clearly better than the rule at ranking sessions, or at the matched thresholds. At the 5% budget they still catch a net 4 to 6 more, for a net 50 to 67 more false alarms.
- **Borrowed wallets stay almost invisible** to every model.

The sessions are [simulated](../simulation/README.md). Nothing here describes real people at a records desk. A score is only advice: it cannot grant, deny or skip a compulsory check, and no policy or service code was changed.

## Statement for the report

> On held-out simulated records-desk sessions, the three learned models each detected a net 9–11 more of the 132 attacks than the simple rule, at thresholds selected under a ceiling of 5% false alarms on validation sessions. They also flagged a net 65–68 more of the 1,475 genuine sessions (75–78, against 10 for the rule). At thresholds matched to the rule's validation false-alarm rate, none detected more attacks than the rule, with 6–11 false alarms against 10; this comparison was added after earlier use of the test set. Without reply timing, no model ranked sessions clearly better than the rule, although at the 5% ceiling each still detected a net 4–6 more attacks while flagging a net 50–67 more genuine sessions. On validation sessions, removing only reply timing took away most of the models' gain in ROC-AUC over the rule. Much of the gain therefore depended on reply times assumed in the simulator, which are not evidence about people. A real records-desk study would be needed to estimate detection rates and false alarms in practice, and to establish whether reply timing carries a reliable signal.

**How the thresholds were chosen.** Both sets were selected on validation labels only, frozen in commit `fc58bc1`, and applied unchanged to the test sessions. No threshold used a test label. [`HEADLINE_TRACE.md`](../results/risk_models/HEADLINE_TRACE.md) lists every threshold and count. On the test sessions the matched thresholds gave 6 to 11 false alarms with all inputs and 4 to 11 without reply time, against 10 for the rule. The 5% budget was used from the first run. **The matched comparison was added after the test people had been used for earlier runs**, so its thresholds are sound but the decision to make it was not independent of the test data.

**Counts are sessions, not people.** One person can have several flagged sessions.

## Check the report yourself

Start with `review`. It trains nothing, needs no login data and **does not open the test labels**. It checks the models on validation sessions and rebuilds the tables from the saved results. `report` goes further: it scores the test sessions again, so it reads their labels.

```bash
backend/.venv/bin/python -m pip install -r research/requirements.txt
backend/.venv/bin/python -m research.risk_models.review           # checks without the test labels
backend/.venv/bin/python -m research.risk_models.report           # makes every table and plot again
backend/.venv/bin/python -m research.risk_models.report --check   # only compares the numbers
```

Both first check each model against its SHA-256 value. The real-login results and timings are shown as recorded, because the login data is not in this repository.

| Where | What |
|---|---|
| [`research/results/risk_models/TABLES.md`](../results/risk_models/TABLES.md) | Every table: counts, false alarms, intervals, accuracy, precision, recall, F1, ROC-AUC, PR-AUC, Brier score, confusion counts, timings |
| `research/results/risk_models/comparison.csv` | The comparison table as data |
| [`REVIEW.md`](REVIEW.md) | A review of this report: what is verified, what is not, and where each deliverable is |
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

The rule has 0.659 on the same people, so without the reply time the models lose 71% to 88% of their gain over it. These are single estimates on 122 attacks, and the intervals only just exclude no change.

On the test people, the models without reply time differ from the rule by between -0.026 and +0.065 in ROC-AUC: no clear difference. There, XGBoost and the network also had their settings chosen again, so only the validation table isolates the reply time for them.

This shows what the simulator's assumption is worth. We assumed median replies of 7 seconds for a student, 8 for a borrowed wallet and 12 for a relayed request. It says nothing about how fast people reply at a real desk.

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

On the Apple M1, one thread, one session at a time, from raw values to alarm: 0.016 ms for logistic regression, 0.018 ms for the neural network, 0.058 ms for XGBoost and 7.9 ms for the isolation forest (medians of 2,000 runs, model already loaded). The forest is slow because our own simple code reads its 300 trees.

## The test people were used five times

`openings.json` lists five evaluation runs. The first four were written down afterwards, with a date but no time, and the second and fourth left no separate results. Making or checking the report also reads the frozen test labels again. Those reads are not listed; they changed no model or threshold. The important one: the first models also used `first_visit` and `requests_sent`, and their weights showed that these were the two strongest signals. Both only repeat **rules of our own simulator**, which never attacks a first visit and gives a second request only to genuine students. We removed them and stopped scoring first visits. ROC-AUC went from 0.79 on 1,827 sessions to 0.75 on the remaining 1,607, so the two numbers describe different sessions. The inputs were wrong; the change was not made to improve a score.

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
