# SHIELD progress log

**Current state:** all 13 phases are built and reviewed. Still missing: times and scans that need people, the face check on real people, and a rehearsal. The university's report and slides are drafted outside this repository. **Next:** the unresolved issues in `COMPLETION_REPORT.md`.

To resume: read `CLAUDE.md`, this file and the next phase in `FINAL_IMPLEMENTATION_PLAN.md`, then check `git status`.

| Phase | Planned | Status | Finished |
|---|---|---|---|
| 1 Audit and planning | 14–20 Dec 2026 | Complete | 28 Dec 2026 |
| 2 Identity register | 21–27 Dec 2026 | Complete | 28 Dec 2026 |
| 3 Signed credentials | 28 Dec–3 Jan | Complete | 29 Dec 2026 |
| 4 Holder proof | 4–10 Jan | Complete | 29 Dec 2026 |
| 5 Policy and Z3 | 11–17 Jan | Complete | 29 Dec 2026 |
| 6 Face comparison | 18–24 Jan | Complete; real people not measured | 29 Dec 2026 |
| 7 Synthetic data | 25–31 Jan | Complete; login patterns are real, sessions are simulated | 31 Dec 2026 |
| 8 Risk models | 1–7 Feb | Complete; no trained model beats the simple rule at matched thresholds, a comparison added after earlier test use | 31 Dec 2026 |
| 9 Adaptive ranking | 8–14 Feb | Complete; times are provisional and no improvement is claimed | 1 Jan 2027 |
| 10 Benchmarking | 15–21 Feb | Computing and test-camera scans measured; people's times and a real camera pending | 1 Jan 2027 |
| 11 QR and frontend | 22–28 Feb | Complete; tested with a video in place of the camera | 1 Jan 2027 |
| 12 Experiments | 1–7 Mar | Complete, on simulated sessions with assumed times; no benefit from AI ranking | 1 Jan 2027 |
| 13 Final review | 8–12 Mar | Complete; items that need people or a team decision are open | 1 Jan 2027 |

## Phase 1: 28 December 2026

**Done**
- Created local branch `major-project-shield` and committed the earlier minor project work as a baseline (`b5134f6`). `main` is unchanged and nothing was pushed.
- Audited the source, tests, documents and tooling. Found 15 defects, D1 to D15.
- Wrote `CLAUDE.md` and four documents in `docs/`. Added an entry to `memory.md`.
- Created a Python 3.14 virtual environment at `backend/.venv` with FastAPI, uvicorn, httpx and pytest, for Phase 2. Git ignores it.

**Evidence**

| Check | Result |
|---|---|
| `npx vitest run` | 43 of 43 passed |
| `npx tsc --noEmit` | Passed |
| `npm run build` | Passed |
| Built app, request `/` | HTTP 200 |
| `npm run lint` | Failed: ESLint not installed |
| 7-layer ID with two different people | Same ID both times (D2) |
| HMAC-SHA3 against Python `hmac` | Differs for keys over 136 bytes (D4) |
| Later Python packages on M1, Python 3.14 | All resolve in a dry run; not installed |

**Not tested:** interface clicks, live camera, offline use, Node.js 22.

No SHIELD feature code was written in this phase.

## Phase 2: 28 December 2026

**Done**
- FastAPI service in `backend/` with separate routes, services, schemas, database models, an Alembic migration and tests.
- Register for fictional students, references, ML-DSA-65 public keys, credentials, expiry, revocation, sessions, one-time challenges, decisions and hash-linked audit events.
- Issuer password (scrypt) with a 30-minute sign-in, needed to enrol, issue, revoke and read the audit log.
- Commands: `migrate`, `set-issuer-password`, `seed`, `check-audit`, `serve`.
- Typed client in `lib/shield/api/` and an Identity Register tab. The existing tabs remain.
- Fixed D3, D8, D10, D13. D2, D9, D14 and D15 are partly addressed; see `CURRENT_PROJECT_AUDIT.md`.

**Checkpoint met:** in the browser, a credential was issued as active, then revoked, and a fresh status query returned revoked.

**Evidence** (Node.js 26.1.0, Python 3.14.7)

| Check | Result |
|---|---|
| Backend tests | 72 of 72 passed |
| Frontend tests | 56 of 56 passed (43 earlier, 13 new) |
| Typecheck, production build | Passed |
| `npm run lint` | 0 errors, 22 warnings, all in earlier code |
| Six safety rules broken on purpose, one at a time | Tests failed each time, as they should |
| Browser run in headless Chrome | Passed; no page errors and no requests to other computers |

