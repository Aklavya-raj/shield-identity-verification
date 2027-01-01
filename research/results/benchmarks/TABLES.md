# Phase 10: how long SHIELD takes on one computer

**No person or real camera is included.** Made by `research/benchmarks/analyse.py` from the raw timings.

Apple M1, 8 GB, Python 3.14.7, Node.js 26.1.0, AC Power. 8 runs, 14,304 measured trials, 0 failures.

All times are in milliseconds. *Between runs* is the lowest and highest median of a single run.

## Whole sessions, without any person

| Operation | Trials | Median | Mean | P95 | Between runs |
|---|---|---|---|---|---|
| Whole session, required checks only | 320 | 19.7 | 22.8 | 40.7 | 18.5 to 22.9 |
| Whole session, with advice | 320 | 23.9 | 26.2 | 45.8 | 19.9 to 26.8 |
| Whole session, with a face photo, 640 pixels | 120 | 39.7 | 41.6 | 57.5 | 34.8 to 44.7 |

## Requests to the local service, and the wallet

| Operation | Trials | Median | Mean | P95 | Between runs |
|---|---|---|---|---|---|
| Start a session | 320 | 2.29 | 2.45 | 3.12 | 2.20 to 2.56 |
| Send the challenge | 320 | 2.36 | 2.52 | 3.41 | 2.26 to 2.47 |
| Wallet signs the request (JavaScript) | 320 | 10.2 | 13.1 | 31.2 | 8.42 to 12.8 |
| Decide | 320 | 4.59 | 4.77 | 6.30 | 4.35 to 5.01 |
| Decide, with a face photo, 640 pixels | 120 | 23.6 | 24.2 | 26.3 | 23.3 to 24.1 |
| Suggest a check | 320 | 3.11 | 3.28 | 4.28 | 3.00 to 3.44 |

## Signatures and keys

| Operation | Trials | Median | Mean | P95 | Between runs |
|---|---|---|---|---|---|
| Issuer signs a credential | 320 | 0.27 | 0.35 | 0.81 | 0.25 to 0.31 |
| Check the issuer's signature | 320 | 0.0795 | 0.0797 | 0.0827 | 0.0769 to 0.0825 |
| All seven credential checks, with the register | 320 | 0.37 | 0.49 | 0.96 | 0.36 to 0.60 |
| Check the holder's proof | 320 | 0.0883 | 0.14 | 0.36 | 0.0853 to 0.34 |
| ML-KEM-768: lock a message (Python), 7,300 bytes | 320 | 0.0363 | 0.0364 | 0.0372 | 0.0353 to 0.0368 |
| ML-KEM-768: open a message (Python), 7,300 bytes | 320 | 0.0462 | 0.0502 | 0.0772 | 0.0437 to 0.0503 |
| ML-KEM-768: lock a message (JavaScript), 7,300 bytes | 320 | 0.68 | 0.69 | 0.76 | 0.62 to 0.71 |
| ML-KEM-768: open a message (JavaScript), 7,300 bytes | 320 | 0.84 | 0.85 | 0.93 | 0.77 to 0.90 |

## Face check

| Operation | Trials | Median | Mean | P95 | Between runs |
|---|---|---|---|---|---|
| Read a face from a photo, 640 pixels | 120 | 19.0 | 20.2 | 22.8 | 18.5 to 21.5 |
| Face model alone, 112 pixels | 320 | 9.94 | 10.1 | 10.8 | 9.84 to 10.4 |

## Policy, ranking and risk models

| Operation | Trials | Median | Mean | P95 | Between runs |
|---|---|---|---|---|---|
| Policy decides | 320 | 0.0008 | 0.0008 | 0.0008 | 0.0008 to 0.0008 |
| Prove the policy (once, at start-up) | 24 | 525.7 | 536.1 | too few trials | 512.5 to 571.0 |
| Rank the optional checks | 320 | 0.0216 | 0.0233 | 0.0242 | 0.0207 to 0.0228 |
| Risk: simple rule | 320 | 0.0144 | 0.0151 | 0.0159 | 0.0139 to 0.0151 |
| Risk: logistic regression | 320 | 0.0144 | 0.0149 | 0.0155 | 0.0138 to 0.0151 |
| Risk: XGBoost | 320 | 0.0583 | 0.0604 | 0.0681 | 0.0567 to 0.0653 |
| Risk: neural network | 320 | 0.0189 | 0.0190 | 0.0198 | 0.0184 to 0.0195 |
| Risk: isolation forest | 320 | 7.53 | 8.51 | 10.5 | 7.31 to 8.45 |

## Memory

| Process | After | Median | Largest |
|---|---|---|---|
| Node.js wallet and desk, peak | sessions without a photo | 160 MB | 181 MB |
| SHIELD service | sessions without a photo | 152 MB | 183 MB |
| SHIELD service | sessions with a photo | 295 MB | 328 MB |
| Python, all single operations, peak | everything, models included | 392 MB | 439 MB |

## Predicting the time from the size

Fitted on runs 1 to 5, tested on the later runs. The loss is the pinball loss in milliseconds; lower is better. The last column should be close to 50% or 95%.

| Operation | Percentile | Regression | One number | One number per size | Held-out trials within the regression |
|---|---|---|---|---|---|
| Read a face from a photo | P50 | 0.9775 | 1.7502 | 0.6495 | 50% |
| Read a face from a photo | P95 | 0.6431 | 0.5612 | 0.7992 | 88% |
| ML-KEM-768: open a message (JavaScript) | P50 | 0.0206 | 0.0254 | 0.0206 | 44% |
| ML-KEM-768: open a message (JavaScript) | P95 | 0.0204 | 0.0230 | 0.0206 | 96% |
| ML-KEM-768: open a message (Python) | P50 | 0.0008 | 0.0044 | 0.0009 | 78% |
| ML-KEM-768: open a message (Python) | P95 | 0.0011 | 0.0016 | 0.0012 | 97% |
| ML-KEM-768: lock a message (JavaScript) | P50 | 0.0174 | 0.0218 | 0.0174 | 54% |
| ML-KEM-768: lock a message (JavaScript) | P95 | 0.0176 | 0.0195 | 0.0182 | 96% |
| ML-KEM-768: lock a message (Python) | P50 | 0.0007 | 0.0043 | 0.0007 | 57% |
| ML-KEM-768: lock a message (Python) | P95 | 0.0009 | 0.0016 | 0.0010 | 99% |
| Decide, with a face photo | P50 | 0.5300 | 1.6738 | 0.2855 | 75% |
| Decide, with a face photo | P95 | 0.3165 | 0.3780 | 0.3187 | 100% |
| Whole session, with a face photo | P50 | 3.3049 | 3.4639 | 3.2993 | 55% |
| Whole session, with a face photo | P95 | 1.1893 | 1.2109 | 1.2196 | 98% |

## Scanning the QR codes, with a test camera

20 complete scans of 13 codes in headless Chrome. A video of the codes replaced the camera, so the pictures were perfect and every scan started at the first code. Each code was shown for 350 ms, as in the wallet, and that sets most of the time. With this few scans no 95th percentile is given.

| | Median | Lowest | Highest |
|---|---|---|---|
| From the first code to the last | 4,162 ms | 4,125 ms | 4,204 ms |
| Look for a code in one picture | 31 ms | 31 ms | 32 ms |
| Pictures searched for one scan | 60 | 59 | 61 |

## Not measured

- A real camera: how long it takes to open, and to read codes that a person holds up.
- People: how long they take to reply, show a card or have a photo taken.
