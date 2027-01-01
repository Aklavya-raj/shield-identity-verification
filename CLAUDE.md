# SHIELD: working instructions

**Official title (never change):** Layered Identity Verification Framework for Secure Digital Identity Management
**Internal name:** SHIELD. B.Tech CSE major project, 14 Dec 2026 to 12 Mar 2027, team of two.
It extends the minor project in this repository, the GSP Security Platform.

**Problem.** A copied QR image must not be enough to pass a check at a university records desk. The person must also prove they hold the key linked to the credential.

**Research question.** Can SHIELD reduce waiting time and prompts while keeping every mandatory check and comparable error rates?

## Start of every session

1. Read `docs/PROGRESS.md`, then the current phase in `docs/FINAL_IMPLEMENTATION_PLAN.md`.
2. Run `git status` and confirm the branch is `major-project-shield`.
3. If the records and the code disagree, describe the difference and resolve it before continuing.

| Document | Purpose |
|---|---|
| `docs/PROGRESS.md` | What is done, with evidence, and what is next |
| `docs/FINAL_IMPLEMENTATION_PLAN.md` | 13 phases, dates, checkpoints, open decisions |
| `docs/ARCHITECTURE.md` | SHIELD design (mostly planned) |
| `docs/CREDENTIAL_FORMAT.md` | What the issuer signs, how it is checked, the QR codes, and the trust assumptions |
| `docs/POLICY.md` | The decision rules, what Z3 proves, and what it does not |
| `docs/CURRENT_PROJECT_AUDIT.md` | What the minor project really does; defects D1 to D19 |
| `research/key_establishment/README.md` | ML-KEM-768 experiment: method, results and limits |
| `research/face_comparison/README.md` | Face check: licences, split, threshold, error rates and limits |
| `research/simulation/README.md` | Simulated sessions: what is real, measured or assumed; data dictionary and limits |
| `research/risk_models/README.md` | Risk models: question, method, results, limits; the command that repeats the report |
| `research/adaptive/README.md` | Adaptive checks: who decides, the four strategies, estimates, development results and limits |
| `research/EXPERIMENT_REPORT.md` | Final comparison of the four strategies: plan, results, negative results, limits |
| `research/benchmarks/README.md` | Measured computing times and memory; what is still assumed or pending |
| `docs/COMPLETION_REPORT.md`, `docs/REQUIREMENTS.md` | Final review: every check run, unresolved issues, and what was promised against what exists |
| `docs/INSTALL_MACOS.md`, `docs/USER_MANUAL.md`, `docs/API.md`, `docs/DIAGRAMS.md` | How to install and use it; the service's operations; diagrams. `test_documents.py` compares them with the code |
| `docs/LIMITATIONS.md`, `docs/DEPENDENCIES.md` | Limits and future scope; licences and known security problems |
| `docs/VIVA.md`, `docs/WEEKLY_PROGRESS.md`, `docs/PAPER_DRAFT.md` | Submission material. Keep names out of them |
| `docs/IDENTITY_RECORD_TRACE.md`, `docs/DEMO_GUIDE.md` | One record traced through the old app; a ten-minute demonstration and the detailed demos |
| `docs/MINOR_PROJECT.md` | The minor project's part of the old README |
| `architecture.md`, `prd.md`, `rules.md`, `design.md`, `task.md`, `memory.md`, `Readme.md` | Minor project documents. Several claims are inaccurate; see the audit |

## Working rules

- Do one phase at a time. Test it, update `docs/PROGRESS.md` and the status, results and limits at the top of `Readme.md`, report, then stop.
- Preserve existing work. Do not modify `main`. Do not push, publish or create releases unless the user explicitly asks. One standing exception, asked for on 30 December 2026: after each completed code change, if all tests, the typecheck and the build pass, check for private data, commit and push to the public SHIELD repository. If anything fails, do not push; report it.
- Do not create a second Next.js app. Reuse `components/ui/`, `components/gsp/` and `lib/`.
- Leave the published `pqc-js-benchmarks` repository unchanged.
- Never commit private keys, `.env` files, local databases, face images or templates, or documents with names or enrolment numbers (such as the synopsis).

## Architecture decisions

1. **Local backend is allowed.** `rules.md` and `prd.md` say "client-side only". For SHIELD, one exception applies: a FastAPI service bound to `127.0.0.1`. Nothing may be sent to an external service.
2. **Only the policy engine decides** GRANT, DENY or REVIEW. AI may rank optional checks that the policy already permits. It can never waive or override a mandatory check.
3. **Fail closed.** Missing, invalid or unavailable mandatory evidence never leads to GRANT.
4. **Three separate roles:** issuer, wallet (holder) and verifier, each with its own keys. The verifier's trusted issuer key is installed in advance and never taken from the credential or QR code.
5. **The backend never trusts a browser's claim** that a signature is valid.
6. **ML-DSA-65** signs credentials and holder proofs. **ML-KEM-768** is a separate key-establishment experiment.
7. **The GSP ID is a label, not proof of identity.** It is short and changes on refresh (audit D2). SHIELD uses its own random identifiers.
8. SQLite holds the register, challenges, decisions and hash-linked audit log.

## Coding conventions

**TypeScript:** strict mode, no `any`, explicit return types on exports, function components, Tailwind for styling, Vitest for tests. `rules.md` still applies except where this file differs.

**Python:** type hints; Pydantic at the API boundary; separate `routes/`, `services/`, `database/`; pytest. Use the virtual environment at `backend/.venv` and pin versions in `backend/requirements.txt`, or in `research/requirements.txt` if only the experiments need them.

**Cryptography:** maintained libraries only. Do not write primitives by hand or alter the algorithms. Use an unambiguous serialization for anything signed. Import noble modules with the `.js` suffix; argument orders are in `rules.md` section 12.

**Commits:** `<type>(<scope>): <description>`, one logical change each.

## Research integrity

- Never fabricate features, test output, measurements, plots or citations.
- Record failures, negative results and checks that could not be run.
- Label simulated values as simulated in the interface and in reports.
- Use only fictional identities. Never use real Aadhaar data. Use only consented or licensed face data.
- Keep training, validation and test groups separate by subject. Do not tune on the test set.
- Z3 results apply only to the modelled states and assumptions. Do not claim production readiness, certified liveness or standards compliance.
- Record a milestone as complete only once its evidence exists, using the actual date.

## Hardware limits

MacBook Air M1, 8 GB memory, 256 GB SSD. Local and offline after installation, with no paid APIs or cloud GPU. Run one heavy job at a time (build, training or solver). Keep neural networks under 100,000 trainable parameters.

## Commands

```bash
npm run dev            # development server
npx vitest run         # frontend and library tests
npx tsc --noEmit       # typecheck
npm run build          # production build
npm run lint           # ESLint: 0 errors expected, warnings remain in older code
npm run test:backend   # backend tests
npm run test:browser   # whole workflow in headless Chrome; build first, ports 3000 and 8000 free
npm run backend        # local service on 127.0.0.1:8000
backend/.venv/bin/python -m backend.manage check-policy   # prove the policy with Z3
backend/.venv/bin/python -m research.risk_models.report --check   # repeat the Phase 8 numbers
backend/.venv/bin/python -m research.experiments.compare --check   # repeat the Phase 12 numbers
```

Database set-up commands are in `docs/INSTALL_MACOS.md`. After changing a model, add an Alembic migration; a test compares the two.