**Limits**
- No signature is checked, so decisions are only DENY or REVIEW. Consuming a challenge does not show who replied.
- Issuing in the interface creates a key pair and discards the private half, because there is no wallet yet.
- The audit log cannot show by itself that its newest entries were removed. Someone who can edit the database file could rebuild it.
- The verification routes need no sign-in. Any program on this computer can start sessions.

**Not tested:** Node.js 22, live camera, Safari and Firefox, running with the network off.

**Open:** `npm audit` reports known vulnerabilities in Next.js 16.0.10 and other packages. Upgrading is a separate decision. `pnpm-lock.yaml` is out of date and unused, and is kept until the user agrees to remove it.

### Additions to Phases 1 and 2: 28 December 2026

**Done**
- `IDENTITY_RECORD_TRACE.md` and its diagram: one fictional record followed from the form to the card, QR code, exports and audit trail. Found D17.
- Identity Register tab: look up and correct a reference, and a Verifier view that needs no sign-in.
- The issuer's records now clear from the screen when the sign-in ends. Before, they stayed until the next request.
- `serve --sign-in-minutes 1-30`, to demonstrate expiry. It can only shorten the sign-in.
- Fixed: `seed` failed with `duplicate_public_key` if a demo student's reference had been corrected.
- `DEMO_GUIDE.md` with the steps for each demonstration.

**Evidence**

| Check | Result |
|---|---|
| Backend tests | 78 of 78 passed (6 new). The new seed test fails with the old code |
| Frontend tests | 56 of 56 passed |
| Typecheck, production build | Passed |
| `npm run lint` | 0 errors, 22 warnings, all in earlier code |
| Reference correction in headless Chrome | Old reference not found; same student ID, credential ID and status under the new one |
| Restart in headless Chrome | Original still revoked, replacement active |
| Expiry in headless Chrome | Records cleared with no request sent; verifier could still check. Used a 15-second sign-in; the one-minute option was checked separately |

**No automatic test:** clearing the screen at expiry. The trace used Chrome's test pattern, not a real camera.

### Maintenance: 28 December 2026

- Committed Phases 1 and 2 on `major-project-shield`. Nothing was pushed.
- Removed `pnpm-lock.yaml` (D9).
- Upgraded Next.js, its compiler package and its ESLint rules from 16.0.10 to 16.5.3. Turned off its new habit of writing an `AGENTS.md` file.

| Check on 16.5.3 | Result |
|---|---|
| Backend and frontend tests | 78 of 78 and 56 of 56 passed |
| Typecheck, production build | Passed |
| `npm run lint` | 0 errors, 22 warnings, as before |
| Record trace and demos 1 and 2, production build | Passed; no page errors |
| Demo 3 (expiry), `npm run dev` | Passed; no page errors |
| `npm audit` | 12 affected packages, down from 18. None is Next.js |

**Still reported by `npm audit`:** jsPDF, zod and Vitest need major-version upgrades. browserslist, cross-spawn, lodash and source-map-js have compatible fixes, applied below.

**Later the same day**
- Removed Vercel Analytics (D11). In headless Chrome, `npm run dev` now makes no outside request.
- Applied the four compatible fixes. `npm audit` now lists 8 packages, all from jsPDF, zod and Vitest, which need major upgrades.
- Tests (78 and 56), typecheck, lint, build, the record trace and demo 3 all passed again.

## Phase 3, library check only: 28 December 2026

**Question (O1):** can the Python service check ML-DSA-65 signatures itself? **Answer: yes,** with `cryptography` 51.0.1. No SHIELD code was written and the library is not yet in `backend/requirements.txt`.

Run in a separate environment on the M1 with Python 3.14.7, against `@noble/post-quantum` 0.7.1.

| Check | `cryptography` | `@noble/post-quantum` |
|---|---|---|
| NIST ACVP key generation | 25 of 25 | 25 of 25 |
| NIST ACVP signature checking, standard form | 15 of 15 | 15 of 15 |
| NIST ACVP signatures accepted, standard form | 30 of 30 | Not run |
| Wycheproof signature checking (79 valid, 131 invalid) | 210 of 210 | 210 of 210 |
| Accepts the other library's signatures | 100 of 100 | 100 of 100 |
| Same public key from the same seed | 100 of 100 | |
| Changed signature, message, key or context | All refused | Changed signature refused, 100 of 100 |

Median times over 300 runs: key generation 0.10 ms, signing 0.29 ms, checking 0.08 ms. This is a quick measurement, not a Phase 10 benchmark.

