# 🏗️ Architecture Document — GSP Security Platform

> **Version**: 1.1  
> **Last Updated**: 2026-09-22  
> **Stack**: Next.js 16 · React 19 · TypeScript 5 · TailwindCSS 4

---

## 1. System Overview

The GSP Security Platform is a **fully client-side, single-page application** built on Next.js 16 (App Router). All cryptographic operations execute in the browser using the Web Crypto API and the `js-sha3` library. No identity data is transmitted over a network.

```
┌────────────────────────────────────────────────────────────────┐
│                    GSP Security Platform                        │
│                      (Next.js 16 App)                           │
├────────────────────────────────────────────────────────────────┤
│  Presentation Layer  │  app/page.tsx (tab routing + state)      │
│                      │  app/layout.tsx (fonts, analytics)       │
├──────────────────────┼─────────────────────────────────────────┤
│  Component Layer     │  components/gsp/*  (feature components)  │
│                      │  components/ui/*   (shadcn/ui primitives) │
├──────────────────────┼─────────────────────────────────────────┤
│  Domain / Logic      │  lib/crypto.ts     (SHA-256, HMAC, CRC)  │
│                      │  lib/identity.ts   (7-layer derivation)  │
│                      │  lib/pipeline.ts   (stage orchestrator)  │
│                      │  lib/pqc.ts        (ML-DSA-65, ML-KEM-768)│
│                      │  lib/utils.ts      (shared helpers)      │
├──────────────────────┼─────────────────────────────────────────┤
│  Browser APIs        │  Web Crypto API · MediaDevices API       │
│                      │  Canvas API · window.__GSP_AUDIT__       │
└────────────────────────────────────────────────────────────────┘
```

---

## 2. Directory Structure

```
Algorithms/
├── app/
│   ├── globals.css          # Tailwind base styles, CSS variables, dark theme tokens
│   ├── layout.tsx           # Root layout: Geist fonts, metadata
│   └── page.tsx             # Main page: global state (gspData), tab router
│
├── components/
│   ├── gsp/                 # Feature-level GSP components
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
│   ├── ui/                  # shadcn/ui Radix-based primitives
│   └── theme-provider.tsx   # next-themes provider
│
├── lib/
│   ├── crypto.ts            # sha256Hex, hmacSha3Hex, crc32Hex, generateCIVHex
│   ├── identity.ts          # generateIdentity (7-layer), crc16Hex, base32Encode
│   ├── pipeline.ts          # runPipelineSteps, STAGES constant
│   ├── pqc.ts               # ML-DSA-65 sign/verify, ML-KEM-768 encap/decap
│   └── utils.ts             # cn() helper (clsx + tailwind-merge)
│
├── hooks/
│   └── use-toast.ts         # Toast notification hook
│
├── test/
│   ├── crypto.test.ts
│   ├── identity.test.ts
│   ├── pipeline.test.ts
│   ├── id-card.test.ts
│   ├── pqc.test.ts          # ML-DSA + ML-KEM round-trips, NIST vectors
│   └── e2e.test.ts
│
├── public/                  # Static assets
├── styles/                  # Additional global styles
├── components.json          # shadcn/ui config
├── next.config.mjs
├── postcss.config.mjs
├── tsconfig.json
└── package.json
```

---

## 3. Data Flow

### 3.1 Global State (`gspData`)

`app/page.tsx` maintains a single `gspData` object passed down to all tab components:

```typescript
interface GspData {
  inputHash: string;          // HMAC-SHA3-256 of validated input, random page key
  biometricHash: string;      // SHA-256 of captured JPEG frame
  maskedInput: string;        // Masked display value (e.g., "XXXXXXXX56")
  inputType: string;          // "aadhaar" | "pan" | "dob" | "email" | "phone"
  pipelineResult: PipelineResult | null;
  gspId: string;              // Final human-safe GSP ID
  qrData: string;             // JSON-serialized passport metadata for QR
  auditEvents: AuditEvent[];  // Append-only event log
}
```

### 3.2 Pipeline Data Flow

