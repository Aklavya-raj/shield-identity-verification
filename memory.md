# 🧠 Project Memory — GSP Security Platform

> Persistent context for AI assistants and contributors.  
> Update this file whenever a significant decision is made, a pattern is established, or an important constraint is discovered.

---

## 1. Project Identity

| Field | Value |
|---|---|
| **Project Name** | GSP Security Platform (Gig Security Passport) |
| **Repo** | `Algorithms/` (local, Next.js 16 App Router) |
| **Stack** | Next.js 16 · React 19 · TypeScript 5 · TailwindCSS 4 · Framer Motion 12 |
| **Package Manager** | npm (primary) / pnpm (also supported) |
| **Test Runner** | Vitest |
| **Design Theme** | Cyberpunk dark mode · Glassmorphism · Cyan/Purple neon accents |

---

## 2. Key Architectural Decisions

### 2.1 Client-side only
**Decision**: All cryptographic operations run in the browser. No server exists.  
**Rationale**: Eliminates a server-side attack surface; demonstrates that sovereign identity derivation requires no centralised trust.  
**Constraint**: No fetch/XHR to any backend for identity data. Enforced by `rules.md`.

### 2.2 Global state via `gspData` in `page.tsx`
**Decision**: Single `useState` object in `app/page.tsx` passed as props to all tab components.  
**Rationale**: App state is small and linear (follows the pipeline stages). External state management would add unnecessary complexity.  
**Do not change to**: Redux, Zustand, Context API — unless state complexity grows significantly.

### 2.3 Two crypto modes: SIM and REAL
**Decision**: Pipeline supports a "simulated" mode (random values) and a "real" mode (cryptographically correct via Web Crypto + js-sha3).  
**Rationale**: Allows demo/education use without requiring valid personal data.  
**Important**: The UI MUST always make the mode unambiguous (`SIM` badge vs `REAL` badge).

### 2.4 7-layer identity mode is opt-in
**Decision**: The 7-layer Sovereign Identity Mode is a toggle, not the default.  
**Rationale**: The standard 5-stage pipeline is the primary educational path. The 7-layer mode is an advanced demonstration.

### 2.5 Demo salts are intentionally insecure
**Decision**: `demo_national_root_key` and `master_salt` are committed as demo values.  
**Rationale**: This is an educational platform. The insecurity of demo salts is documented prominently.  
**Action required for production**: Replace with cryptographically random 32-byte values.

---

## 3. File Map (Key Files)

| File | Purpose |
|---|---|
| `app/page.tsx` | Root page, global `gspData` state, tab router |
| `app/layout.tsx` | Root layout: Geist fonts, Vercel Analytics, metadata |
| `app/globals.css` | TailwindCSS 4 base, CSS custom properties (dark theme tokens) |
| `lib/crypto.ts` | `sha256Hex`, `hmacSha3Hex`, `crc32Hex`, `generateCIVHex` |
| `lib/identity.ts` | `generateIdentity` (7-layer), `crc16Hex`, `base32Encode` |
| `lib/pipeline.ts` | `runPipelineSteps`, `STAGES` constant |
| `lib/pqc.ts` | `generateDsaKeyPair`, `signGspId`, `verifyGspId`, `generateKemKeyPair`, `kemEncapsulate`, `kemDecapsulate` |
| `lib/utils.ts` | `cn()` helper (clsx + tailwind-merge) |
| `hooks/use-toast.ts` | Toast notification hook |
| `components/gsp/` | All 11 feature components (one per tab, including `pqc-layer.tsx`) |
| `components/ui/` | shadcn/ui Radix-based primitives |
| `test/` | Vitest unit + e2e tests |
| `prd.md` | Product requirements |
| `architecture.md` | System architecture |
| `rules.md` | Engineering rules |
| `design.md` | Design system |
| `task.md` | Task tracker |
| `memory.md` | This file |

---

## 4. Cryptographic Primitives In Use

| Primitive | Library | Where Used |
|---|---|---|
| SHA-256 | Web Crypto API (`crypto.subtle`) | `lib/crypto.ts` — input hash, CIV, final GSP ID |
| SHA3-256 / SHA3-512 | `js-sha3` | `lib/crypto.ts`, `lib/identity.ts` |
| HMAC-SHA3-256 | `js-sha3` (custom HMAC impl) | `lib/crypto.ts` — stage 3 |
| CRC32 | Custom (lookup table) | `lib/crypto.ts` — stage 4 checksum |
| CRC16 CCITT-FALSE | Custom | `lib/identity.ts` — human-safe ID suffix |
| Base32 Crockford | Custom | `lib/identity.ts` — human-safe ID body |
| **ML-DSA-65** | `@noble/post-quantum/ml-dsa.js` | `lib/pqc.ts` — quantum-safe digital signatures (FIPS 204) |
| **ML-KEM-768** | `@noble/post-quantum/ml-kem.js` | `lib/pqc.ts` — quantum-safe key encapsulation (FIPS 203) |

---

## 5. GSP ID Format

**Standard 5-stage output**: 64-char SHA-256 hex string  
**7-layer human-safe ID**: `{ROLE}-{REGION}-{BASE32_5BYTES}-{CRC16}`  
**Example**: `GSP-GEN-A3M9KQ2R-1F4C`

---

## 6. Important Gotchas & Constraints