**Notes for the rest of Phase 3**
- `verify` raises `InvalidSignature` for a bad signature, and loading a key or using a context over 255 bytes can raise `ValueError`. Treat both as a refusal.
- `cryptography` keeps private keys as 32-byte seeds; `@noble/post-quantum` uses 4,032-byte expanded keys. Exchange seeds, or keep each key in one library.
- Signing is randomised, so the same credential gives a different signature each time.
- The same package has ML-KEM-768, HKDF and AES-256-GCM for the separate experiment. ML-KEM was not tested.
- Not tested: the pre-hash form, which SHIELD does not use.

## Phase 3, main part: 28 December 2026

**Done**
- The issuer signs each credential with ML-DSA-65. The signing key is encrypted with the issuer password and is in memory only while the issuer is signed in.
- The verifier checks the exact signed text with an issuer key installed in advance, then asks the register. `CREDENTIAL_FORMAT.md` describes it.
- A wallet on the Identity Register tab makes its own key and holds the credential. Only its public key is sent.
- `POST /credentials/check` for the verifier. A decision now needs the whole signed credential, not only its ID.
- Migration `0002`. `set-issuer-password` creates the signing key, and `seed` asks for that password.
- NIST ML-DSA-65 vectors now run in both test suites from one file (part of D12).
- The final research paper's findings are in `memory.md`, section 11.

**Checkpoint met.** Each case ran in the automatic tests and in headless Chrome against the real service:

| Credential | Expected | Result |
|---|---|---|
| Valid | All checks pass; `REVIEW`, holder not proven | As expected |
| Modified (reference changed) | Refused, `signature_invalid` | As expected |
| Expired | Refused, `credential_expired` | As expected |
| Revoked | Refused, `credential_revoked` | As expected |
| Signed by another key, naming our issuer | Refused, `signature_invalid` | As expected |
| Signed by and naming another issuer | Refused, `issuer_not_trusted` | As expected |
| Reference corrected after issue | Refused, `reference_out_of_date` | As expected |

**Evidence** (Node.js 26.1.0, Python 3.14.7)

| Check | Result |
|---|---|
| Backend tests | 133 of 133 passed |
| Frontend tests | 75 of 75 passed |
| NIST vectors, both suites | 25 key generation and 15 signature checks passed |
| Typecheck, production build | Passed |
| `npm run lint` | 0 errors, 22 warnings, all in earlier code |
| Eight safety rules broken on purpose, one at a time | Tests failed each time, as they should |
| Upgrade of a Phase 2 register with the real commands | Records kept; old credentials marked as not signed |
| Headless Chrome | No page errors, no outside requests, wallet's private key not sent |

**Limits:** listed in `CREDENTIAL_FORMAT.md`. The main one is that a copied credential still passes these checks until Phase 4.

**Not tested:** Node.js 22, Safari and Firefox, running with the network off.

## Phase 3, remaining part: 29 December 2026

**Done**
- ML-KEM-768 experiment with HKDF-SHA-256 and AES-256-GCM, in TypeScript and Python. Method, results and limits are in `research/key_establishment/README.md`. The PQC tab has a step that encrypts a message.
- D4: HMAC-SHA3 now comes from `@noble/hashes` 2.4.0, already installed as part of `@noble/post-quantum` and now listed directly.
- D2, D7, D16: the pipeline uses random secrets made for each page visit (`lib/page-secrets.ts`). They are never exported.
- D12, crypto part: published vectors for ML-KEM-768 and HMAC-SHA3-256, and known values worked out separately in Python for the pipeline and GSP ID.
- D18: masked phone and PAN values keep only the last two characters. Dates and email addresses are hidden completely.
- Simulated pipeline values are labelled wherever they appear: the pipeline, ID card, its QR code and file, Mentor Checklist, activity log and PQC tab. The 7-layer option is off unless real crypto is on. The PQC tab says its keys are temporary and not the issuer's.
- D19: the 7-layer formula now uses the root key and time salt as HMAC keys. The identity training data, its generator and notebook were updated to match, including the D4 fix. The other three datasets came out unchanged.

**Evidence** (Node.js 26.1.0, Python 3.14.7)

| Check | Result |
|---|---|
| Backend tests | 195 of 195 passed |
| Frontend tests | 164 of 164 passed |
| Experiment, 200 rounds in each of four directions | 800 of 800 opened; 3,200 of 3,200 changed or misdirected messages refused |
| Typecheck, production build | Passed |
| `npm run lint` | 0 errors, 22 warnings, all in earlier code |
| Twelve rules broken on purpose, one at a time | Tests failed each time, as they should |
| App against the Python training data | All 45 identity records match |
| Built page files searched for issuer key material | None found. No key, database or `.env` file is in Git history |
| Headless Chrome | Simulated labels appear in simulated mode and not in real mode. All five input types were masked in both exports. Two people got different IDs, and the same person the same one; a refresh changed it; no plain hash in the export; changed message refused; no page errors or outside requests |

