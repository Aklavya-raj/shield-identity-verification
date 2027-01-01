# The simulated sessions: missing values and class sizes

**Simulated.** Made by `research/simulation/describe.py`. The sessions themselves were not changed.

## Missing values

| | Train | Validation | Test |
|---|---|---|---|
| `reply_seconds` | 118 (2.0%) | 37 (1.9%) | 38 (1.9%) |
| `face_match` gave no result | 96 (1.6%) | 27 (1.4%) | 39 (1.9%) |
| `staff_card_check` gave no result | 133 (2.2%) | 35 (1.8%) | 43 (2.1%) |
| `registered_phone_code` gave no result | 359 (6.0%) | 115 (5.9%) | 127 (6.2%) |

Never empty: `hour`, `weekday`, `first_visit`, `days_since_last`, `new_device`, `new_network`, `new_country`, `failed_tries_24h`, `requests_sent`, `service_ms`. A reply time is empty only when nobody replied; exceptions: 0. Those sessions are never given to a risk model, so nothing was filled in. A check without a result is kept as its own outcome.

## Sessions by class

| | Train | Validation | Test |
|---|---|---|---|
| All sessions | 6,025 (100.0%) | 1,938 (100.0%) | 2,037 (100.0%) |
| Attacks | 716 (11.9%) | 214 (11.0%) | 243 (11.9%) |
| Attacks that pass every required check | 386 (6.4%) | 122 (6.3%) | 132 (6.5%) |

## Sessions by scenario

| | Train | Validation | Test |
|---|---|---|---|
| Normal | 4,777 (79.3%) | 1,558 (80.4%) | 1,620 (79.5%) |
| Slow reply | 243 (4.0%) | 81 (4.2%) | 75 (3.7%) |
| No reply | 118 (2.0%) | 37 (1.9%) | 38 (1.9%) |
| Expired credential | 114 (1.9%) | 28 (1.4%) | 40 (2.0%) |
| Outdated reference | 57 (0.9%) | 20 (1.0%) | 21 (1.0%) |
| Copied credential (attack) | 158 (2.6%) | 47 (2.4%) | 56 (2.7%) |
| Replayed reply (attack) | 52 (0.9%) | 18 (0.9%) | 14 (0.7%) |
| Forged credential (attack) | 56 (0.9%) | 15 (0.8%) | 17 (0.8%) |
| Revoked credential (attack) | 64 (1.1%) | 12 (0.6%) | 24 (1.2%) |
| Borrowed wallet (attack) | 228 (3.8%) | 70 (3.6%) | 75 (3.7%) |
| Relayed request (attack) | 158 (2.6%) | 52 (2.7%) | 57 (2.8%) |

![Sessions by scenario](classes.png)