- **Camera requires HTTPS or localhost**: `MediaDevices.getUserMedia()` will fail on plain HTTP in production.
- **Web Crypto is async**: `sha256Hex` is `async`. All callers must `await` it. Never call synchronously.
- **CRC32 is synchronous**: Unlike SHA-256, `crc32Hex` is synchronous (lookup table, no async needed).
- **`js-sha3` HMAC block size**: The custom `hmacSha3Hex` uses block size 136 bytes (SHA3-256 rate). Do not change this without verifying against NIST test vectors.
- **`jspdf` is large**: Only import inside `mentor-report.tsx`. Dynamic import preferred if bundle size becomes an issue.
- **Audit log mutation**: `gspData.auditEvents` is append-only. Never filter or delete events — this would break tamper-evidence.
- **Framer Motion + SSR**: Wrap any `motion.*` components in `'use client'` directive. Server components cannot use Framer Motion.
- **`@noble/post-quantum` sub-path imports need `.js`**: Import as `@noble/post-quantum/ml-dsa.js` (with `.js`). Without the extension, Vite/Vitest throws `Missing specifier` because the exports map uses explicit `.js` keys.
- **`ml_dsa65.sign` is message-first**: `sign(messageBytes, secretKey)` — NOT `sign(secretKey, messageBytes)`. The error thrown (`wrong key length`) is misleading; the real cause is argument order.
- **`ml_kem768.encapsulate` returns `cipherText` (capital T)**: The return shape is `{ cipherText, sharedSecret }`. Using lowercase `ciphertext` will be `undefined`.
- **PQC ops are synchronous**: `ml_dsa65.sign`, `ml_dsa65.verify`, `ml_kem768.keygen`, etc. are all sync. Do NOT `await` them.

---

## 7. Component Dependencies Map

```
page.tsx (gspData state)
  ├── SecurityDashboard         ← reads auditEvents, pipeline stats
  ├── InputValidator            ← writes inputHash, maskedInput
  ├── BiometricCapture          ← writes biometricHash, photoUrl
  ├── EncryptionPipeline        ← reads inputHash + biometricHash
  │     └── lib/pipeline.ts     ← runPipelineSteps()
  │           ├── lib/crypto.ts
  │           └── lib/identity.ts (7-layer mode)
  ├── IDCard                    ← reads gspId, photoUrl, qrData
  ├── QRGenerator               ← reads/writes qrData
  ├── SecurityAuditTrail        ← reads auditEvents
  ├── MentorReport              ← reads all gspData fields
  └── PqcLayer                  ← STANDALONE — reads gspData.gspId only
        └── lib/pqc.ts          ← ML-DSA-65 + ML-KEM-768 (no shared state mutations)
```

---

## 8. Testing Notes

- Tests use **Vitest** (not Jest). Config is in `package.json` under `"test"`.
- `e2e.test.ts` runs the full pipeline programmatically (no browser needed — tests run in Node with `jsdom`).
- Web Crypto API is available in Vitest via the `jsdom` environment.
- `js-sha3` works identically in Node and browser — no mocking needed.
- **`pqc.test.ts` is determinism-agnostic**: PQC tests assert on key/signature/ciphertext sizes and logical outcomes (verify true/false, secrets match) — never on exact byte values since keygen is random.
- **`@noble/post-quantum` works in Node 20+**: No polyfills needed. The library uses `globalThis.crypto` which is built into Node 20+.

---

## 9. Known Open Issues

| Issue | Impact | Notes |
|---|---|---|
| Camera permission error has no UX message | Medium | User sees browser native error only |
| QR verification logic is simulated | Medium | Always returns VERIFIED; real parse + verify not implemented |
| Pipeline animation skips stage on slow devices | High | Timing issue with Framer Motion sequential delays |
| Mentor PDF font rendering differs across OS | Low | jsPDF uses built-in fonts; custom font embedding not configured |
| PQC keypairs are ephemeral (not persisted) | Low | Demo only; regenerated on each button click |

---

## 10. Decision Log

| Date | Decision | Made By | Reason |
|---|---|---|---|
| 2026-09-22 | Added `prd.md`, `architecture.md`, `rules.md`, `design.md`, `task.md`, `memory.md` | AI + Owner | Formalise project documentation for contributors and AI context |
| 2026-09-22 | Added PQC layer: `lib/pqc.ts`, `components/gsp/pqc-layer.tsx`, `test/pqc.test.ts` | AI + Owner | Demonstrate NIST FIPS 203 + FIPS 204 quantum-safe cryptography |
| 2026-09-22 | Used `@noble/post-quantum` v0.7.1 for PQC | AI + Owner | Pure TS, audited, browser-safe, FIPS-compliant, no WASM overhead |
| 2026-09-22 | Chose ML-DSA-65 + ML-KEM-768 (not SLH-DSA/SPHINCS+) | AI + Owner | Lattice-based algorithms have smaller key sizes and faster ops than hash-based SPHINCS+ |
| 2026-12-28 | Started the major project, SHIELD, on branch `major-project-shield`. A local FastAPI service on 127.0.0.1 is now allowed (exception to 2.1). See `CLAUDE.md` and `docs/PROGRESS.md` | Owner + AI | Extends this project under the same official title; those files hold the current status |
| — | Use TailwindCSS 4 (not v3) | Owner | Leverage modern CSS features (oklch, `@layer`, native nesting) |
| — | Use Radix UI + shadcn/ui | Owner | Accessible primitives without reinventing components |
| — | Framer Motion for animations | Owner | Fine-grained animation control for pipeline stages |
| — | Vitest over Jest | Owner | Faster, native ESM support, simpler config with Vite-style setup |
| — | js-sha3 over native SHA3 | Owner | Web Crypto API does not expose SHA3/HMAC-SHA3 natively |