**Limits:** the pipeline's hash and GSP ID now change on every refresh. The encrypted message does not show who sent it. Speed was not measured.

**Not tested:** Node.js 22, Safari and Firefox, running with the network off.

## Phase 4: 29 December 2026

**Done**
- The wallet signs a fresh challenge bound to the credential, verifier, purpose, session and challenge. The service rebuilds the signed text itself. `CREDENTIAL_FORMAT.md` describes it.
- One request now uses up the challenge, checks everything and decides, in one transaction. The separate route that used up a challenge without a proof was removed.
- Each decision records the outcome of every check: passed, failed, missing or not reached. Migration `0003`.
- Interface: the wallet asks the holder before signing, and the verifier sees pending, proven, refused and unavailable states.
- Fixed D1 and D17: the QR tab no longer claims to verify anything.

**Checkpoint met,** in the automatic tests and in headless Chrome against the real service:

| Case | Result |
|---|---|
| Good proof | Holder proven; `REVIEW`, because there is no policy engine yet |
| Same reply again | Refused, `challenge_already_used`, and logged |
| Eight simultaneous replies (tests only) | One decision, seven refused |
| Copied credential, another person's wallet | `DENY`, `holder_proof_invalid` |
| Late reply | Refused, `challenge_expired`; a fresh request works |
| Holder refuses | `REVIEW`, `holder_proof_missing` |
| Service stopped | Shown as unavailable; nothing decided |

**Evidence** (Node.js 26.1.0, Python 3.14.7)

| Check | Result |
|---|---|
| Backend tests | 213 of 213 passed |
| Frontend tests | 168 of 168 passed |
| One worked example checked in both languages | Same text; the TypeScript signature is accepted in Python |
| Typecheck, production build | Passed |
| `npm run lint` | 0 errors, 22 warnings, all in earlier code |
| Nine rules broken on purpose, one at a time | Eight caught at first. The ninth, ignoring the verifier's name, showed a missing test, now added; it is then caught |
| Headless Chrome | No page errors, no outside requests |

**Limits:** a borrowed wallet passes, relay attacks are not prevented, and verifiers do not sign in. See `CREDENTIAL_FORMAT.md`.

**Not tested:** Node.js 22, Safari and Firefox, running with the network off. The 60-second limit was tested with a moved clock, not by waiting.

## Phase 5: 29 December 2026

**Done**
- A small policy language read by Lark 1.3.1, turned into a state machine, and checked by Z3 5.5.0. `POLICY.md` describes it.
- The policy now makes every decision. A good credential with a good holder proof gives the first `GRANT`.
- The service does not start with a policy that is malformed, or that Z3 does not prove.
- Each decision stores the version of the exact policy text, and the verifier sees it.
- New command `check-policy`, which prints each result and any counterexample.

**Checkpoint met**

| Item | Result |
|---|---|
| Example policy | `records_desk.policy`, 19 states |
| Checked property | "A grant needs every required check to have passed" is proved, with six other rules |
| Faulty control policy | `faulty_control.policy` leaves out the holder proof. Z3 finds the grant without it, and the service refuses to start |

**Evidence** (Node.js 26.1.0, Python 3.14.7)

| Check | Result |
|---|---|
| Backend tests | 258 of 258 passed |
| Frontend tests | 168 of 168 passed |
| All 6,561 combinations of evidence, without Z3 | Decided as expected |
| 200 random policies, Z3 against direct counting | Same answers |
| Typecheck, production build | Passed |
| `npm run lint` | 0 errors, 22 warnings, all in earlier code |
| Twelve rules broken on purpose, one at a time | Eleven caught at first. The twelfth, counting a check that never ran as passed, showed a missing test, now added; it is then caught |
| Headless Chrome with the real service | Good proof `GRANT`; repeat refused; holder refuses `REVIEW`; copied and revoked credentials `DENY`; stopped service decides nothing. No page errors or outside requests |

**Found and fixed while building:** the first version of the language accepted words run together, such as `failedor`. It now refuses them.

**Limits:** the proof covers the policy, not the checks that feed it. The limits of Phase 4 still apply: a borrowed wallet would now get a `GRANT`. See `POLICY.md`.

**Not tested:** Node.js 22, Safari and Firefox, running with the network off.

## Phase 6: 29 December 2026

