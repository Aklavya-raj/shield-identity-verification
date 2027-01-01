# Adaptive checks

**Question for this phase:** can SHIELD suggest which optional check to do next, without ever weakening a required one?

**Answer:** yes, as a working prototype. Whether it saves time is **not answered here**. That needs the time people take, which is still assumed (see `research/benchmarks/README.md`), and the controlled comparison on held-out people (Phase 12).

## Who does what

1. **The policy** says which optional checks are permitted. A check is permitted only while a grant is still possible and the check could prevent it. After a failed or missing required check, nothing is permitted.
2. **The ranking** puts the permitted checks in order and suggests the first one, or none.
3. **The policy** decides. It never sees the suggestion.

A suggestion can be ignored: the policy still grants if every required check passed. An optional check can turn a grant into `REVIEW`, but can never cause a grant.

| Optional check | In the service | Basis of its figures |
|---|---|---|
| Face photo | Yes | Results measured on computer-rendered faces. Computing time measured in Phase 10; the person's time assumed |
| University card, compared by staff | Yes, new in this phase. Staff record what they saw | Assumed |
| Code to the registered phone | Permitted by the policy but **not built**, so shown as not available | Assumed |

## The four strategies

All four use the same starting estimate and the same rule for stopping. Only the order differs.

| Strategy | Order |
|---|---|
| Fixed order | As listed in the policy: face, card, code |
| Hand-written rules | Card first. Then the code if both network and country are new, otherwise the face |
| Information gain | Largest expected drop in uncertainty first |
| Information gain per second | The same, divided by the check's expected time |

## The estimates

Everything is in `backend/advice/estimates.json`, made by `prepare.py` from 4,751 simulated **training** sessions (386 attacks).

- **Starting chance of an attack:** the share of attacks among training sessions with the same number of unusual signs (new network, new country). None: 5.7%. One: 7.1%. Both: 75.6%. This is the simple rule kept after Phase 8.
- **Why not the Phase 8 probability curve:** it fits the rule badly. On validation it gives 21% for one sign, where 9% were attacks, and 59% for both, where 85% were.
- **Outcome of a check:** how often it passed, failed or gave nothing for attacks and for genuine sessions. One is added to each count, so that nothing is called impossible.
- **After a result:** Bayes' rule updates the chance. This treats checks as independent of each other, which is true in the simulator but may not be in real life.
- **Uncertainty:** entropy in bits. The expected gain is the uncertainty now, minus the average uncertainty over the check's three possible outcomes.
- **When to suggest a check:** when the chance of an attack is at least that of the average session, 8.1%. This was chosen before the strategies were run and not tuned.

| Difficult case | What happens |
|---|---|
| Details of the visit not known | The average is used, called a rough guess, and a check is suggested |
| Check not available | Shown with the reason, and left out of the order |
| No check available | The policy decides without one |
| Time is zero | Counted as one second |
| Time not known | Ranked after checks with a known time |
| No figures for a check | Ranked last, and the reason says so |
| Estimates file missing or damaged | The fixed order is used. Decisions do not change |

## Development run

> **Corrected in Phase 12.** This run assumed that a photo's result is known at once. In the application it is known only at the decision, so the card is suggested as well. "Fixed order" and "gain per second" therefore cost more time than shown here, not less. The final comparison is in [`EXPERIMENT_REPORT.md`](../EXPERIMENT_REPORT.md).

1,938 simulated **validation** sessions, including 177 with a failed or missing required check. Full table: [`TABLES.md`](../results/adaptive/TABLES.md).

| Strategy | Genuine sessions asked, of 1,639 | Extra seconds, mean (**provisional**) | Genuine sent to review | Borrowed wallets caught | Relayed requests caught |
|---|---|---|---|---|---|
| No optional check | 0 | 0 | 0 | 0 of 70 | 0 of 52 |
| Every check, for everyone | 1,639 | 27.3 | 707 | 70 of 70 | 52 of 52 |
| Fixed order | 223 | 0.8 | 96 | 0 of 70 | 34 of 52 |
| Hand-written rules | 223 | 2.3 | 3 | 0 of 70 | 34 of 52 |
| Information gain | 223 | 2.2 | 3 | 0 of 70 | 34 of 52 |
| Information gain per second | 223 | 0.8 | 96 | 0 of 70 | 34 of 52 |

In all ten runs, **no session was granted without every required check**, and no optional check was asked for after a required one failed or was missing.

**What this shows**

- **There are really two behaviours, not four.** Two strategies start with the face and two with the card. Information gain did no better than a short hand-written rule.
- **Gain per second has a real weakness.** It picks the face check because it is quick, but that check fails about 41% of genuine people, and each failure means a manual review. The measure counts seconds and uncertainty, not the cost of a wrong review.
- **No strategy caught a borrowed wallet.** Such visits look normal, so no check is suggested. This limit comes from the starting estimate, not the order.
- **Most prompts come from first visits:** 217 of the 223. Nothing is known about those visits, so a check is suggested.
- With logistic regression as the starting estimate, 5 of 70 borrowed wallets and 37 of 52 relayed requests are caught, but 312 genuine sessions are asked. Its probabilities were fitted on these same validation people, so this looks better than it is.

## Limits

- Everything is simulated, and two of the three checks rest on our own assumed figures. The estimates mostly recover what we put into the simulator.
- Phase 10 measured the computing part of each time, which is 1% or less. The person's part is still assumed, so all times stay provisional. "Gain per second" prefers the face on an unknown visit only if a photo takes under 5.5 seconds; we assumed 5. None may be used in a claim about speed.
- Validation people were also used to choose Phase 8 thresholds. The **test people were not used** in this phase. Phase 8 did score them, so Phase 12 must either say so or use new people.
- Borrowed wallets and relayed requests are treated as one kind of attack. A phone code helps only against the second, so its value is averaged.
- The local service cannot see where a visit comes from. The interface offers example visits, marked as simulated.
- The page reports the visit details and what staff saw on the card. False visit details can change the advice but not the decision.

## Run it again

```bash
backend/.venv/bin/python -m research.adaptive.evaluate --check   # about 2 seconds
backend/.venv/bin/python -m research.adaptive.prepare            # needs research/simulation/data/
```

`prepare` opens the files that hold every split, but drops test rows by their split before keeping any label.
