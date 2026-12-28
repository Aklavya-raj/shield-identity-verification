# SHIELD implementation plan

Thirteen phases from 14 December 2026 to 12 March 2027. Dates are planned; `PROGRESS.md` records actual ones.

This file condenses the full prompts in `SHIELD_Implementation_Plan_and_Claude_Code_Prompts.pdf`, kept outside the repository in the user's Downloads folder. Phase N is on page N + 4. If the two differ, follow the PDF or the user's latest instruction.

**Every phase:** read `CLAUDE.md` and `PROGRESS.md`, build, test, record real results including failures, update `PROGRESS.md`, then stop.

## Schedule

| Phase | Planned dates | Work | Depends on |
|---|---|---|---|
| 1 | 14–20 Dec | Audit and planning | none |
| 2 | 21–27 Dec | Local identity register | 1 |
| 3 | 28 Dec–3 Jan | Signed credentials | 2 |
| 4 | 4–10 Jan | Holder proof and replay protection | 3 |
| 5 | 11–17 Jan | Policy engine and Z3 | 4 |
| 6 | 18–24 Jan | Face comparison | 2 |
| 7 | 25–31 Jan | Synthetic sessions | 4 |
| 8 | 1–7 Feb | Risk models | 6, 7 |
| 9 | 8–14 Feb | Adaptive check ranking | 5, 8 |
| 10 | 15–21 Feb | Performance measurement | 3 |
| 11 | 22–28 Feb | Multi-frame QR and frontend | 9, 10 |
| 12 | 1–7 Mar | Comparative experiments | 11 |
| 13 | 8–12 Mar | Final review and submission | 12 |

**Schedule position.** Phase 1 finished on 28 December, eight days after its planned end, and Phase 2 is already past its planned end. The synopsis gives slack only to policy checks (1 week), face matching (2 weeks) and the cost model (3 weeks). Phases 2 to 4 are on the critical path, so do them first.

## Phases

D numbers refer to `CURRENT_PROJECT_AUDIT.md`; O numbers to `ARCHITECTURE.md`.

### Phase 2: Local identity register
- FastAPI, SQLite, SQLAlchemy and Pydantic, with migrations and separate routes, services, models, schemas and tests.
- Fictional students, public keys, credentials, expiry, revocation, sessions, challenges, decisions and audit events.
- Bind to 127.0.0.1, restrict browser origins, add a health endpoint, structured errors and demo records.
- Typed API client for the existing Next.js app. Update the README with start-up commands.
- Tests: registration, duplicates, invalid requests, expiry, and status before and after revocation.
- Also fix D3, D8, D9, D10, D13 and D14. Settle O2, O3 and O4.
- **Before moving on:** show a credential as active, revoke it, and confirm a fresh query returns the change.

### Phase 3: Signed credentials
- Separate issuer, wallet and verifier. Sign credentials with ML-DSA-65 using a deterministic serialization, and check them against a pre-installed issuer key.
- Keep private keys out of bundles, logs and Git. Run ML-KEM-768 as a separate experiment with HKDF and AES-256-GCM.
- Tests: valid, modified, wrong issuer, expired, revoked, key-establishment round trip, official test vectors.
- Also fix D2, D4, D7 and the crypto part of D12. Settle O1 first.
- **Before moving on:** a test report where the valid credential passes and the modified, expired, revoked and wrongly signed ones fail.

### Phase 4: Holder proof and replay protection
- Fresh challenge per request. The reply is bound to credential, verifier, request, session and challenge, and is consumed atomically.
- Clear failure reasons, privacy-preserving audit events, and pending, successful, rejected and unavailable states in the interface.
- Tests: valid, expired, repeated, wrong key, mismatched session and simultaneous replies. Replaces the fake check in D1 and the early "verified" log entry in D17.
- **Before moving on:** one success, one rejected repeat, and two simultaneous submissions with at most one success.

### Phase 5: Policy engine and formal checks
- Small policy language in Lark, compiled to a state machine. Define handling of missing evidence and malformed rules.
- Z3 checks that every grant has all compulsory evidence. Record assumptions, results, counterexamples and inconclusive cases.
- **Before moving on:** an example policy, a checked property, and a deliberately faulty control policy that Z3 catches.

### Phase 6: Face comparison
- Optional one-to-one check with OpenCV and ONNX Runtime: quality, detection, alignment, embedding, cosine similarity.
- Licensed model and data only. Split by person, calibrate on validation data, then fix the threshold. Protect templates.
- Measure false acceptance, false rejection, equal error rate and latency. Handle a missing camera or model. Fixes D5. Settle O5.
- **Before moving on:** record licence, split and calibration data. Mark metrics as pending if there is no suitable data.

### Phase 7: Synthetic authentication data
- Seeded simulator in `research/simulation`: 10,000 sessions, configurable to 20,000, covering normal and failing cases.
- Group-based splits, data dictionary, statistics and quality tests. Keep labels and post-decision fields out of model inputs.
- **Before moving on:** a repeat run reproduces the same data, and no subject appears in two splits.

### Phase 8: Risk model training
- Logistic regression, XGBoost and a PyTorch network under 100,000 parameters. Isolation Forest separately. Resolve `libomp` first.
- Calibrate on validation data, evaluate once on the held-out test set, and write a model card for each model.
- **Before moving on:** save split identifiers, model versions, results and calibration plots.

### Phase 9: Adaptive authentication
- Compare fixed order, simple rules, information gain, and information gain per unit of time. Rank only checks the policy permits.
- Label provisional costs until Phase 10. Explain each recommendation in plain language in the interface.
- **Before moving on:** show permitted checks, ranking and decision for one request, with required checks still compulsory.

### Phase 10: Performance benchmarking
- Measure signing, verification, key establishment, face inference, policy, model and whole-session time: median, mean, P95 and memory.
- Use warm-up and repeated trials, and keep raw data. Use quantile regression if there are enough samples, against a simple baseline.
- **Before moving on:** replace provisional costs with measured ones.

### Phase 11: Multi-frame QR and frontend
- Frames with session, number, total and bounded length. Handle duplicate, missing, reordered, mixed and late frames.
- Verify everything after assembly. Complete all screens. Test with the network disconnected. Fixes D1 (QR), D6, D11 and the rest of D12.
- **Before moving on:** show a complete and an incomplete scan, and confirm a copied QR alone cannot lead to a grant.

### Phase 12: Comparative experiments
- Four strategies on the same held-out sessions, thresholds fixed beforehand, compared at similar false acceptance rates.
- Report errors, median and P95 time, prompts, reviews, overhead, policy violations, confidence intervals and ablations.
- Write `research/EXPERIMENT_REPORT.md`, including negative results.
- **Before moving on:** confirm all strategies saw the same sessions and count every policy violation.

### Phase 13: Final review and submission
- Matrix linking each requirement to its file, test and evidence. Run every check. Prepare the README, diagrams, API and user guides, demo script, viva questions, paper draft and licence list.
- **Final check:** unfinished items are clearly marked. Nothing is pushed or released without explicit instruction.

## If time runs short

Protect the signed credential flow, policy checks, comparison of ranking methods and local measurements. Drop deep reinforcement learning, graph models and arithmetic optimisation first.

## Main risks

| Risk | Response |
|---|---|
| Schedule already behind | Finish Phases 2 to 4 before optional work |
| No suitable face dataset | Look for licences now; deliver the pipeline with metrics marked pending |
| 8 GB memory and about 31 GB free disk | One heavy job at a time; install packages only in the phase that needs them |
| Simulated data flatters the models | State the assumptions, and claim nothing about real users |
| Offline demo depends on the network | Test disconnected in Phase 11 |