**Done**
- An optional one-to-one face check in the local service: find the face, check quality, align, compare. YuNet through OpenCV 5.1.0, SFace through ONNX Runtime 1.32.0.
- Settled O5. All licences allow this project's use. Testing uses computer-rendered faces, so no real person's photo was needed.
- Templates are encrypted with AES-256-GCM, tied to one student and one model, and stored only with agreement. They can be removed. Photos are never stored, and neither is the score.
- The policy lists `face_match` as optional. A mismatch gives `REVIEW`. Z3 proves that a failed optional check never leads to a grant. Migration `0004`.
- The face is compared only after the holder proof has passed.
- Fixed D5: the camera tab no longer shows "98.5% confidence" or "Encrypted: Yes".

**Checkpoint met:** licences, split and calibration are recorded in `research/face_comparison/README.md`. Metrics for real people are **pending**.

| Measured on 400 rendered people, threshold 0.517 | Result |
|---|---|
| Different people wrongly matched | 0.096% (target 0.1%) |
| Same person not matched | **41.3%**, a weak result on hard pictures |
| Equal error rate | 9.2% |
| Time per picture | median 12.2 ms, P95 17.0 ms |

**Evidence** (Node.js 26.1.0, Python 3.14.7)

| Check | Result |
|---|---|
| Backend tests | 289 of 289 passed |
| Frontend tests | 170 of 170 passed |
| Face numbers against OpenCV's own SFace code | Same to within 0.000002 on 74 pictures |
| All 19,683 combinations of evidence, without Z3 | Decided as expected |
| Typecheck, production build | Passed |
| `npm run lint` | 0 errors, 22 warnings, all in earlier code |
| Fourteen rules broken on purpose, one at a time | Thirteen caught at first. The size limit for pictures was not really tested; a better test now catches it |
| Headless Chrome with the real service and models | Same rendered person `GRANT`; different person `REVIEW`; no photo, no face, refused camera, not a picture and removed template all handled. No page errors or outside requests |

**Limits:** no liveness check, so a photo of the right face passes. Someone with a borrowed wallet can avoid the check by showing no face, because it is optional. Deleted templates may stay in unused parts of the database file until SQLite reuses them; they are encrypted.

**Not tested:** a real camera with a real face, results by skin tone, age or gender, Node.js 22, Safari and Firefox, running with the network off.

## Phase 7: 31 December 2026

**Done**
- `research/simulation/`: a seeded simulator for 1,000 to 20,000 records-desk sessions, with a data dictionary. The sessions are **simulated** and labelled so.
- Used a real public dataset (RBA, CC BY 4.0, 31,269,264 login rows) for how often a returning user's device, network or country is new. Half of its users are kept away from the simulator, as a separate test for Phase 8.
- Played 11 scenarios 40 times each against the real service, with real signatures. The sessions use its decisions and times.
- Inputs, answers and optional-check results are in three separate files. The simulator refuses to write data that breaks its rules.

**Checkpoint met:** two runs with seed 7 gave files with the same SHA-256 values, and seed 8 gave different ones. A separate script found no person and no real takeover in two splits.

| 10,000 sessions, seed 7 | Result |
|---|---|
| People in train, validation, test | 695, 231, 231 |
| Attacks | 1,173 |
| Attacks stopped by the compulsory checks | 533 of 533 without the student's working wallet |
| Attacks that pass them | **640**: 373 borrowed wallets and 267 relayed requests |

**Evidence** (Node.js 26.1.0, Python 3.14.7)

| Check | Result |
|---|---|
| Backend tests | 315 of 315 passed (26 new) |
| Frontend tests | 170 of 170 passed |
| Typecheck, production build | Passed |
| `npm run lint` | 0 errors, 22 warnings, all in earlier code |
| Dataset checksum | Matches the published MD5 value |
| Seventeen rules broken on purpose, one at a time | All caught |

**Limits**
- Scenario shares, reply times, and the staff card and phone code results are assumed. Neither of those two checks is built.
- Website logins stand in for desk visits.
- There are only 141 confirmed takeovers in the dataset, and 81 can be compared with an earlier login. For attackers on their own device, the test split draws on only 8.
- Borrowed wallets differ from normal sessions only by an assumed one second in the median reply. Phase 8 may not be able to find them.

**Not tested:** Node.js 22. No real visits to a records desk were observed.

## Phase 8: 31 December 2026

**Question:** among sessions that passed every compulsory check, how many borrowed wallets and relayed requests can be caught when at most 5% of genuine validation sessions may raise an alarm, and how much of that depends on our assumed reply times?

| Simulated test sessions: 132 attacks, 1,475 genuine | Borrowed wallets | Relayed requests | Actual false alarms per 100 genuine sessions |
|---|---|---|---|
| Simple rule: new network and new country | 0 of 75 | 48 of 57 | 0.7 |
| Logistic regression | 6 of 75 | 51 of 57 | 5.2 |
| XGBoost | 8 of 75 | 51 of 57 | 5.1 |
| Neural network, 193 parameters | 9 of 75 | 50 of 57 | 5.3 |

