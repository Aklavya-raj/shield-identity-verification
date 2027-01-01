# SHIELD architecture

**Status:** 1 January 2027, after Phase 13. Detailed diagrams are in `DIAGRAMS.md`. Only the parts marked *exists* are built. The minor project's design is in the root `architecture.md`.

## Overview

```mermaid
flowchart TD
  I[Issuer: signs credential] --> API
  W[Wallet: signs fresh challenge] --> API
  V[Verifier: starts request] --> API
  API[FastAPI service on 127.0.0.1] --> C[Credential checks]
  C --> P[Policy engine]
  P -->|permitted optional checks| R[AI ranking]
  R -->|suggested order| P
  P --> D{GRANT / DENY / REVIEW}
  API <--> DB[(SQLite)]
```

## Verification flow

1. The verifier creates a request with a fresh, random, short-lived challenge.
2. The wallet signs the challenge together with the credential, verifier, request and session identifiers.
3. The verifier checks the issuer signature, expiry, revocation status and holder signature, and consumes the challenge, all in one transaction.
4. The policy engine denies if a mandatory check fails. If policy asks for more evidence, the AI ranks only the permitted checks.
5. The policy engine decides, and the audit log records the result and reason.

## Roles and trust

| Role | Holds | Must not |
|---|---|---|
| Issuer | Issuer private key | Hold the student's private key |
| Wallet | Holder private key, credential | Decide whether it is valid |
| Verifier | Trusted issuer public key, installed in advance | Trust a key carried in the credential or QR code |
| Policy engine | Compiled rules, proved with Z3 at start-up; see `POLICY.md` | Accept missing mandatory evidence |
| AI ranking | Current evidence, measured costs | Grant, deny or skip a mandatory check |

**Limits.** All roles run on one Mac, so this shows separate keys, not separate hardware. Software keys are not equivalent to hardware-protected keys. A hash-linked log shows that an entry was edited, but cannot by itself show that the latest entries were removed.

## Folder layout

Folders are created in the phase that first needs them.

```text
app/page.tsx                    exists; one page, so the wallet is not lost between screens
components/gsp|ui/              exists, reused
components/shield/              exists (overview, issuer, wallet, verifier, policy and research screens)
lib/crypto|identity|pipeline|pqc.ts   exists
lib/shield/api/, wallet.ts, holder-proof.ts, key-establishment.ts   exists
lib/page-secrets.ts             exists
lib/shield/qr/                  exists; splits a credential over QR codes and joins it again
test/browser/                   exists; the whole workflow in headless Chrome
backend/main.py, manage.py, requirements.txt   exists
backend/database|routes|services|schemas|tests/   exists
backend/policy/                 exists
backend/biometrics/             exists
research/key_establishment/     exists, separate experiment
research/face_comparison/       exists; pictures are not in Git
research/simulation/            exists; the login dataset and sessions are not in Git
research/risk_models/           exists; advice only, not connected to the service
research/results/risk_models/   exists; tables and plots of Phase 8
backend/advice/                 exists; orders permitted checks, decides nothing
research/adaptive/              exists; estimates and development run of Phase 9
research/experiments/           exists; frozen plan and final comparison of Phase 12
research/benchmarks/            exists; raw timings, stopwatch and timing model of Phase 10
docs/                           exists
```

## Reuse

| Existing part | Use in SHIELD |
|---|---|
| `lib/pqc.ts` | Starting point for signatures and key establishment. Official vectors are tested. The PQC tab uses it; credentials do not |
| `components/ui/` | All new screens |
| `biometric-capture.tsx` | Camera handling only. Its image hash is not a match score |
| `id-card.tsx` | Card layout, without the Aadhaar field |
| `qr-generator.tsx` | QR drawing. Its fake check was removed in Phase 4 |
| `security-audit-trail.tsx` | Display, fed from the database |

## Data model (exists)

| Table | Main fields | Rules |
|---|---|---|
| `students` | random ID, fictional reference | Reference is unique |
| `holder_keys` | student, algorithm, public key | Public key is unique; ML-DSA-65 keys are 1,952 bytes |
| `face_templates` | student, nonce, encrypted template, time | One per student. No picture. The key is outside the database |
| `credentials` | random ID, student, key, version, issued, expires, revoked, reason, signed text, signature | Revocation is permanent |
| `verification_sessions` | verifier, purpose, expires | State is worked out, not stored |
| `challenges` | session, nonce, expires, consumed | Nonce is unique and consumed once |
| `decisions` | session, result, reason, policy version, outcome of each check, face result | One final decision per session |
| `issuer_account` | password salt and scrypt hash | One row |
| `audit_events` | sequence, time, action, result, reason, subject ID, previous hash, hash | Append only. No raw identity or face data |

Credential state is worked out from the revocation and expiry times at each query, with revoked taking priority over expired. No private keys are stored in this database. The signed text and the keys are described in `CREDENTIAL_FORMAT.md`.

## Open decisions

| # | Decision | Needed by | Notes |
|---|---|---|---|
| O1 | **Settled: in the Python service**, with `cryptography` 51.0.1 (OpenSSL 4.1.1) | Phase 3 | Passed the official vectors and agrees with `@noble/post-quantum`; see `PROGRESS.md`. The synopsis names `@noble/post-quantum`, which stays on the wallet side. A result computed in the browser is not acceptable evidence |
| O2 | **Settled: 22**, named in `.nvmrc`; not yet installed | Phase 2 | The documents and earlier benchmarks use 22; 26 is installed |
| O3 | **Settled: npm** | Phase 2 | npm recommended: its lockfile is current |
| O4 | **Settled:** the issuer, after signing in with a local password | Phase 2 | Any local program can call the service unless issuer actions are protected |
| O5 | **Settled:** YuNet (MIT) and SFace (Apache 2.0), tested on rendered faces from DigiFace-1M (non-commercial research) | Phase 6 | No photos of real people are needed. Accuracy on real people stays unmeasured until people agree to take part |
