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

| Phase | State |
|---|---|
| 1 to 11: audit, identity register, signed credentials, holder proof, policy, face check, simulated sessions, risk models, adaptive checks, benchmarks, QR codes and screens, experiments | Built |
| 13: final review | Planned |

**Research question:** can SHIELD reduce waiting time and prompts while keeping every mandatory check and comparable error rates? **This was not shown.** Every mandatory check was kept, but asking less often also let more attacks through, and AI ranking did no better than a short hand-written rule. All of this is on simulated sessions with assumed times. See the [experiment report](research/EXPERIMENT_REPORT.md).

## Measured so far

| What | Result |
|---|---|
| Automatic tests | 426 backend tests, 179 frontend tests and 82 checks in a browser pass |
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

## Try it

Follow the [setup steps](#shield-local-service), then the [demo guide](docs/DEMO_GUIDE.md).

| Document | What is in it |
|---|---|
| [Progress log](docs/PROGRESS.md) | What was done in each phase, with evidence |
| [Architecture](docs/ARCHITECTURE.md) | Roles, trust and data |
| [Credential format](docs/CREDENTIAL_FORMAT.md) | What is signed, how it is checked, and the assumptions |
| [Policy](docs/POLICY.md) | The rules, what is proved, and what is not |
| [Face check](research/face_comparison/README.md) | Licences, method and error rates |
| [Simulated sessions](research/simulation/README.md) | What is real, measured or assumed, and the data dictionary |
| [Risk models](research/risk_models/README.md) | Results, model cards, and one command to check every number |
| [Adaptive checks](research/adaptive/README.md) | How a check is suggested, first results and limits |
| [Experiment report](research/EXPERIMENT_REPORT.md) | The final comparison: method, results, negative results and limits |
| [Benchmarks](research/benchmarks/README.md) | Times, memory, method and what is still assumed |
| [ML-KEM-768 experiment](research/key_establishment/README.md) | Method and results |
| [Audit of the minor project](docs/CURRENT_PROJECT_AUDIT.md) | What the earlier app really did |

---

# The minor project: GSP Security Platform

SHIELD grew out of this earlier app, which is still included. It is a browser demonstration of hashing, post-quantum signatures and an identity card. Its tabs are under **Earlier project** in the app; the other screens are SHIELD.

## 📋 Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Architecture](#architecture)
- [Cryptographic Pipeline](#cryptographic-pipeline)
- [Post-Quantum Cryptography](#post-quantum-cryptography)
- [Global State](#global-state)
- [Getting Started](#getting-started)
- [SHIELD local service](#shield-local-service)
- [Usage Flow](#usage-flow)
- [Component Reference](#component-reference)
- [Library Reference](#library-reference)
- [Testing](#testing)
- [Scripts](#scripts)
- [Known Issues](#known-issues)
- [Security Notes](#security-notes)

---

## Overview

The **GSP Security Platform** is a client-side Next.js 16 (App Router) web application that simulates a **Gig Security Passport (GSP)** — a demonstration of a digital identity card. It is not connected to any government system.

**No identity data leaves this computer.** The Identity Register tab sends made-up records to a local service on `127.0.0.1`. The other tabs run only in the browser, using the Web Crypto API, `js-sha3`, and `@noble/post-quantum`.

---

## Features

| Feature | Description |
|---|---|
| 🔐 **Input Validator** | Validates Aadhaar (Verhoeff checksum), PAN (`[A-Z]{5}[0-9]{4}[A-Z]`), DOB (18+ check), Email (basic format), and Indian phone numbers (10-digit). Masks values before storing in state. |
| 🧬 **Biometric Capture** | Live webcam feed (MediaDevices API) with CSS scan overlay; captures a JPEG frame via Canvas API and computes its SHA-256 hash entirely client-side. Image is never transmitted. |
| ⚙️ **Encryption Pipeline** | Animated 5-stage pipeline: Input Processing → CIV Generation → HMAC-SHA3 → CRC32 Checksum → GSP ID Output. Supports **Simulated** (`SIM`) and **Real** (`REAL`) crypto modes. |
| 🪪 **7-Layer Identity Mode** | Optional opt-in toggle. SHA3-512 biometric binding, HMAC-SHA3 sovereign root key, time-evolving salt, namespace binding, Base32-Crockford + CRC16 human-safe ID. |
| 📱 **QR Generator** | H-level error-correction QR code (`qrcode.react`) encoding passport metadata; the code is not signed, and the app says that it is not verified. |
| 🆔 **ID Card Designer** | Visual GSP card with biometric photo, GSP ID, masked Aadhaar, validity dates, and embedded QR. Print/Download and JSON export supported. |
| 📊 **Session Summary** | Counts the steps recorded on the page since it was opened. |
| 🗂️ **Audit Trail** | Append-only, color-coded reverse-chronological event timeline. Events: `INPUT_VALIDATION`, `BIOMETRIC_CAPTURE`, `ENCRYPTION_STAGE`, `QR_GENERATION`, `PQC_*`. Accessible via `window.__GSP_AUDIT__`. |
| 📄 **Mentor Report** | 7-item pipeline completeness checklist with PDF export (jsPDF) and JSON export. |
| 🔬 **Stage Inspector** | Per-stage Copy / Trace / Provenance actions; SIM vs REAL badge; timestamp and provenance metadata per stage. |
| ⚛️ **PQC Layer** | NIST post-quantum: **ML-DSA-65** (FIPS 204) digital signatures + **ML-KEM-768** (FIPS 203) key encapsulation via `@noble/post-quantum` v0.7.1. Includes comparison table and educational explainers. |
| 🌙 **Dark-only UI** | Cyberpunk aesthetic — deep blacks, neon cyan/purple, glassmorphism surfaces, Framer Motion animations throughout. |

---

## Tech Stack

| Category | Technology | Version |
|---|---|---|
| **Framework** | [Next.js](https://nextjs.org/) App Router | 16.5.3 |
| **Language** | TypeScript | 5 |
| **UI Library** | React | 19.2.0 |
| **Styling** | TailwindCSS + `tw-animate-css` | 4 |
| **Animations** | [Framer Motion](https://www.framer.com/motion/) | 12.23.26 |
| **Component Primitives** | [Radix UI](https://www.radix-ui.com/) full suite + shadcn/ui | — |
| **Icons** | [Lucide React](https://lucide.dev/) | 0.454.0 |
| **Cryptography (classical)** | Web Crypto API (`SHA-256`, `SubtleCrypto`) + [`js-sha3`](https://npmjs.com/package/js-sha3) (SHA3-256/512) + [`@noble/hashes`](https://npmjs.com/package/@noble/hashes) (HMAC-SHA3) | js-sha3 0.8.x, @noble/hashes 2.4.0 |
| **Cryptography (PQC)** | [`@noble/post-quantum`](https://npmjs.com/package/@noble/post-quantum) — ML-DSA-65 (FIPS 204), ML-KEM-768 (FIPS 203) | 0.7.1 |
| **QR Code** | [`qrcode.react`](https://npmjs.com/package/qrcode.react) | 4.2.0 |
| **PDF Export** | [`jspdf`](https://npmjs.com/package/jspdf) | 2.5.x |
| **Charts** | [Recharts](https://recharts.org/) | 2.15.4 |
| **Forms** | React Hook Form + Zod | 7.x / 3.x |
| **Testing** | [Vitest](https://vitest.dev/) | 1.x |
| **Fonts** | Geist Sans, Geist Mono, Source Serif 4 (via `next/font`) | — |
| **Package Manager** | npm | — |

---

## Project Structure

```
Algorithms/
├── app/
│   ├── globals.css          # TailwindCSS 4 base styles + CSS variables (dark theme tokens)
│   ├── layout.tsx           # Root layout: Geist fonts, metadata
│   └── page.tsx             # Main page: global gspData state + tab router
│
├── components/
│   ├── gsp/                 # All 11 GSP feature components (one per tab)
│   │   ├── security-dashboard.tsx
│   │   ├── input-validator.tsx
│   │   ├── biometric-capture.tsx
│   │   ├── encryption-pipeline.tsx
│   │   ├── id-card.tsx
│   │   ├── qr-generator.tsx
│   │   ├── pqc-layer.tsx
│   │   ├── security-audit-trail.tsx
│   │   ├── mentor-report.tsx
│   │   ├── identity-slide.tsx
│   │   └── process-map.tsx
│   ├── ui/                  # Radix-based shadcn/ui primitives
│   └── theme-provider.tsx   # next-themes (dark mode forced)
│
├── lib/
│   ├── crypto.ts            # sha256Hex, hmacSha3Hex, crc32Hex, generateCIVHex
│   ├── identity.ts          # generateIdentity (7-layer), crc16Hex, base32Encode
│   ├── pipeline.ts          # runPipelineSteps, STAGES constant
│   ├── page-secrets.ts      # Random keys for one page visit, input reference
│   ├── pqc.ts               # ML-DSA-65 sign/verify · ML-KEM-768 encap/decap
│   └── utils.ts             # cn() helper (clsx + tailwind-merge)
│
├── lib/shield/              # Typed service client, wallet, ML-KEM-768 message encryption
├── components/shield/       # Identity Register screen
├── backend/                 # FastAPI service: routes, services, database, schemas, tests
├── research/                # Experiments and their results
├── hooks/
│   └── use-toast.ts         # Toast notification hook
│
├── test/
│   ├── crypto.test.ts       # SHA-256, HMAC-SHA3, CRC32, CIV generation
│   ├── identity.test.ts     # 7-layer identity, CRC16, Base32
│   ├── pipeline.test.ts     # Pipeline stage orchestration (SIM + REAL)
│   ├── id-card.test.ts      # formatGspId output formatting
│   ├── pqc.test.ts          # ML-DSA-65 + ML-KEM-768 round-trips, NIST vectors
│   └── e2e.test.ts          # End-to-end integration
│
├── public/                  # Static assets (icons, card watermark)
├── styles/                  # Additional global styles
├── components.json          # shadcn/ui configuration
├── next.config.mjs
├── postcss.config.mjs
├── tsconfig.json
└── package.json
```

---

## Architecture

```
┌────────────────────────────────────────────────────────────────┐
│                    GSP Security Platform                        │
│                      (Next.js 16 App)                           │
├────────────────────────────────────────────────────────────────┤
│  Presentation Layer  │  app/page.tsx  (tab routing + state)     │
│                      │  app/layout.tsx (fonts, analytics)       │
├──────────────────────┼─────────────────────────────────────────┤
│  Component Layer     │  components/gsp/*  (11 feature comps)    │
│                      │  components/ui/*   (shadcn/ui prims)     │
├──────────────────────┼─────────────────────────────────────────┤
│  Domain / Logic      │  lib/crypto.ts   (SHA-256, HMAC, CRC)   │
│                      │  lib/identity.ts (7-layer derivation)    │
│                      │  lib/pipeline.ts (stage orchestrator)    │
│                      │  lib/pqc.ts      (ML-DSA-65, ML-KEM-768) │
│                      │  lib/utils.ts    (shared helpers)        │
├──────────────────────┼─────────────────────────────────────────┤
│  Browser APIs        │  Web Crypto API · MediaDevices API       │
│                      │  Canvas API · window.__GSP_AUDIT__       │
└────────────────────────────────────────────────────────────────┘
```

### Component Dependency Map

```
app/page.tsx  (gspData state)
  ├── SecurityDashboard      ← reads auditEvents, pipeline stats
  ├── InputValidator         ← writes inputHash, maskedInput, inputType
  ├── BiometricCapture       ← writes biometricHash, photoUrl
  ├── EncryptionPipeline     ← reads inputHash + biometricHash
  │     └── lib/pipeline.ts  ← runPipelineSteps()
  │           ├── lib/crypto.ts
  │           └── lib/identity.ts  (7-layer mode)
  ├── IDCard                 ← reads gspId, photoUrl, qrData
  ├── QRGenerator            ← reads/writes qrData
  ├── SecurityAuditTrail     ← reads auditEvents
  ├── MentorReport           ← reads all gspData fields
  └── PqcLayer               ← STANDALONE — reads gspData.gspId only
        └── lib/pqc.ts       ← ML-DSA-65 + ML-KEM-768 (no state mutations)
```

---

## Cryptographic Pipeline

### Standard Mode (5-Stage)

```
Input Data (Aadhaar / PAN / DOB / Email / Phone)
        │
        ▼
┌──────────────────┐
│  Stage 1: INPUT  │  HMAC-SHA3-256(key=page key, msg=input)   → inputHash
└────────┬─────────┘
         │
         ▼
┌──────────────────┐
│  Stage 2: CIV    │  SHA-256(inputHash | biometricHash | ts)  → CIV
└────────┬─────────┘  (Core Identity Vector)
         │
         ▼
┌──────────────────┐
│  Stage 3: HMAC   │  HMAC-SHA3-256(key=page key 2, msg=CIV)   → H1
└────────┬─────────┘
         │
         ▼
┌──────────────────┐
│ Stage 4: CHECKSUM│  CRC32(CIV + H1)                         → checksum
└────────┬─────────┘
         │
         ▼
┌──────────────────┐
│ Stage 5: OUTPUT  │  SHA-256(CIV + H1 + checksum)            → GSP ID (64-char hex)
└──────────────────┘
```

### 7-Layer Sovereign Identity Mode (opt-in toggle)

```
Layer 1: Aadhaar Proof Verification  — external / simulated proof check
Layer 2: Biometric Binding           — SHA3-512(embedding | deviceSalt | issuerSalt)
Layer 3: CIV Generation              — SHA3-512(proof | dob | gender | bioHash | issuerSalt)
Layer 4: Sovereign Root Key          — HMAC-SHA3(key=nationalRootKey, msg=CIV)        → H1
Layer 5: Time-Evolving Salt          — SHA3-256(masterTimeSalt | epochYear)            → timeSalt
                                       HMAC-SHA3(key=timeSalt, msg=H1)                → H2
Layer 6: Namespace Binding           — SHA3-256(H2 | role | region)                   → H3
Layer 7: Human-Safe ID Encoding      — Base32-Crockford(H3[0:5 bytes]) + CRC16
                                       → {ROLE}-{REGION}-{base32}-{crc16}
```

**Example 7-layer output:** `GSP-GEN-A3M9KQ2R-1F4C`

### Cryptographic Primitives

| Primitive | Library | Sync? | Where Used |
|---|---|---|---|
| SHA-256 | Web Crypto API (`crypto.subtle`) | **async** | `lib/crypto.ts` — input hash, CIV, final GSP ID |
| SHA3-256 / SHA3-512 | `js-sha3` | sync | `lib/crypto.ts`, `lib/identity.ts` |
| HMAC-SHA3-256 | `@noble/hashes` | sync | `lib/crypto.ts` — stage 3 |
| CRC32 | Custom lookup table | sync | `lib/crypto.ts` — stage 4 checksum |
| CRC16 CCITT-FALSE | Custom | sync | `lib/identity.ts` — human-safe ID suffix |
| Base32 Crockford | Custom | sync | `lib/identity.ts` — human-safe ID body |
| ML-DSA-65 | `@noble/post-quantum/ml-dsa.js` | sync | `lib/pqc.ts` — quantum-safe signatures (FIPS 204) |
| ML-KEM-768 | `@noble/post-quantum/ml-kem.js` | sync | `lib/pqc.ts` — quantum-safe KEM (FIPS 203) |

> **Important:** `sha256Hex` is `async` — always `await` it. PQC operations are **synchronous** — do **not** `await` them.

---

## Post-Quantum Cryptography

The **⚛ PQC Layer** tab demonstrates NIST-standardised post-quantum algorithms via [`@noble/post-quantum`](https://npmjs.com/package/@noble/post-quantum) v0.7.1 — pure TypeScript, no WebAssembly, FIPS-compliant.

### Algorithm Summary

| Algorithm | Standard | Purpose | Key / Output Sizes |
|---|---|---|---|
| **ML-DSA-65** | FIPS 204 | Digital signatures | pubKey 1952 B · secretKey 4032 B · signature 3309 B |
| **ML-KEM-768** | FIPS 203 | Key encapsulation | pubKey 1184 B · secretKey 2400 B · ciphertext 1088 B · sharedSecret 32 B |

### Classical vs Post-Quantum

| Operation | Classical | Post-Quantum | Quantum Safe? |
|---|---|---|---|
| Digital signature | ECDSA P-256 (64 B sig) | ML-DSA-65 (3309 B sig) | ✅ |
| Key exchange | ECDH P-256 (65 B ct) | ML-KEM-768 (1088 B ct) | ✅ |
| Hashing | SHA-256, SHA3-512 | Unchanged (Grover halves security only) | ✅ |

### What the PQC tab lets you do

- **ML-DSA-65 panel** — generate a keypair, sign the current GSP ID, verify the signature. Optionally tamper with the message to observe `INVALID ✗`.
- **ML-KEM-768 panel** — generate a keypair, encapsulate a shared secret, decapsulate it, and confirm the secrets match (`MATCH ✓`).
- Each panel displays algorithm metadata, an expandable educational explainer, and emits audit events (`PQC_DSA_KEYGEN`, `PQC_DSA_SIGN`, `PQC_DSA_VERIFY`, `PQC_KEM_KEYGEN`, `PQC_KEM_ENCAP`, `PQC_KEM_DECAP`).
- A comparison table shows classical vs PQC algorithm sizes and quantum safety.

> **Note:** Secret keys are masked by default. Keypairs are ephemeral (regenerated on each button click).

---

## Global State

`app/page.tsx` maintains a single `gspData` object passed as props to all tab components:

```typescript
interface GspData {
  inputHash: string;            // HMAC-SHA3-256 of validated input, random page key
  biometricHash: string;        // SHA-256 of captured JPEG frame
  maskedInput: string;          // Masked display value (e.g. "XXXXXXXX56")
  inputType: string;            // "aadhaar" | "pan" | "dob" | "email" | "phone"
  pipelineResult: PipelineResult | null;
  gspId: string;                // Final human-safe GSP ID
  qrData: string;               // JSON-serialized passport metadata for QR
  auditEvents: AuditEvent[];    // Append-only event log (never filter/delete)
}
```

State is **not persisted** — refreshing the page resets everything. Do not introduce Redux, Zustand, or Context API unless state complexity grows significantly.

---

## Getting Started

### Prerequisites

- **Node.js** 22 or later
- **npm**
- **Python** 3.14 for the local service

### Install

```bash
# Clone the repository
git clone <repository-url>
cd Algorithms

# Install with npm
npm install
```

### Development

```bash
npm run dev
```

Open [http://localhost:3000](http://localhost:3000) in your browser.

> **Camera access requires HTTPS or localhost.** `MediaDevices.getUserMedia()` will fail on plain HTTP in production.

### Production Build

```bash
npm run build
npm run start
```

---

## SHIELD local service

A FastAPI service with a SQLite register for fictional students, public keys, credentials, expiry, revocation, verification sessions, one-time challenges, decisions and a hash-linked audit log. It listens only on `127.0.0.1` and accepts requests only from the local frontend.

The issuer signs each credential with ML-DSA-65, and the verifier checks it with an issuer key installed in advance. See [docs/CREDENTIAL_FORMAT.md](docs/CREDENTIAL_FORMAT.md).

**Optional face check:** compares a photo with an encrypted template. A mismatch asks for a review. See [research/face_comparison/README.md](research/face_comparison/README.md) for its error rates and limits.

**Holder proof:** the verifier sends a fresh challenge and the wallet signs it, so a copied credential is denied. See `docs/CREDENTIAL_FORMAT.md` for the limits.

### First-time setup

Run from the project folder:

```bash
npm install
python3 -m venv backend/.venv
backend/.venv/bin/python -m pip install -r backend/requirements.txt
backend/.venv/bin/python -m backend.manage migrate
backend/.venv/bin/python -m backend.manage set-issuer-password
backend/.venv/bin/python -m backend.manage seed
```

`set-issuer-password` also creates the issuer's signing key, encrypted with that password. If you forget the password, the key cannot be recovered. `seed` asks for the same password, because it signs the credentials it adds.

`seed` adds four made-up students: two with active credentials, one expired and one revoked. Their keys are placeholders that cannot sign anything.

### Start it

Use two Terminal windows, both in the project folder:

```bash
npm run backend     # window 1: http://127.0.0.1:8000/health
npm run dev         # window 2: http://localhost:3000
```

Open the **Identity Register** tab and sign in with the issuer password. Stop either one with Control-C.

### Other commands

```bash
npm run test:backend                                  # backend tests
npm run test:browser                                  # whole workflow in headless Chrome, after npm run build
backend/.venv/bin/python -m backend.manage check-audit  # check the audit log's links
backend/.venv/bin/python -m backend.manage check-policy # prove the decision rules with Z3
backend/.venv/bin/python -m backend.manage fetch-face-models # once, needs the internet: for the optional face check
```

To show the sign-in expiring, start the service with `npm run backend -- --sign-in-minutes 1`. The usual 30 minutes can be shortened, not extended.

Step-by-step demonstrations are in [docs/DEMO_GUIDE.md](docs/DEMO_GUIDE.md), and [docs/IDENTITY_RECORD_TRACE.md](docs/IDENTITY_RECORD_TRACE.md) shows where the minor project ends and SHIELD begins.

The register and the issuer's keys are in `backend/.data/`. Git ignores that folder. Run `migrate` again after updating the code. Credentials from before signing was added stay in the register but are marked as not signed.

---

## Usage Flow

Follow this step-by-step sequence to generate a complete GSP passport:

### Step 1 — Input Validator
1. Navigate to the **Input Validator** tab
2. Select an input type: `Aadhaar`, `PAN`, `DOB`, `Email`, or `Phone`
3. Enter the value — real-time ✓ / ✗ validation feedback appears
4. Click **Validate & Generate Hash** → SHA-256 is computed via Web Crypto API
5. Data is masked and stored in global `gspData`

### Step 2 — Biometric Capture
1. Navigate to the **Biometric Capture** tab
2. Click **Start Capture** → grant camera permission
3. Click **Capture & Process** → SHA-256 of the JPEG frame is computed client-side
4. The biometric hash propagates to `gspData.biometricHash`

### Step 3 — Encryption Pipeline
1. Navigate to the **Encryption Pipeline** tab
2. *(Optional)* Toggle **Use real crypto** — switches from simulated random values (`SIM`) to cryptographically real outputs (`REAL`)
3. *(Optional)* Toggle **Use 7-layer ID flow** — activates the sovereign identity derivation
4. Click **Start Encryption Pipeline** → 5 stages animate sequentially
5. Use the **Stage Inspector** to copy, trace, or view provenance per stage; export the full report as JSON

### Step 4 — ID Design
1. Navigate to the **ID Design** tab
2. The right panel renders the **GSP ID Card** with your biometric photo, GSP ID, and embedded QR
3. Click **Print / Download** or **Download JSON**

### Step 5 — QR Generator
1. Navigate to the **QR Generator** tab
2. Click **Generate QR Code** → H-level error-correction QR is rendered
3. The app shows that the code is not signed, so it is not verified

### Step 6 — Audit Trail
1. Navigate to the **Audit Trail** tab
2. Browse the full color-coded event timeline — every action across all tabs is logged
3. Stats: Total Events · Successful Events · Unique Action Types

### Step 7 — PQC Layer *(optional)*
1. Navigate to the **⚛ PQC Layer** tab
2. In the ML-DSA-65 panel: generate a keypair, sign the GSP ID, verify or tamper
3. In the ML-KEM-768 panel: generate a keypair, encapsulate and decapsulate a shared secret

### Session Summary
The **Session Summary** tab counts the steps recorded on the page. The **Mentor Checklist** below it can be exported as **PDF** or **JSON**.

---

## Component Reference

| Component | File | Description |
|---|---|---|
| `SecurityDashboard` | `security-dashboard.tsx` | Counts of steps recorded and successful |
| `InputValidator` | `input-validator.tsx` | Validates Aadhaar / PAN / DOB / Email / Phone; SHA-256 hash output; input masking |
| `BiometricCapture` | `biometric-capture.tsx` | Live webcam feed + CSS scan overlay; SHA-256 hash of captured JPEG frame |
| `EncryptionPipeline` | `encryption-pipeline.tsx` | Animated 5-stage pipeline; SIM / REAL modes; 7-layer toggle; Stage Inspector |
| `IDCard` | `id-card.tsx` | Visual GSP card with photo, QR embed, GSP ID, dates; Print & JSON export |
| `QRGenerator` | `qr-generator.tsx` | QR code generation (level H) + in-app integrity verification |
| `SecurityAuditTrail` | `security-audit-trail.tsx` | Color-coded event timeline; total / success / unique event stats |
| `MentorReport` | `mentor-report.tsx` | 7-item pipeline completeness checklist; PDF (jsPDF) + JSON export |
| `IdentitySlide` | `identity-slide.tsx` | Conceptual identity framework presentation slides |
| `ProcessMap` | `process-map.tsx` | Visual map of the GSP pipeline process |
| `PqcLayer` | `pqc-layer.tsx` | ML-DSA-65 signature panel + ML-KEM-768 KEM panel; comparison table; explainers |

---

## Library Reference

### `lib/crypto.ts`

| Function | Signature | Description |
|---|---|---|
| `sha256Hex` | `(input: string \| Uint8Array) => Promise<string>` | SHA-256 via Web Crypto API → hex string. **Async — always await.** |
| `hmacSha3Hex` | `(key: string \| Uint8Array, msg: string \| Uint8Array) => string` | HMAC-SHA3-256 via `@noble/hashes`. Sync. |
| `crc32Hex` | `(input: string \| Uint8Array) => string` | CRC32 checksum → 8-char padded hex. Sync. |
| `generateCIVHex` | `({ inputHash, biometricHash, timestamp }) => Promise<string>` | SHA-256 of `inputHash\|biometricHash\|timestamp` → CIV hex. Async. |

### `lib/identity.ts`

| Function | Signature | Description |
|---|---|---|
| `generateIdentity` | `(params) => Promise<IdentityResult>` | Full 7-layer sovereign identity → `{ civ, h1, h2, h3, entropy, crc, gspId }` |
| `crc16Hex` | `(input: string \| Uint8Array) => string` | CRC16 CCITT-FALSE → 4-char hex. Sync. |
| `base32Encode` | `(bytes: Uint8Array) => string` | Base32 Crockford encoding for human-safe IDs. Sync. |

### `lib/pipeline.ts`

| Export | Description |
|---|---|
| `STAGES` | Array of 5 stage descriptors (`{ id, name }`) |
| `runPipelineSteps(data, useRealCrypto, useIdentityFlow)` | Runs all pipeline stages sequentially; returns per-stage outputs with timestamp and provenance metadata |

### `lib/pqc.ts`

> **Import paths must include `.js`**: `@noble/post-quantum/ml-dsa.js` and `@noble/post-quantum/ml-kem.js`. All PQC functions are **synchronous**.

| Function | Signature | Description |
|---|---|---|
| `generateDsaKeyPair` | `() => DsaKeyPair` | ML-DSA-65 keypair: `{ publicKey: 1952 B, secretKey: 4032 B }` |
| `signGspId` | `(gspId: string, secretKey: Uint8Array) => DsaSignResult` | Signs GSP ID with ML-DSA-65 → 3309-byte signature. **Args: message first, then secretKey.** |
| `verifyGspId` | `(gspId: string, signature: Uint8Array, publicKey: Uint8Array) => DsaVerifyResult` | Verifies ML-DSA-65 signature → `{ valid: boolean }` |
| `generateKemKeyPair` | `() => KemKeyPair` | ML-KEM-768 keypair: `{ publicKey: 1184 B, secretKey: 2400 B }` |
| `kemEncapsulate` | `(publicKey: Uint8Array) => KemEncapResult` | Returns `{ cipherText: 1088 B, sharedSecret: 32 B }` — **note: `cipherText` with capital T** |
| `kemDecapsulate` | `(cipherText: Uint8Array, secretKey: Uint8Array) => KemDecapResult` | Decapsulates → recovered `sharedSecret: 32 B` |
| `toHex` | `(bytes: Uint8Array) => string` | Bytes → lowercase hex string |
| `formatBytesPreview` | `(bytes: Uint8Array) => string` | Short preview: `aaff…dd11 (3309 bytes)` |

---

## Testing

The project uses **Vitest** (not Jest). Config is in `package.json` under `"test"`. Web Crypto API is provided by Node.js. Node 20+ is required for `@noble/post-quantum` (uses `globalThis.crypto`).

```bash
# Run all tests
npm run test

# Watch mode
npx vitest --watch
```

| Test File | Coverage |
|---|---|
| `test/crypto.test.ts` | `sha256Hex`, `hmacSha3Hex`, `crc32Hex`, `generateCIVHex` |
| `test/identity.test.ts` | 7-layer identity derivation, `crc16Hex`, `base32Encode` |
| `test/pipeline.test.ts` | `runPipelineSteps` — simulated + real crypto modes, known values, page secrets |
| `test/id-card.test.ts` | `formatGspId` output formatting |
| `test/pqc.test.ts` | **47 tests**: ML-DSA-65 keygen / sign / verify (incl. tamper detection); ML-KEM-768 keygen / encap / decap round-trip; `toHex` / `fromHex` utils. 40 official NIST ML-DSA-65 vectors. Tests with random keys assert on sizes and logical outcomes, never on exact byte values. |
| `test/key-establishment.test.ts` | Published ML-KEM-768 vectors; encrypted messages, changed ones refused |
| `test/validation.test.ts` | Aadhaar checksum and masking, age calculation |
| `test/holder-proof.test.ts` | The wallet's signed reply |
| `test/shield-client.test.ts` | Typed client for the local service, and the wallet |
| `test/e2e.test.ts` | End-to-end integration: input → pipeline → GSP ID output |

---

## Scripts

| Script | Command | Description |
|---|---|---|
| **dev** | `npm run dev` | Start Next.js development server with hot reload |
| **build** | `npm run build` | Production build |
| **start** | `npm run start` | Start production server |
| **test** | `npm run test` | Run Vitest test suite |
| **lint** | `npm run lint` | Run ESLint |
| **backend** | `npm run backend` | Start the local service |
| **test:backend** | `npm run test:backend` | Run the backend tests |

---

## Known Issues

| # | Description | Priority |
|---|---|---|
| 2 | Pipeline animation sometimes skips stage 3 on slow devices (Framer Motion timing) | High |
| 3 | The QR code on this tab is not signed, so it cannot be verified | Medium |
| 4 | Mentor PDF font rendering differs across OS (jsPDF built-in fonts, no custom embedding) | Low |
| 5 | PQC keypairs are ephemeral — regenerated on each button click, not persisted | Low |

---

## Security Notes

> This platform is an **educational and demonstration tool** for cryptographic identity systems. It is not production-ready as-is.

- **Nothing leaves this computer.** Only the Identity Register tab uses a backend, and it runs on `127.0.0.1`.
- **Input values are masked** before they leave the input form. For Aadhaar only the last four digits are kept. Exports carry a keyed reference to the input (HMAC-SHA3-256). Its random key stays in the page, so the input cannot be guessed from the reference. PAN and phone numbers keep only the last two characters, and dates and email addresses are hidden completely. Still use only made-up data.
- **Photos stay on this computer.** The Biometric Capture tab keeps the photo in the page. The optional face check in the Identity Register tab sends one photo to the local service, which compares it and does not store it. It stores an encrypted template only for people who agreed. There is no liveness check.
- **Simulated mode** (`SIM`) generates random values — always clearly distinguished from real crypto (`REAL`) via badges in the Stage Inspector.
- **Demo salts** (`demo_national_root_key`, `master_salt`) are insecure defaults in `lib/identity.ts`. The app does not use them: it passes random values made for each page visit. A real deployment would need lasting, cryptographically random 32-byte values.
- **PQC keypairs are ephemeral.** For production: store ML-DSA secret keys in an HSM; distribute ML-KEM public keys via a trusted certificate authority.
- **Two audit logs.** The Audit Trail tab shows this page's activity and is cleared on refresh. The register's log is saved in SQLite and each entry is linked to the one before it by a hash.
- **`sha256Hex` is async.** Never call it synchronously. PQC operations (`signGspId`, `verifyGspId`, `kemEncapsulate`, etc.) are **synchronous** — do not `await` them.

---

*Built with Next.js 16 · React 19 · TailwindCSS 4 · Framer Motion 12 · `@noble/post-quantum` v0.7.1 (FIPS 203 + FIPS 204)*