1. **Does any model improve on the simple rule?** At the 5% validation ceiling all three catch a net 9 to 11 more attacks, for a net 65 to 68 more false alarms. At thresholds matched to the rule's validation false alarm rate, none does. Those thresholds were chosen on validation labels and frozen before the final run, but the comparison itself was added after earlier uses of the test people.
2. **Does that survive without the reply time?** Not in ranking (ROC-AUC differs from the rule by between -0.026 and +0.065) or at the matched thresholds. At the 5% ceiling a net 4 to 6 more attacks are still caught, for a net 50 to 67 more false alarms.
3. **What needs a real records desk?** Any claim about how often these attacks are caught, or how many genuine sessions are flagged wrongly. Above all, whether a borrowed wallet or relayed request is really answered more slowly.

**Done**
- `research/risk_models/`: logistic regression, XGBoost, a PyTorch network and, separately, an isolation forest. All are saved as plain numbers and scored without the training code.
- A frozen protocol with checksums, people, features, seeds, versions and alarm levels, committed (`fc58bc1`) before the final evaluation. Anything missing or changed is refused.
- Tables, plots, a comparison file and timings in `research/results/risk_models/`, and four model cards.
- `libomp`: not needed. XGBoost 3.5.0 runs without it. Packages for the experiments are in `research/requirements.txt`; the service does not need them.
- Policy and service code are unchanged. Scores are advice only.

**Commands**, in this order:

```bash
backend/.venv/bin/python -m pip install -r research/requirements.txt
backend/.venv/bin/python -m research.risk_models.train       # 35 s
backend/.venv/bin/python -m research.risk_models.latency     # 25 s
backend/.venv/bin/python -m research.risk_models.evaluate --again "<reason>"
backend/.venv/bin/python -m research.risk_models.report --check   # 3 s, trains nothing
```

**Evidence** (Python 3.14.7, Node.js 26.1.0)

| Check | Result |
|---|---|
| Backend tests | 358 of 358 passed (43 new) |
| Frontend tests, typecheck, production build | 170 of 170 passed; passed; passed |
| `npm run lint` | 0 errors, 22 warnings, all in earlier code |
| Training twice | Same protocol and model files, byte for byte |
| Fresh process with training disabled, 1,544 validation sessions, 10 saved models | Same scores as the original libraries to within 0.00001 |
| Report made again from the frozen files | Every number matches |
| Thirty rules broken on purpose, one at a time | All caught |
| Largest memory use while training | About 500 MB |

**Failures and corrections**
- **The first models learned rules of our own simulator** (`first_visit`, `requests_sent`). Found from their weights after the test people had been used. Both were removed, and first visits are no longer scored. ROC-AUC went from 0.79 on 1,827 sessions to 0.75 on 1,607; the sessions differ, so this is not the effect of the two inputs alone.
- **The test people have been used five times**, for two sets of models. `openings.json` lists them. The first four were written down afterwards, because the code then recorded an opening only after reading the labels. It now records it first.
- An outside review found that a test skipped missing checksums, and that the isolation forest was not saved. Both are fixed, with tests that fail if they return.
- In the first round of deliberate breaks, two of 18 were missed: the saved network was never compared with PyTorch. That comparison now exists.
- No training run crashed.

**Limits:** see `research/risk_models/README.md`. The main ones are assumed reply times and attack shares, few real takeovers behind the relayed attacks, and no attacks on first visits.

**Not tested:** Node.js 22, another computer, real records-desk visits.

### Review of Phase 8, same day

Commit `3794900` was reviewed from its saved outputs, without training and without opening the test labels. Every headline count was confirmed. Several sentences claimed more than the evidence and were narrowed. `research/risk_models/REVIEW.md` has the verdict, the evidence gaps and a map of deliverables.

```bash
backend/.venv/bin/python -m research.risk_models.review
```

## Phase 9: 1 January 2027

**Done**
- `backend/advice/`: four strategies that order the optional checks the policy permits. They decide nothing.
- The policy engine now says which optional checks are permitted. Policy version 3 adds `staff_card_check` and `registered_phone_code`. The code is not built and is shown as not available.
- `POST /verification-sessions/{id}/advice`, and `staff_card` in the decision request. Each suggestion is logged as `check_advised`. No migration was needed.
- A panel in the verifier view: permitted checks, order, suggestion, reason and the policy's result so far.
- `research/adaptive/`: estimates from training sessions and a development run on validation sessions. The test people were not used.

**Checkpoint met,** in the browser, for one request with a new network and country: permitted were face, card and code; the order was card, then face, with the code not available; the policy said `REVIEW` while the holder's proof was missing, and `GRANT` once the proof and the card had passed.

