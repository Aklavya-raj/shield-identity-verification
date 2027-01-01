# Current project audit

**Date:** 28 December 2026
**Branch:** `major-project-shield`, commit `b5134f6` (minor project baseline)
**Scope:** the existing GSP Security Platform, before any SHIELD code

## Summary

The application builds, loads and passes its 43 tests. Its hashing and post-quantum operations are real. The parts that would establish someone's identity are not: QR verification always succeeds, there is no face comparison, and the 7-layer ID is the same for different people. It is a sound interface prototype to build on, not a working verifier.

## 1. Repository state

| Item | State |
|---|---|
| `main` | `87d3b92`, same as `origin/main`, unchanged |
| `major-project-shield` | Local only. One commit ahead: the minor project work that had been uncommitted (19 changed files and 18 new ones) |
| Remote | One GitHub repository, `origin`. Nothing was pushed |
| Structure | Single-page Next.js app. `app/page.tsx` holds all state in React; tabs render `components/gsp/*`; logic is in `lib/*` |
| Backend, database | None |

`lib/pqc.ts` and `@noble/post-quantum` are present locally. They are absent from `main`, which explains why the earlier GitHub review did not find them.

## 2. Checks run

Environment: Apple M1, 8 GB, Node.js 26.1.0, Python 3.14.7.

| Command | Result |
|---|---|
| `npx vitest run` | Pass: 6 files, 43 tests |
| `npx tsc --noEmit` | Pass, no errors |
| `npm run lint` | **Fail**, exit 127: `eslint: command not found` |
| `npm run build` | Pass, about 8 s |
| `next start`, then request `/` | HTTP 200; dashboard title and tabs present in the HTML |

**Not run:** clicking through the interface, live camera capture, other browsers, Node.js 22, a clean `npm ci`, and a build or run with the network disconnected.

## 3. What works

| Feature | Evidence |
|---|---|
| SHA-256, CRC32 | Known values checked in `test/crypto.test.ts` |
| ML-DSA-65 sign and verify | `lib/pqc.ts`; tests cover a valid signature, altered message, wrong key and flipped bit |
| ML-KEM-768 key establishment | `lib/pqc.ts`; round-trip and wrong-key tests |
| 5-stage pipeline in real mode | Produces derived values, and different inputs gave different results |
| Format checks for PAN, email and phone | `components/gsp/input-validator.tsx` |
| Camera capture, ID card, QR drawing, PDF and JSON export | Code is complete by reading. Not exercised in a browser |

The PQC tab is a separate demonstration. Its keys are temporary, and nothing else in the app relies on its signatures.

## 4. What is simulated or misleading

| Feature | What the code does |
|---|---|
| QR verification | Waits 1.5 s, then sets `valid: true` (`qr-generator.tsx:45-48`). It never parses the QR, and TAMPERED is never returned |
| QR "encryption" | Payload says `encrypted: true` (`qr-generator.tsx:34`) but is plain JSON |
| Biometrics | SHA-256 of the JPEG (`biometric-capture.tsx:72-78`). This identifies the file, not the face |
| Biometric result | "Confidence 98.5%" and "Encrypted: Yes" are fixed text (`biometric-capture.tsx:239-243`) |
| Encryption pipeline | Real crypto is off by default (`encryption-pipeline.tsx:62`), so stages show random characters (line 126), badged SIM |
| Dashboard entropy | Random number from 220 to 259 (`security-dashboard.tsx:28`) |
| Dashboard trends and status | Fixed text such as "+12%" and "Online" (`security-dashboard.tsx:18-21, 100-103`) |
| Dashboard "Verified" | Shown whenever input data exists (`security-dashboard.tsx:143`) |

## 5. Defects

| ID | Defect | Evidence | Fix in |
|---|---|---|---|
| D1 | QR verification always succeeds | `qr-generator.tsx:48` | Phase 4, QR in 11 |
| D2 | **7-layer ID is not unique per person.** The interface never supplies the proof, date of birth, face data or salts, so only role, region and year affect it | Confirmed by running it: two different inputs both gave `GSP-DEL-PK0STGAR-D705` | Phase 2 (random IDs), 3 |
| D3 | **Full Aadhaar number is kept and exported.** It is stored in state (`input-validator.tsx:160, 176`), shown on the card (`id-card.tsx:85`) and included in the mentor JSON (`mentor-report.tsx:38`) | Read in code | Phase 2 |
| D4 | HMAC-SHA3 is wrong for keys over 136 bytes: it cuts them short instead of hashing them (`lib/crypto.ts:23`) | Compared with Python `hmac`: matches at 3, 128 and 136 bytes, differs at 137 and 200. Current callers use shorter keys | Phase 3 |
| D5 | Fixed biometric confidence. **Fixed in Phase 6** | `biometric-capture.tsx:239` | Phase 6 |
| D6 | Made-up dashboard values | `security-dashboard.tsx:18-28` | Phase 11 |
| D7 | Pipeline uses the input's own hash as the HMAC key (`lib/pipeline.ts:84`), so it does not authenticate anything | Read in code | Phase 3 |
| D8 | ESLint is not installed or configured, so lint cannot run | Exit 127 | Phase 2 |
| D9 | Two lockfiles. `pnpm-lock.yaml` lacks `@noble/post-quantum` | No match in file | Phase 2 |
| D10 | Next.js is 16.0.10 but `@next/swc-darwin-arm64` is 16.3.5. The build works, but the versions should match | Installed packages | Phase 2 |
| D11 | Offline risks: Vercel Analytics is loaded (`app/layout.tsx:47`), and Google Fonts are fetched when building (line 7) | Read in code; offline not tested | Phase 11 |
| D12 | Weak tests. `e2e.test.ts` rebuilds the logic and never uses the interface; the HMAC test checks only length; PQC tests use no official test vectors | Read in tests | Phase 3, 11 |
| D13 | Aadhaar has no checksum test, and the 18+ rule subtracts years only, so it can pass someone up to a year early (`input-validator.tsx:56`) | Read in code | Phase 2 |
| D14 | Audit log lives in browser memory, is lost on refresh and can be edited from the console | `app/page.tsx:57, 68` | Phase 2 |
| D15 | Node.js 26 is installed; the project targets 22. No version is pinned | `node --version` | Decision needed |

