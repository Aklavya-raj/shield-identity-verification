# Simulated records-desk sessions

**The sessions are simulated. Nobody was observed at a records desk.** They exist to train and compare the risk models of Phase 8 and the adaptive checks of Phase 9. Phase 12 uses new ones, made the same way from group B. Results on them do not show how SHIELD would perform with real students.

Three kinds of evidence go into them, and they are kept apart:

| Part | Basis |
|---|---|
| When a person returns, and whether their device, network or country is new | **Real patterns** from a public login dataset |
| What the compulsory checks decide, and how long the service takes | **Measured**: each scenario was played 40 times against the real service |
| Face check results | **Measured** in Phase 6, on computer-rendered faces |
| How often each scenario happens, and how long people take to reply | **Assumed** by us |
| Staff card check and code to a registered phone | **Assumed**. The card check was built in Phase 9 but not measured; the code is not built |

## The login dataset

Wiefling, Jørgensen, Thunem and Lo Iacono, *Login Data Set for Risk-Based Authentication*, version 1.0.0 (2022), [doi:10.5281/zenodo.6782156](https://doi.org/10.5281/zenodo.6782156), licence CC BY 4.0. Described in "Pump Up Password Security!", ACM TOPS 2022, [doi:10.1145/3546069](https://doi.org/10.1145/3546069).

It covers logins at a Norwegian online service from February 2020 to February 2021. The published description says more than 33 million attempts; the file we downloaded has 31,269,264 rows. The authors replaced the addresses, devices and user numbers with artificial ones, but kept how often each occurs for each user. So the **patterns are real and the values are not**. The file is not in this repository.

`login_patterns.py` checks the download against its published MD5 value, then keeps 1 user in 100 and every user with a confirmed account takeover. A hash of the user number puts each user in one of two groups:

- **Group A** shapes the simulated sessions.
- **Group B** shapes none of the sessions described here. It tested the Phase 8 models on login data they were not made from, and it shapes the held-out sessions of Phase 12.

| Successful logins by returning users | Group A, normal | Group A, takeover | Group B, normal | Group B, takeover |
|---|---|---|---|---|
| Logins | 45,138 | 44 | 44,283 | 37 |
| New device | 20.1% | 50.0% | 21.0% | 45.9% |
| New network | 10.5% | 84.1% | 10.6% | 91.9% |
| New country | 0.8% | 77.3% | 0.8% | 89.2% |
| A failed attempt in the last 24 hours | 12.7% | 20.5% | 13.2% | 10.8% |
| Median days since the last login | 5.0 | 30.8 | 5.9 | 18.9 |

The whole table has only **141 confirmed takeovers**. One was a failed login and is left out. In 59 more, the user had no earlier normal login to compare with, which leaves 81.

"Device" means the kind of device, system and browser, without version numbers. Successful logins from an address marked as an attacker's, but not confirmed as a takeover, are left out because it is unclear who made them.

## How a session is made

1. Each made-up student follows the logins of one real group A user with 4 to 40 logins.
2. Each visit gets a scenario, drawn with the shares below. A first visit is never an attack.
3. The decision is the one the real service gave for that scenario. Service time is drawn from the measured times.
4. An attacker using their own device takes the pattern of a real account takeover. In a relayed request, only the network and country come from the takeover. Someone holding the student's own wallet looks exactly like the student.
5. Each optional check gets the result it would have given, whether or not a method later chooses to use it.

## Result: 31 December 2026, 10,000 sessions, seed 7

| Split | People | Sessions | Attacks | Attacks that pass every compulsory check |
|---|---|---|---|---|
| Train | 695 | 6,025 | 716 | 386 |
| Validation | 231 | 1,938 | 214 | 122 |
| Test | 231 | 2,037 | 243 | 132 |

| Scenario | Planned share | Sessions | Real service decided |
|---|---|---|---|
| Normal | 78% | 7,955 | `GRANT` |
| Slow reply, second request answered | 4% | 399 | `GRANT` |
| No reply | 2% | 193 | `REVIEW` |
| Expired credential | 2% | 182 | `DENY` |
| Outdated reference | 1% | 98 | `DENY` |
| Copied credential | 3% | 261 | `DENY` |
| Old reply sent again | 1% | 84 | `DENY` |
| Forged credential | 1% | 88 | `DENY` |
| Revoked credential | 1% | 100 | `DENY` |
| **Borrowed wallet** | 4% | 373 | **`GRANT`** |
| **Relayed request** | 3% | 267 | **`GRANT`** |

The planned shares apply to return visits. The 1,157 first visits are never attacks.

**What this shows:** the compulsory checks stop all 533 attacks that lack the student's working wallet. They stop none of the 640 that use it. Only those 640 are left for a risk model or an optional check to find.

**How telling each input is alone**, among sessions that pass the compulsory checks (0.5 is no better than guessing): reply time 0.67, new network 0.65, new country 0.65, first visit 0.57, all others 0.55 or less.

Missing values and class sizes, with a plot: [`TABLES.md`](../results/simulation/TABLES.md).

## Files

`data/` is not in Git, except that the sessions Phase 8 scored are copied to `research/risk_models/frozen/`. The commands below create it again, and `simulation_summary.json` holds the SHA-256 value of each file.

**`sessions.csv`**: what is known before a decision.

| Column | Meaning | Model input |
|---|---|---|
| `session_id`, `subject_id` | Made-up numbers | No |
| `split` | `train`, `validation` or `test` | No |
| `passed_compulsory` | 1 if every compulsory check passed. Used only to choose which sessions a model scores | No |
| `hour`, `weekday` | Time of the visit; Monday is 0 | Yes |
| `first_visit` | 1 if there was no earlier visit | Not used in Phase 8 |
| `days_since_last` | Days since the last normal visit; 0 on a first visit | Yes |
| `new_device`, `new_network`, `new_country` | 1 if not seen before for this person | Yes |
| `failed_tries_24h` | Failed attempts in the 24 hours before | Yes |
| `requests_sent` | Requests the desk had to send | Not used in Phase 8 |
| `reply_seconds` | Time to the reply that counted; empty if none came | Yes |
| `service_ms` | Computing time of the service | No |

**`labels.csv`**: the answers, never given to a model as input. `scenario`, `genuine`, `policy_result`, `policy_reason`.

**`optional_checks.csv`**: one row for each session and optional check. `result` is `passed`, `failed` or `missing`; `seconds` is the time it would take; `basis` says whether it was measured or assumed.

**Two columns must not be model inputs.** Phase 8 found that `first_visit` and `requests_sent` only repeat rules of this simulator: a first visit is never an attack, and only genuine students need a second request. A model would learn those rules, not attackers.

## Checks on the data

The simulator refuses to write anything if:

- a person is in two splits, or a session number is repeated;
- labels or optional checks do not line up with the sessions;
- an answer is listed as a model input, or a value is impossible;
- one input alone almost separates attacks from genuine sessions (area under the curve above 0.95).

Each real takeover is also used in one split only. `backend/tests/test_simulation.py` tests these rules without the download.

## Limits

- Website logins stand in for visits to a desk. People may visit a records desk far less often, and at other times.
- The scenario shares are ours. Attacks are much more common here than in real life, so a precision or an alarm rate measured on this data does not carry over.
- Reply times are assumed. **How well a model catches borrowed wallets here depends mostly on that assumption**, because nothing else sets them apart. The assumed median reply is 8 seconds against 7 for the student, so most should be hard to catch.
- Few real takeovers exist, so each is reused, up to 19 times for attackers on their own device. For those attacks, train draws on 27 real takeovers, validation on 9 and test on **only 8**. The attacks are far less varied than their number suggests.
- The takeovers are those the service's own team confirmed. Others may be hidden among the normal logins.
- Optional checks are drawn independently of each other and of the visit. Real checks may fail together.

## Run it again

Download `rba-dataset.zip` (1.1 GB) from the Zenodo page into `research/simulation/data/`, then:

```bash
backend/.venv/bin/python research/simulation/measure_service.py   # about 25 seconds, needs Node.js
backend/.venv/bin/python research/simulation/login_patterns.py    # about 90 seconds
backend/.venv/bin/python research/simulation/simulate.py --sessions 10000 --seed 7
```

`--sessions` accepts 1,000 to 20,000. The same seed and input files give the same data. New service timings change `service_ms` and the face check's seconds.