**Evidence**

| Check | Result |
|---|---|
| Backend tests | 394 of 394 passed (26 new for this phase) |
| Frontend tests | 171 of 171 passed (1 new) |
| Typecheck, production build | Passed |
| `npm run lint` | 0 errors, 22 warnings, all in earlier code |
| `check-policy` | 11 of 11 rules proved; 28 states |
| All 177,147 combinations of evidence, without Z3 | Decided as expected |
| Deliberate breaks | 21 of 21 caught |
| All 11 scenarios measured again under version 3, in a copy | Same decisions, reasons and checks as under version 2 |
| Ten evaluation runs | 0 grants without every required check |
| Browser run in headless Chrome | Passed; no page errors and no outside requests |

**Results:** see `research/adaptive/README.md`. Information gain did no better than a short hand-written rule. Gain per second was quicker but sent 96 genuine sessions to review instead of 3.

**Found and fixed while testing**
- The first version still offered optional checks when a required one was missing, because a failed optional check changes `DENY` to `REVIEW` there. Checks are now permitted only while a grant is possible.
- The Identity Register tab said that nothing on it is simulated. The visit examples are, so the text now says so.

**Pending for Phase 10:** measure how long the face photo and card check take, and replace the times marked `assumed` in `backend/advice/estimates.json`. Until then no claim about speed can be made.

**Kept as it was:** `service_results.json` still holds the timings measured under policy version 2, because the frozen sessions were made from them.

## Phase 10: 1 January 2027

**Done**
- `research/benchmarks/`: timings of 27 operations, from single signatures to whole sessions, and memory. Raw trials, warm-up trials and the environment are saved.
- A quantile regression of time on input size, tested on held-out runs against two simpler guesses.
- The measured computing time now goes into the ranking's costs. Its tests and the Phase 9 evaluation were run again; the counts did not change.
- `time_people`, a stopwatch for the part no program can measure.

**Evidence**

| Check | Result |
|---|---|
| Measured trials | 14,304 in 8 runs, 0 failures |
| Whole session, required checks only | Median 19.7 ms, 95th percentile 40.7 ms |
| With a 640-pixel face photo | Median 39.7 ms, 95th percentile 57.5 ms |
| Tables repeated from the raw timings | Identical |
| Backend tests | 406 of 406 passed (12 new) |
| Frontend tests | 171 of 171 passed |
| Typecheck, production build | Passed |
| Deliberate breaks | 12 of 12 caught. One was missed at first (milliseconds sent to the ranking as seconds); a test was added |

**Checkpoint partly met.** Raw timings, warm-up rules and environment are kept. The ranking's costs are measured only for computing, which is 1% or less of each. The rest is people's time and is still assumed.

**Negative result:** for the median, the regression was no better than a table with one number per size, so nothing uses it.

**Pending**
- At least 20 timed trials each of the card check and the face photo, with people who have agreed. Needed before Phase 12 can say anything about waiting time.
- Camera delay, with a person. (QR scanning was timed in Phase 11.)

## Phase 11: 1 January 2027

**Done**
- `lib/shield/qr/`: a signed credential is split over about 13 QR codes and joined again. Repeats, missing, reordered, damaged, mixed and late codes each have their own result. Format in `CREDENTIAL_FORMAT.md`.
- The wallet shows the codes as a loop. The verifier scans them with the camera, or from a video, pictures or pasted text.
- Separate screens for overview, issuer, wallet, verifier, policy, audit log and research. The **Identity Register** tab still has every role on one page. The old app's tabs are under "Earlier project".
- `GET /policy`: read only. Shows the rules in use and what Z3 found.
- D1 (QR), D6, D11 and D12 fixed; see the audit. "Military-grade" and the decorations are gone.
- `npm run test:browser`: the whole workflow in headless Chrome with the real service and a throwaway register.

**Evidence**

| Check | Result |
|---|---|
| Complete scan, then the holder's proof | `GRANT`, only after the proof |
| Incomplete scan | Names the missing code, gives up after 30 seconds, passes nothing on |
| Copied codes, no reply | `REVIEW` |
| Copied codes, another wallet signs | `DENY` |
| Repeated, reordered, missing and mixed codes; expired request; camera refused | All handled as intended |
| Every screen at 1300 and 375 pixels | No sideways spill, page errors or outside requests |
| Build with the network blocked | Passed |
| 20 timed scans with the test camera | Median 4.2 s, from 4.1 to 4.2 s |
| Backend, frontend and browser | 407 tests, 179 tests and 82 checks passed |
| Typecheck, lint | Passed; 0 errors, 16 older warnings |
| Deliberate breaks of the QR code | 14 of 14 caught. Two were missed at first; tests were added |