```
InputValidator
    │ inputHash, maskedInput, inputType
    ▼
BiometricCapture
    │ biometricHash
    ▼
EncryptionPipeline (lib/pipeline.ts)
    │ Runs 5 stages sequentially
    │ Stage 1: HMAC-SHA3-256(key, input)   → inputHash
    │ Stage 2: SHA-256(inputHash|bio|ts)  → CIV
    │ Stage 3: HMAC-SHA3-256(key, CIV)    → H1
    │ Stage 4: CRC32(CIV + H1)            → checksum
    │ Stage 5: SHA-256(CIV+H1+checksum)   → gspId
    ▼
IDCard / QRGenerator
    │ gspId, biometricPhoto, qrData
    ▼
AuditTrail (append-only event log)
```

---

## 4. Cryptographic Architecture

### 4.1 Standard Pipeline (5-Stage)

| Stage | Operation | Primitive |
|---|---|---|
| 1 — Input Processing | HMAC of the input with a random page key | HMAC-SHA3-256 (@noble/hashes) |
| 2 — CIV Generation | Hash of `inputHash \| biometricHash \| timestamp` | SHA-256 (Web Crypto) |
| 3 — HMAC-SHA3 | HMAC of CIV with a second random page key | HMAC-SHA3-256 (@noble/hashes) |
| 4 — CRC Checksum | Checksum of CIV + H1 | CRC32 (custom) |
| 5 — GSP ID Output | Hash of all stage outputs | SHA-256 (Web Crypto) |

### 4.2 7-Layer Sovereign Identity Mode

| Layer | Operation | Primitive |
|---|---|---|
| 1 | Aadhaar proof verification | External/simulated |
| 2 | Biometric binding | SHA3-512(embedding \| deviceSalt \| issuerSalt) |
| 3 | CIV generation | SHA3-512(proof \| dob \| gender \| bioHash \| salt) |
| 4 | Sovereign root key | HMAC-SHA3(key=nationalRootKey, msg=CIV) → H1 |
| 5 | Time-evolving salt | SHA3-256(masterTimeSalt \| epochYear) → timeSalt; HMAC-SHA3(key=timeSalt, msg=H1) → H2 |
| 6 | Namespace binding | SHA3-256(H2 \| role \| region) → H3 |
| 7 | Human-safe ID | Base32-Crockford(H3[0:5]) + CRC16 → `{ROLE}-{REGION}-{base32}-{crc16}` |

**Example**: `GSP-GEN-A3M9KQ2R-1F4C`

### 4.3 Key Libraries

| Library | Usage |
|---|---|
| `Web Crypto API` | SHA-256, SubtleCrypto |
| `js-sha3` | SHA3-256, SHA3-512 |
| `@noble/hashes` | HMAC-SHA3 |
| `@noble/post-quantum` | ML-KEM-768 (FIPS 203), ML-DSA-65 (FIPS 204) |
| `qrcode.react` | QR code rendering (level H error correction) |
| `jspdf` | PDF export for mentor report |

---

## 4a. Post-Quantum Cryptography Architecture

The PQC Layer (`lib/pqc.ts` + `components/gsp/pqc-layer.tsx`) adds quantum-safe operations alongside the existing pipeline without modifying any existing code.

### ML-DSA-65 (Digital Signatures · FIPS 204)

```
Authority keypair:  ml_dsa65.keygen() → { publicKey: 1952B, secretKey: 4032B }

Sign GSP ID:        ml_dsa65.sign(msgBytes, secretKey)  → signature: 3309 bytes

Verify (any party): ml_dsa65.verify(signature, msgBytes, publicKey) → boolean

Security basis:     Module Learning With Errors (MLWE)
Quantum safety:     Shor's algorithm has no effect on MLWE
NIST level:         3 (≈128-bit post-quantum security)
```

### ML-KEM-768 (Key Encapsulation · FIPS 203)

```
Verifier keypair:   ml_kem768.keygen() → { publicKey: 1184B, secretKey: 2400B }

Sender encap:       ml_kem768.encapsulate(publicKey)
                    → { cipherText: 1088B, sharedSecret: 32B }

Recipient decap:    ml_kem768.decapsulate(cipherText, secretKey)
                    → sharedSecret: 32B (identical to sender's)

Both sides derive AES-256-GCM key from sharedSecret → encrypt passport payload

Security basis:     Module Learning With Errors (MLWE)
Quantum safety:     "Harvest now, decrypt later" attacks defeated
NIST level:         3 (≈128-bit post-quantum security)
```

### Classical vs PQC Comparison