**Status after Phase 2 (28 December 2026).** The table above describes the baseline.

| ID | Status |
|---|---|
| D1 | Fixed in Phase 4. The fake check was removed: the QR tab now says its code is not verified, because it is unsigned. Real checks are on the SHIELD screens. Since Phase 11 a signed credential can be scanned from QR codes, and a scan alone never counts as verified |
| D2 | Fixed in Phase 3. The register uses random identifiers. The 7-layer demo ID now depends on the input, the photo and random page secrets. It has only 40 bits, so a repeat becomes likely at about 1.2 million IDs, and it changes with each new photo or refresh. It remains a label |
| D3 | Fixed: only the last four digits leave the input form |
| D4 | Fixed in Phase 3: the hand-written code was replaced by `@noble/hashes`. All 150 NIST vectors pass, 75 with keys over 136 bytes |
| D6 | Fixed in Phase 11: the random entropy, trends and system status were removed. The tab counts only steps recorded on the page, and the new Overview shows live or measured values |
| D7 | Fixed in Phase 3: the key is random, made for each page visit and never exported |
| D8 | Fixed: lint runs. Two React rules are warnings in older code |
| D9 | Fixed: npm is the only tool, and `pnpm-lock.yaml` was removed |
| D10 | Fixed: both are 16.5.3 |
| D11 | Fixed. Vercel Analytics was removed in Phase 2 and Google Fonts in Phase 11. The app builds with the network blocked and runs in a browser that cannot resolve other names |
| D12 | Crypto part fixed in Phase 3: NIST vectors for ML-DSA-65, ML-KEM-768 and HMAC-SHA3-256, and known values for the pipeline and GSP ID. Fixed for SHIELD in Phase 11: `test/browser/workflow.mjs` uses the real interface, service and a browser. `e2e.test.ts` still rebuilds the old pipeline's logic and now says so |
| D13 | Fixed: Verhoeff checksum and exact age |
| D14 | Register events are saved and hash-linked. The Audit Trail tab still shows page activity only, and says so |
| D15 | Fixed: `.nvmrc` names Node.js 22, and both 22.24.0 and 26.1.0 pass every check |
| D16 | Found in Phase 2, fixed in Phase 3. The plain SHA-256 of the input was kept and exported, so an Aadhaar number could be found by guessing. It is now an HMAC with a random page key |
| D17 | Found in Phase 2, fixed in Phase 4. Generating a QR code logged "generated and verified" before any check. It now logs "not verified" |
| D18 | Found and fixed in Phase 3. Masked PAN, phone and date of birth values kept the first four and last two characters and were exported, so a phone number left 10,000 possibilities. PAN and phone now keep only the last two; dates and email addresses are hidden completely |
| D19 | Found and fixed in Phase 3. The 7-layer flow gave the root key and time salt to HMAC as the message instead of the key. The code, the training data generator, its notebook and the identity data were corrected together, so 7-layer IDs from before 29 December 2026 differ |

See `IDENTITY_RECORD_TRACE.md` for one record followed through every tab.

## 6. Documentation compared with code

| Claim | Reality |
|---|---|
| Aadhaar has a "Luhn-like checksum" | Only 12 digits and the first digit are checked |
| Email follows RFC 5322 | A simple `x@y.z` pattern |
| Input is masked before storage; card shows masked Aadhaar | One field is masked; the full Aadhaar number is stored and shown (D3) |
| QR returns VERIFIED or TAMPERED | Always VERIFIED. The README's own known issues say so |
| "Military-grade encryption" | The identity pipeline hashes data. It does not encrypt it |
| Camera denial shows no message (known issue 1) | Outdated: a message is shown (`biometric-capture.tsx:207-213`) |
| Lint runs ESLint and TypeScript checks | ESLint is missing |
| Tests run in `jsdom` | `jsdom` is not installed and no such environment is configured |

`components/gsp/process-map.tsx` is not used by any page.

## 7. MacBook M1 compatibility

- The frontend builds and runs natively.
- A dry-run resolve on Python 3.14 found Apple Silicon or platform-independent builds for SQLAlchemy, Alembic, NumPy, SciPy, scikit-learn, XGBoost, PyTorch, ONNX Runtime, OpenCV, Lark, Z3, Hypothesis, NetworkX and Plotly. None were installed, so loading them is untested.
- XGBoost on macOS normally needs the OpenMP library (`libomp`), usually installed with Homebrew. Homebrew was not found here, so resolve this before Phase 8.
- About 31 GB of disk was free. The synopsis estimates a need of about 30 GB, so space is tight.

## 8. Missing modules

FastAPI service, SQLite register, credential issue and revocation, holder proof and replay protection, policy language and Z3 checks, face comparison, session simulator, risk models, adaptive check ranking, performance measurements, multi-frame QR, and comparative experiments.