**Checkpoint met:** a complete and an incomplete scan were shown, and a copied QR alone did not lead to a grant.

**Not tested:** a real camera with a person, a phone's screen or print, other browsers, Node.js 22, a screen reader. Expired and revoked credentials are covered by the backend tests, not by a scan in the browser.

**Worth knowing:** scanning takes about 200 times as long as the computing in a session, because each code is shown for 350 ms. Showing them faster would save time but flash more.

## Phase 12: 1 January 2027

**Done**
- `research/experiments/`: the four strategies on 36,703 held-out simulated sessions of people not used before, at two levels, with paired intervals, ablations, what-ifs and 100 repeated trials.
- The plan was frozen and committed (`82d03e7`) before any held-out session was made.
- Every kind of visit was also played through the real service.
- `research/EXPERIMENT_REPORT.md`. The Research screen shows the final numbers.
- `research/results/simulation/`: missing values and class plots of the Phase 7 sessions, which did not change.

**Result: no benefit from AI ranking was shown**

| Usual level | Wallet attacks granted | Genuine sent to review | Extra prompts per 100 | Extra seconds (assumed) |
|---|---|---|---|---|
| A fixed order, D gain per second | 60.6% | 5.9% | 28.1 | 3.0 |
| B hand-written rules, C information gain | 60.6% | 0.6% | 15.0 | 2.3 |

B and C did the same in every session, and so did A and D. Asking everyone lets through far fewer attacks (0.3% to 6.0%) but costs 16 to 21 seconds each.

**Evidence**

| Check | Result |
|---|---|
| All four strategies saw the same sessions | Yes; saved session by session |
| Grants without every required check | 0, in 32 runs and 800 trial runs |
| Real service against the replay | 186 of 186 kinds of visit the same |
| Results repeated from saved sessions | Identical |
| Backend, frontend and browser | 426 tests, 179 tests and 82 checks passed |
| Typecheck, lint, build | Passed |
| Deliberate breaks of the experiment code | 15 of 15 caught |

**Found on the way**
- **Phase 9 was too kind to D.** It assumed that a photo's result is known at once. The application learns it only at the decision. Its report now says so.
- The what-if table ignored changes in the photo's time at first. Fixed, with a test.

**Checkpoint met:** same sessions for all, error rates given next to times, and every policy violation counted.

**Still pending:** people's times, a real camera, how long a manual review takes, and the face check on real people.

## Phase 13: 1 January 2027

**Done**
- Compared the synopsis with the code: `REQUIREMENTS.md`. 15 requirements done, 5 partly, 3 changed, 2 submission items not done.
- Ran every check again, also in a fresh copy and with the network blocked. Commands and results: `COMPLETION_REPORT.md`.
- Wrote the installation guide, diagrams, API document, user manual, viva questions, weekly report, paper draft, limitations and licence list. The demo guide now starts with a ten-minute script.
- Shortened the README. Its old part is now `MINOR_PROJECT.md`.
- Added `test_documents.py`: links, API list, error codes, database diagram and requirement counts must match the code.

**Found on the way**
- The synopsis promised a neural network to estimate what each check is worth. The service uses counts instead, because no trained model did better. It also promised a second key as an extra check; the card check was built instead. Both are marked as changed.
- Hypothesis, NetworkX, Plotly and Recharts were named in the synopsis and are not used by SHIELD.
- Some packages had known security problems. jsPDF, Zod and Vitest were updated afterwards.
- A second reading of the issuer code found two faults: a compromised key could get a new credential, and a lost signing key was replaced without asking. Both fixed, each with a test.
- A third review recounted the headline numbers from the raw sessions; they agreed. It corrected three things: losing both key files still replaced the issuer silently, the faulty control policy had more than one fault, and "genuine sent to review" did not say which sessions it counts.
- SHIELD also works on Node.js 22.24.0.
- One form showed a team member's name as its example. Replaced.
- All the work was done between 28 December and 1 January, so the weekly report does not spread it over later weeks.

**Checkpoint met:** each finished requirement names a file, a test and its evidence. Unfinished ones are marked.

## Open items

- **Three issuer maintenance findings.** A review asked for these to be carried forward. Their text is not in this repository or in the review message, so they are **not listed here and not fixed**. They need to be added by whoever has them.
- **Phase 7 fields, decided on 1 January 2027.** Image quality, scan retries, incomplete scans and a face score in each session are left out: without a real camera or real faces they would be invented, and adding them would reopen Phases 7 to 9. The missing-value report and class plots were added instead. The four fields are future work, once real scans exist.
