# Performance benchmarks

**Question:** how long does SHIELD's own work take on this computer, and how much memory does it need?

**Answer:** a whole session with every required check takes about **20 ms of computing** (95th percentile 41 ms). Adding a face photo makes it about 40 ms. Scanning the QR codes takes about **4.2 s** with a test camera. Waiting at the desk will therefore depend on scanning and on **people**, whose time has **not been measured**.

This measures the SHIELD application. The published `pqc-js-benchmarks` repository is separate and was not changed.

## Main results: 1 January 2027

Apple M1, 8 GB, mains power, Python 3.14.7, Node.js 26.1.0. 8 runs, 14,304 measured trials, no failures. Full table: [`TABLES.md`](../results/benchmarks/TABLES.md). Plots: [latency](../results/benchmarks/latency.png), [session steps](../results/benchmarks/session_steps.png), [timing model](../results/benchmarks/timing_model.png).

| What | Median | 95th percentile |
|---|---|---|
| Whole session, required checks only | 19.7 ms | 40.7 ms |
| Whole session, with a 640-pixel photo | 39.7 ms | 57.5 ms |
| Wallet signs the request (JavaScript) | 10.2 ms | 31.2 ms |
| Issuer signs a credential | 0.27 ms | 0.81 ms |
| All seven credential checks | 0.37 ms | 0.96 ms |
| Check the holder's proof | 0.09 ms | 0.36 ms |
| ML-KEM-768, lock and open a message (Python) | 0.04 and 0.05 ms | 0.04 and 0.08 ms |
| Face model alone | 9.9 ms | 10.8 ms |
| Policy decides | 0.0008 ms | 0.0008 ms |
| Prove the policy with Z3, once at start-up | 526 ms | too few trials |
| Simple risk rule; isolation forest | 0.014 ms; 7.5 ms | 0.016 ms; 10.5 ms |
| Memory of the service, without and with photos | 152 MB and 295 MB | largest 183 MB and 328 MB |

- **The wallet's signature is the largest part of a session**, and it varies most. ML-DSA-65 tries again until a signature is acceptable, so some take several times longer than others.
- **The policy, the ranking and most risk models cost almost nothing.**
- **Prompts:** the student approves one request in every session. Each optional check adds one. On simulated sessions, Phase 9 added about 14 for every 100 genuine sessions.

## Three kinds of time

| Kind | Status |
|---|---|
| Computing | **Measured** here |
| People: approving, showing a card, having a photo taken | **Assumed**, from the simulator. Not in any table here |
| QR scanning | **Measured with a test camera:** 20 scans of 13 codes, median 4.2 s. A video of the codes replaced the camera |
| Real camera: opening it, and reading codes that a person holds up | **Pending.** Needs a person |

The scan time is mostly our choice: 13 codes shown for 350 ms each. Looking for a code in one picture takes 31 ms. Every test scan started at the first code with perfect pictures, so a real scan will be slower.

**To time a real camera,** follow demo 10 in `docs/DEMO_GUIDE.md` about 20 times and choose **Save the times**. To repeat the test-camera timings: `npm run build`, then `npm run test:browser -- --timings 20`.

"Whole session" means every request from start to decision with no pause. It is not the time a student would wait.

## Costs for the ranking: only partly measured

The ranking now uses the measured computing time plus the time a person needs.

| Check | Computing, measured | Person, **assumed** |
|---|---|---|
| Face photo | 0.019 s | 5 s |
| University card | 0 s, a field in a request that is sent anyway | 15 s |
| Phone code | Not built | 20 s |

So the brief's "replace provisional costs with measured values" is **not finished**: 99% or more of each cost is still our guess. It matters. On a visit with unknown details, "gain per second" puts the face first only while a photo takes **less than 5.5 seconds**, and we assumed 5. With a new network and country the limit is 10.2 seconds.

**To finish it,** time at least 20 trials of each check with people who have agreed. This saves only seconds and the date:

```bash
backend/.venv/bin/python -m research.benchmarks.time_people staff_card_check
backend/.venv/bin/python -m research.benchmarks.time_people face_match
backend/.venv/bin/python -m research.adaptive.prepare    # puts the new times in the ranking
backend/.venv/bin/python -m research.adaptive.evaluate
```

## Method

- Each run starts a new service with a temporary register, a new Node.js process and a new Python process. One run at a time, with no other measurement beside it.
- Each operation has 10 warm-up trials and 40 measured ones in each run. Photo trials have 5 and 15, and the Z3 proof 1 and 3. Warm-up trials are saved and marked, but left out of the results.
- Single operations run in a different random order in each run.
- Every trial's answer is checked. A wrong answer would count as a failure.
- A 95th percentile is given only from 100 trials or more.
- The photos are of one computer-rendered person, enlarged. They show speed, not accuracy.

| Raw file | Contents |
|---|---|
| `raw/qr_scans.csv` | Every test-camera scan: time to open, to the first code and to the last, pictures searched, repeats |
| `raw/timings.csv` | Every trial: run, operation, size (bytes or pixels), warm-up, milliseconds, right answer |
| `raw/memory.csv` | Resident memory in megabytes, or the peak where the name says so |
| `raw/environment.json` | Hardware, versions, power, and the load before each run |

## Predicting the time from the size

A straight-line quantile regression was fitted on runs 1 to 5 and tested on runs 6 to 8, for each operation whose input size varied. It was compared with one number for each operation, and one number for each size.

- It beat a single number in 13 of 14 comparisons. The exception is the 95th percentile of reading a face.
- **For the median, it was no clear improvement on a simple table with one number per size**, and for photos it was worse: 0.98 ms against 0.65 ms of loss. Photos above 640 pixels are shrunk first, so the time stops growing and a straight line does not fit.
- For the 95th percentile it was slightly better than that table, by 0.16 ms or less.

The differences are far below anything a person would notice, so **the ranking does not use this model**.

## Limits

- One computer, one day, on mains power. Other computers, a phone wallet or battery power will differ.
- Other programs were open: the system load was 2.8 to 4.8 before the runs. This mostly affects the 95th percentiles.
- The wallet was timed in Node.js, not in a browser. The network is this computer's own, so there is no real network delay.
- The register held one or two students. A large register was not timed.
- Some slow trials come in groups within a run, so trials are not fully independent.

## Run it again

```bash
backend/.venv/bin/python -m research.benchmarks.run              # about two minutes; close other programs
backend/.venv/bin/python -m research.benchmarks.analyse          # tables and plots
backend/.venv/bin/python -m research.benchmarks.analyse --check  # repeats the saved tables from the raw timings
```

A new measurement gives slightly different numbers. The photo parts need the face models and rendered faces; see `research/face_comparison/README.md`.
