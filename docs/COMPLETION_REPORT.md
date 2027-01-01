# Completion report

**Phase 13 review, 1 January 2027.** This compares SHIELD with its synopsis, lists every check that was run, and says what is unfinished. It claims no readiness for real use, no proof beyond the modelled policy, and no acceptance of the paper draft.

## In short

- **The verification works.** A copied credential is refused, and every check that can run on this computer passed.
- **The research question was answered: the benefit was not shown.** AI ranking did no better than a short hand-written rule.
- **Anything that needs real people is unfinished:** their times, a real camera, and the face check.
- Of 25 requirements, 15 are done, 6 partly, 3 done in a different way, and 1 submission item is not done. See [REQUIREMENTS.md](REQUIREMENTS.md).

## Checks that were run

**Computer:** MacBook Air M1, 8 GB, macOS 27.4, Python 3.14.7, Node.js 26.1.0, npm 11.13.0, Google Chrome. `PY` stands for `backend/.venv/bin/python`.

"Fresh copy" means a new clone in a temporary folder, with every package installed again. "Offline" means that macOS blocked all connections except to this computer itself.

| Check | Command | Where | Result |
|---|---|---|---|
| Installation | `npm ci`; `pip install -r ...` for both lists | Fresh copy | Passed: 10 s and 38 s with packages partly cached |
| Set-up commands | `PY -m backend.manage migrate`, `set-issuer-password`, `seed`, `check-audit` | Fresh copy | Passed: 4 students, log of 15 events intact |
| Backend tests | `npm run test:backend` | Project | 440 passed, after the changes below |
| Backend tests | The same | Fresh copy, offline, no face files | 424 of 426 at commit `c08eb6f`, 2 skipped for the missing face files. One passed only after the block was lifted, see below |
| Frontend tests | `npx vitest run` | Project, and fresh copy offline | 179 passed in both |
| Types | `npx tsc --noEmit` | Both | Passed |
| Style | `npm run lint` | Project | 0 errors, 16 warnings in older code |
| Node.js 22.24.0, the version the project asks for | Installation, frontend tests, types, lint, build, browser workflow, and the backend tests that use Node.js | Fresh copy | Passed: 179 tests and 82 browser checks |
| Production build | `npm run build` | Project, and fresh copy offline | Passed |
| Whole workflow in a browser | `npm run test:browser` | Both | 82 of 82 checks; no request left the computer |
| Running offline | `npm run backend` and `npm run start` | Fresh copy, offline | Service ready, 11 rules proved, page served |
| Face models load and work | `test_face.py` with both models and the rendered faces | Fresh copy, offline | 27 passed |
| New database | `PY -m backend.manage migrate` | Fresh copy | Current, and the same tables as an upgraded one |
| Old database | Migrations 0001 to 0004, one at a time, with a Phase 2 record | Temporary file | Record kept, integrity check passed |
| Policy | `PY -m backend.manage check-policy` | Project | 11 of 11 proved |
| Faulty policy | The same with `--policy backend/policy/faulty_control.policy` | Project | Refused, as it must be |
| Risk models, numbers | `PY -m research.risk_models.report --check` and `review` | Project | Same |
| Risk models, trained again | `PY -m research.risk_models.train` | Fresh copy | Identical files |
| Simulated sessions | `PY research/simulation/simulate.py --sessions 10000 --seed 7` | Fresh copy | Identical files |
| Ranking, development run | `PY -m research.adaptive.evaluate --check` | Project | Same |
| Benchmark tables | `PY -m research.benchmarks.analyse --check` | Project | Same. The timings were not measured again |
| Final comparison | `PY -m research.experiments.compare --check` | Project | Same |
| Real service against the replay | `PY -m research.experiments.live` | Fresh copy | 186 of 186 visits the same |
| Face error rates | `PY research/face_comparison/evaluate.py` | Fresh copy | Same rates; only the date and speed differ |
| ML-KEM-768 | `PY -m research.key_establishment.experiment` | Fresh copy | Same counts; only the date differs |
| Python packages fit together | `PY -m pip check` | Project | Passed |
| Known security problems | `npm audit`, `pip-audit` | Project | None left in the JavaScript packages. One in Pillow, which SHIELD does not use for photos. See [DEPENDENCIES.md](DEPENDENCIES.md) |
| Secrets and personal data | Search of tracked files and file names in the history | Project | No keys, databases, face pictures or enrolment numbers. A team member's name was an example in one form and was replaced |
| Documents agree with the code | `backend/tests/test_documents.py`, new | Project | 9 passed. Links, API list, error codes, database diagram and counts |

