# SHIELD

**Layered Identity Verification Framework for Secure Digital Identity Management**

A copied QR image or credential should not be enough to pass a check at a university records desk. With SHIELD, the person must also prove that they hold the secret key linked to the credential.

B.Tech Computer Science major project, December 2026 to March 2027. It is an **academic prototype that uses made-up identities only**. It is not ready for real use.

## How it works

1. **The issuer** signs a credential with ML-DSA-65, a post-quantum signature. The student's wallet shows it as a loop of about 13 QR codes.
2. **The verifier** scans the codes, checks the signature, expiry and revocation, then sends a fresh request that lasts 60 seconds.
3. **The student's wallet** signs that request with its own key.
4. **A small policy** decides. The Z3 solver proves its main rules each time the service starts, and the service does not start without that proof.

| Situation | Decision |
|---|---|
| Good credential, and the holder proves their key | `GRANT` |
| Copied QR codes or credential shown from another wallet | `DENY` |
| Expired, revoked or altered credential | `DENY` |
| No reply from the holder | `REVIEW` |
| Optional face or card check finds a different person | `REVIEW` |
| Same reply sent twice | Refused; the first decision stands |

Everything runs on one computer, with no paid services. The service listens only on `127.0.0.1`.

## Status: 1 January 2027

All 13 phases are built and reviewed. [What was promised and what exists](docs/REQUIREMENTS.md): 15 requirements done, 6 partly, 3 done in a different way, and 1 submission item not done.

**Still missing:** how long real people take, a real camera, the face check on real people, and a rehearsal. The university's report and slides are drafted and kept outside this repository.

**Research question:** can SHIELD reduce waiting time and prompts while keeping every mandatory check and comparable error rates? **This was not shown.** Every mandatory check was kept, but asking less often also let more attacks through, and AI ranking did no better than a short hand-written rule. All of this is on simulated sessions with assumed times. See the [experiment report](research/EXPERIMENT_REPORT.md).

## Results

| What | Result |
|---|---|
| Automatic tests | 440 backend tests, 179 frontend tests and 82 checks in a browser pass |
| Policy | All 11 rules proved. A policy made wrong on purpose is caught |
| ML-KEM-768 experiment | 800 of 800 messages opened between two libraries; 3,200 of 3,200 changed or misdirected ones refused |
| Face check, on 400 computer-rendered people | 0.096% of different people wrongly matched, but **41.3% of same-person pairs not recognised** |
| 10,000 **simulated** sessions | The compulsory checks stop all 533 attacks made without the student's working wallet, and **none of the 640 made with it** |
| Risk models, on 132 of those attacks | **No trained model beats a two-condition rule** at thresholds matched to its false alarm rate (a comparison added after earlier use of the test set). The rule finds 48 of 57 relayed requests and none of 75 borrowed wallets |
| Adaptive checks, development run on simulated sessions | No grant without every required check in ten runs. The four orders gave only two different behaviours, and **information gain did no better than a short hand-written rule**. Times are provisional |
| Final comparison, 36,703 held-out **simulated** sessions | Of the attacks made with the student's wallet, 60.6% get through when only unusual and first visits are checked, and 6.0% when everyone shows a card. **Information gain and the hand-written rule did exactly the same; gain per second was worse** |
| Speed on an Apple M1 | A whole session takes about 20 ms of computing, or 40 ms with a face photo. **Time taken by people is not measured** |
| Scanning the QR codes | About 4.2 s for 13 codes, over 20 scans. A video replaced the camera, so **a real camera is not measured** |

## Main limits

- Someone who borrows an unlocked wallet can pass.
- The face check is optional and has no liveness test, so a photo of the right person passes. It has not been measured on real people.
- A dishonest desk could pass a request on to the real holder (a relay attack).
- The session data is simulated. It follows real login patterns, but how often attacks happen and how fast people reply are our assumptions.
- Z3 proves the decision rules, not the code that feeds them.
- All roles run on one computer, and the keys are software keys.

The full list is in [Known limitations](docs/LIMITATIONS.md).

## Start it

You need Node.js 22 or later and Python 3.14. The [installation guide](docs/INSTALL_MACOS.md) explains each step and common problems.

```bash
npm ci
python3.14 -m venv backend/.venv
backend/.venv/bin/python -m pip install -r backend/requirements.txt
backend/.venv/bin/python -m backend.manage migrate
backend/.venv/bin/python -m backend.manage set-issuer-password   # a forgotten password cannot be recovered
backend/.venv/bin/python -m backend.manage seed                  # four made-up students
```

Then, in two Terminal windows:

```bash
npm run backend     # window 1
npm run dev         # window 2, then open http://localhost:3000
```

The register and keys are in `backend/.data/`, which Git ignores. After updating the code, run `migrate` again.

## Commands

| Command | What it does |
|---|---|
| `npm run build`, `npm run start` | Build the page and serve the built copy |
| `npx vitest run` | Frontend tests |
| `npm run test:backend` | Backend tests. Install `research/requirements.txt` first |
| `npm run test:browser` | The whole workflow in headless Chrome, after a build |
| `npx tsc --noEmit`, `npm run lint` | Type and style checks |
| `backend/.venv/bin/python -m backend.manage check-policy` | Prove the decision rules with Z3 |
| `backend/.venv/bin/python -m backend.manage check-audit` | Check the audit log's links |
| `backend/.venv/bin/python -m backend.manage fetch-face-models` | Once, for the optional face check |
| `npm run backend -- --sign-in-minutes 1` | Start the service with a shorter sign-in, to show it ending |

To repeat the research results, see the [completion report](docs/COMPLETION_REPORT.md#repeat-everything).

## Documents

| To | Read |
|---|---|
| Use it | [User manual](docs/USER_MANUAL.md), [demonstration guide](docs/DEMO_GUIDE.md) |
| Understand it | [Diagrams](docs/DIAGRAMS.md), [architecture](docs/ARCHITECTURE.md), [credential format](docs/CREDENTIAL_FORMAT.md), [policy](docs/POLICY.md), [API](docs/API.md) |
| Check the results | [Experiment report](research/EXPERIMENT_REPORT.md), [benchmarks](research/benchmarks/README.md), [face check](research/face_comparison/README.md), [simulated sessions](research/simulation/README.md), [risk models](research/risk_models/README.md), [adaptive checks](research/adaptive/README.md), [ML-KEM-768](research/key_establishment/README.md) |
| Review the project | [Completion report](docs/COMPLETION_REPORT.md), [requirements](docs/REQUIREMENTS.md), [limitations](docs/LIMITATIONS.md), [dependencies and licences](docs/DEPENDENCIES.md), [progress log](docs/PROGRESS.md) |
| Submit it | [Viva questions](docs/VIVA.md), [weekly progress](docs/WEEKLY_PROGRESS.md), [paper draft](docs/PAPER_DRAFT.md) |
| See where it began | [The minor project](docs/MINOR_PROJECT.md), [its audit](docs/CURRENT_PROJECT_AUDIT.md), [one record traced](docs/IDENTITY_RECORD_TRACE.md) |

## Licence

No licence has been chosen yet, so others have no clear permission to reuse this code. Parts it builds on are listed in [Dependencies and licences](docs/DEPENDENCIES.md).
