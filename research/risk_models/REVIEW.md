# Review of the Phase 8 report

**Reviewed:** commit `3794900`, on 31 December 2026. Commit `fc58bc1` was used to check when the thresholds were frozen.

**How:** in a clean copy with `frozen/test.csv` taken out. Nothing was trained and no test label was opened. This review was done by the same assistant that wrote the report, so it is a check from saved evidence and **not an independent opinion**.

## Verdict

| Question | Answer |
|---|---|
| Are the headline counts right? | **Yes**, as recorded in the saved outputs |
| Did some claims need narrower wording? | **Yes**, seven. All are corrected |
| Can another reviewer repeat the tables? | **Yes**, from the saved outputs. Real-login results and two of three timing rows cannot be measured again without more data or training |
| Does the evidence support keeping the simple rule as the Phase 9 baseline? | **Yes** |

The rule is the right baseline because no trained model beat it at matched thresholds, and it is simpler. That does not make the rule good: it caught none of the 75 borrowed wallets.

## 1. Headline numbers

[`HEADLINE_TRACE.md`](../results/risk_models/HEADLINE_TRACE.md) and `headline_trace.csv` have one row for each model, input set and operating point.

| Claim | Evidence | Result |
|---|---|---|
| 9 to 11 more attacks at the 5% validation ceiling | 57, 59 and 59 of 132, against 48 | Verified, as a **net** difference |
| 65 to 68 more false alarms | 77, 75 and 78 of 1,475, against 10 | Verified, as a **net** difference |
| 6 to 11 false alarms at the matched thresholds | 10, 11 and 6 of 1,475, against 10. Attacks: 48, 48 and 46, against 48 | Verified |

## 2. Reply timing

- `development.json`, `one_input_at_a_time`, removes **only** `reply_seconds`. People, sessions, settings and the other nine features stay the same. The gain in ROC-AUC over the rule shrinks from 0.075 to 0.022 (logistic regression), 0.078 to 0.019 (XGBoost) and 0.064 to 0.008 (network).
- The logistic regression row was repeated from saved scores. The other two rows came from models that were not saved.
- The test comparison also removes only that input, but XGBoost and the network had their settings chosen again. It cannot isolate the reply time for them.
- The reply times are assumptions in `research/simulation/simulate.py`. No person was timed.

## 3. Order of events

| Statement | Evidence | Result |
|---|---|---|
| Validation labels set the thresholds | All 20 were worked out again from `frozen/validation.csv` | Verified |
| Thresholds were frozen before the final run | `fc58bc1` at 00:45:43; the run was recorded at 00:45:44 and names the same protocol checksum | Verified in local records only |
| Thresholds did not change afterwards | The protocol file is the same in both commits | Verified |
| The matched comparison came after earlier test use | The saved results of openings 1 and 3 have no matched level. `fc58bc1` already lists four openings | Verified |
| 5% was a ceiling on validation sessions | At most 71 of 1,422 were flagged there. On test sessions the three models gave 5.1% to 5.3%, slightly more | Verified |

After the freeze, `report.py` changed only in wording and chart layout.

## 4. Repeating it on the M1

```bash
backend/.venv/bin/python -m research.risk_models.review           # 13 checks, about 2 seconds
backend/.venv/bin/python -m research.risk_models.review --write   # also writes the trace
git diff fc58bc1 3794900 -- research/risk_models/protocol.json    # empty: nothing changed
git show fc58bc1:research/results/risk_models/openings.json       # the four earlier openings
```

| Check | Result |
|---|---|
| Checksums of 10 model files and 4 frozen files | Match |
| Saved models against the original libraries, 1,544 validation sessions | Largest difference 0.0000005 |
| `TABLES.md` and `comparison.csv` made again from the saved outputs | Identical |
| People in the three groups | 693, 231 and 231, none shared. Test identifiers were read without the label column |
| Feature order | 10 and 9 features; they differ only by `reply_seconds` |
| Network parameters, counted in the files | 193 with all inputs, 865 without reply time |
| Timing | Milliseconds, one thread, batches of 1 and 1,544 validation sessions. A second run was within 4% |

## 5. Wording that was narrowed

1. "Additional attacks" is now "a net 9 to 11 more". A model may also have missed attacks that the rule caught.
2. "Left no clear advantage" now says where. At the 5% ceiling the models without reply time still caught a net 4 to 6 more attacks, for a net 50 to 67 more false alarms.
3. "Most of the advantage comes from reply times" now gives the validation figures, and says that they are single estimates whose intervals only just exclude no change.
4. "ROC-AUC fell from 0.79 to 0.75" had been put down to removing two inputs. The scored sessions also changed, from 1,827 to 1,607.
5. "Best trained model for each" mixed different models in one row. It now gives ranges.
6. "Used five times" means five evaluation runs. Making the report, checking it and running its tests also read the test labels, and those reads were not logged.
7. The matched comparison now carries its caveat wherever the main claim is made.

## 6. What the saved evidence cannot show

- **Which attacks overlap.** Only net differences were saved, not which attacks each model caught.
- **The first four openings.** They were written down afterwards, with dates only. The second and fourth have no saved results.
- **Proof of order from outside.** `fc58bc1` was pushed to GitHub with the later results, at 00:52, so only this computer's records show that it came first.
- **The timing rows for XGBoost and the network.** Repeating them needs training.
- **Real-login results.** Repeating them needs the login data.
- **"At most 9 real takeovers"** behind the relayed attacks. It was confirmed from the local login data, but no saved file states it.
- **Training time and memory**, "about 35 seconds" and "about 500 MB". Only the progress log has them.

## 7. Deliverables on page 12 of the plan

Paths starting with `results/` are in `research/results/risk_models/`; the rest are in `research/risk_models/`.

| Asked for | Where | State |
|---|---|---|
| Logistic regression, XGBoost, small network; parameter count | `models/`, `protocol.json` | Done |
| Isolation forest, separate | `TABLES.md` part B, its own card and plot | Done. It shares `metrics.json` and `comparison.csv` with the others, where `trained_with_labels` marks it |
| Preprocessing fitted on training people | `data.py`, `models.py`, saved in each model file | Done |
| Class imbalance, settings, calibration | `protocol.json`, `development.json` | Done; no reweighting, with the reason |
| Seeds, separate groups, split identifiers | `protocol.json`, `frozen/people.csv`, `results/openings.json` | Done |
| Saved pipelines, tested by loading | `models/`, `backend/tests/test_risk_models.py` | Done |
| Accuracy, precision, recall, F1, ROC-AUC, PR-AUC, Brier, confusion counts | `results/TABLES.md`, `results/metrics.json` | Done |
| Positive class and thresholds | `protocol.json`, model cards, `results/HEADLINE_TRACE.md` | Thresholds were **missing from the tables**; added by this review |
| Inference latency | `results/latency.json` | Done |
| Comparison table, calibration plots | `results/comparison.csv`, `results/calibration*.png` | Done |
| Training curves, importance | `results/training_curves.png`, `results/feature_importance.png` | Done for all inputs. Without reply time the numbers are only in `development.json`. Not applicable to the isolation forest; logistic regression has no curve |
| A card for each trained model | `model_cards/` | Done |
| Limits, commands, failed runs, resources | `README.md`, `docs/PROGRESS.md` | Done |

Nothing on the page is missing now.