**The one failure.** With the network blocked, the test that runs a short benchmark failed. The block also stops the `ps` command, which that test uses to read memory. Without the block, the same test passed in the same copy. It is not a defect of SHIELD.

## Changes after the first review

- **Packages updated:** jsPDF 4.2.1, Zod 4.6.7 and Vitest 5.1.2. `npm audit` now finds nothing.
- **The issuer code was read again,** and two faults were found and fixed. Each has a test that fails without the fix.

| Fault | Before | Now |
|---|---|---|
| A key reported as compromised could be used again | After revoking a credential as `key_compromised`, a new one could be issued to the same key, so whoever had copied the key could pass again. An old test even expected this | Refused with `key_compromised`. The student must make a new key |
| A lost signing key was replaced silently | If the key file was missing, `set-issuer-password` made a new issuer without asking, and every credential became invalid | It stops and explains. `--replace-issuer-key` does it on purpose |

**A third review** repeated the saved results, recounted the headline numbers from the raw sessions with separate code, and read the service and the screens again. The numbers agreed. Three things were corrected:

| Fault | Before | Now |
|---|---|---|
| Losing both key files still replaced the issuer silently | The protection above looked only for the verifier's copy of the public key | It also looks for signed credentials in the register |
| The faulty control policy had more than one fault | It had not followed the real policy to version 3, so Z3 reported three broken rules, not the two in `POLICY.md` | It differs only in the missing holder's proof, and a test compares the two files |
| "Genuine sent to review" meant two things | 5.9% here and 7.9% in `TABLES.md`, without saying that the second includes sessions with no reply | The experiment report, the paper draft and the results page say what is counted. No number changed |

**Still open from that review, by design:** a credential revoked for another reason cannot later be marked as compromised, because revocation is final. Until then, the key can be used for a new credential.

## What could not be run

| Check | Why |
|---|---|
| A real camera reading codes from a phone | Needs a person |
| How long people take | Needs people who agree |
| Face check on real people | Needs written agreement |
| Safari, Firefox, phones, a second computer | Not available or not set up for automatic tests |
| Screen reader | Needs a person |
| A new timing run | Not repeated, because the saved one is evidence. Its tables were recalculated |
| The 100 extra trials of the final comparison | Saved results were checked, but the trials were not drawn again |

## Unresolved issues

**Before the demonstration**

- [ ] Rehearse the [ten-minute script](DEMO_GUIDE.md) and try the camera in the room.
- [ ] Check the drafted university report and slides, complete the two highlighted places in the report, and sign it. Both are kept outside this repository because they have names.
- [ ] Fill in week 2 of [WEEKLY_PROGRESS.md](WEEKLY_PROGRESS.md) from your own notes.

**Decisions for the team**

- [ ] Choose a licence. There is none.
- [ ] Agree who did which part, for the viva.
- [ ] Decide whether to tag a release.
- [ ] Decide what to do with the old SHIELD branch in the minor project's repository.

**Open since earlier phases**

- [ ] Time at least 20 trials of each check with people, and about 20 real camera scans.
- [ ] Three issuer maintenance findings from a review. **Their text was never found, so they are neither listed nor fixed.** The review below is a separate one.

## Repeat everything

After the steps in [INSTALL_MACOS.md](INSTALL_MACOS.md), from the project folder. The times are for the M1.

```bash
PY=backend/.venv/bin/python
$PY -m pip install -r research/requirements.txt

# The program: about 5 minutes
npm run test:backend
npx vitest run
npx tsc --noEmit
npm run lint
npm run build
npm run test:browser                            # ports 3000 and 8000 must be free

# The policy: seconds. The second command must say that the policy is refused
$PY -m backend.manage check-policy
$PY -m backend.manage check-policy --policy backend/policy/faulty_control.policy

# The saved results: under a minute, no downloads. These change nothing
$PY -m research.risk_models.report --check
$PY -m research.adaptive.evaluate --check
$PY -m research.benchmarks.analyse --check
$PY -m research.experiments.compare --check
```

With the face files from step 5 of the guide. **These overwrite their result files**, so use a copy of the project:

```bash
$PY research/face_comparison/evaluate.py             # about 1 minute
$PY -m research.key_establishment.experiment         # seconds
$PY -m research.experiments.live                     # seconds
```

Making the sessions again and training the models also needs the login dataset (1.1 GB); see [the simulation guide](../research/simulation/README.md).

## Files removed

Only temporary copies made during this review, outside the project. Nothing in the project was deleted. The old part of the README moved to [MINOR_PROJECT.md](MINOR_PROJECT.md).