| Operation | Classical | Post-Quantum | Quantum Safe? |
|---|---|---|---|
| Digital signature | ECDSA P-256 (64B sig) | ML-DSA-65 (3309B sig) | ✅ |
| Key exchange | ECDH P-256 (65B ct) | ML-KEM-768 (1088B ct) | ✅ |
| Hashing (existing) | SHA-256, SHA3-512 | Unchanged (Grover halves security only) | ✅ |

### Library: `@noble/post-quantum` v0.7.1
- Pure TypeScript, no WebAssembly, no special browser headers needed
- FIPS 203 + FIPS 204 compliant
- Exports via `@noble/post-quantum/ml-dsa.js` and `@noble/post-quantum/ml-kem.js`
- Sub-path imports require `.js` extension (package exports map uses explicit `.js` specifiers)

---

## 5. Component Architecture

### 5.1 Feature Components (`components/gsp/`)

Each feature component:
1. Receives `gspData` and `setGspData` as props
2. Handles its own local UI state (animations, form state)
3. Appends to `gspData.auditEvents` on significant actions
4. Is independently testable (no cross-component dependencies)

### 5.2 UI Primitives (`components/ui/`)

Built on **Radix UI** + **shadcn/ui** conventions:
- Fully accessible (ARIA, keyboard navigation)
- Themed via CSS variables in `globals.css`
- Components: `Button`, `Card`, `Badge`, `Tabs`, `Dialog`, `Progress`, `Separator`, `Tooltip`, `ScrollArea`

---

## 6. Styling Architecture

### 6.1 Design Tokens (CSS Variables)

Defined in `app/globals.css`:

```css
:root {
  --background: oklch(…);
  --foreground: oklch(…);
  --primary: oklch(…);      /* Cyan accent */
  --secondary: oklch(…);    /* Purple accent */
  --destructive: oklch(…);
  --muted: oklch(…);
  --border: oklch(…);
  --radius: 0.5rem;
}
```

### 6.2 Visual Language

- **Dark mode first**: Cyberpunk aesthetic with deep backgrounds
- **Glassmorphism**: `backdrop-filter: blur()` on card overlays
- **Gradients**: Cyan-to-purple (`from-cyan-500 to-purple-600`)
- **Animations**: Framer Motion for pipeline stage transitions, scan overlays, stat counters
- **Typography**: Geist (sans) + Geist Mono (code/hashes)

---

## 7. Testing Architecture

Tests are colocated in the `test/` directory and run with **Vitest**.

| File | Scope |
|---|---|
| `crypto.test.ts` | Unit: `sha256Hex`, `hmacSha3Hex`, `crc32Hex`, `generateCIVHex` |
| `identity.test.ts` | Unit: `generateIdentity`, `crc16Hex`, `base32Encode` |
| `pipeline.test.ts` | Unit: `runPipelineSteps` (simulated + real crypto modes) |
| `id-card.test.ts` | Unit: `formatGspId` output formatting |
| `e2e.test.ts` | Integration: Input → Pipeline → GSP ID end-to-end |

---

## 8. Performance Considerations

- **No server round-trips**: All crypto is client-side; zero latency from network calls
- **Lazy evaluation**: Pipeline stages only run when the user triggers them
- **Canvas API**: Biometric capture uses a hidden `<canvas>` for JPEG frame extraction (no file I/O)
- **Bundle size**: `js-sha3` and `jspdf` are the largest dependencies; imported only in the components that need them

---

## 9. Security Architecture

### 9.1 Threat Model

| Threat | Mitigation |
|---|---|
| Data exfiltration | No server-side calls; all data stays in browser memory |
| Input injection | Input masked before state storage; validated against strict patterns |
| Replay attacks | Timestamps embedded in CIV and HMAC stages |
| Tampering detection | CRC32 checksum + SHA-256 final hash chain |

### 9.2 Known Limitations (Demo Scope)

- Demo salts (`demo_national_root_key`, `master_salt`) are **not cryptographically secure** for production
- Simulated mode generates random values and is clearly labeled `SIM`
- No persistent storage — GSP state is lost on page refresh

---

## 10. Deployment

| Environment | Command | Notes |
|---|---|---|
| Development | `npm run dev` | Hot reload via Next.js dev server |
| Production Build | `npm run build && npm run start` | Static optimization where possible |
| Testing | `npm run test` | Vitest test runner |
| Linting | `npm run lint` | ESLint + TypeScript checks |
