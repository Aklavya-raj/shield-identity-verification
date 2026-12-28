# ✅ Task Tracker — GSP Security Platform

> Living document. Update status as work progresses.  
> Format: `[ ]` todo · `[/]` in progress · `[x]` done

---

## ⚛️ Post-Quantum Cryptography (PQC)

- [x] Install `@noble/post-quantum` (v0.7.1, FIPS 203 + FIPS 204)
- [x] `lib/pqc.ts` — ML-DSA-65 sign / verify helpers
- [x] `lib/pqc.ts` — ML-KEM-768 encapsulate / decapsulate helpers
- [x] `components/gsp/pqc-layer.tsx` — PQC tab component (ML-DSA signature panel)
- [x] `components/gsp/pqc-layer.tsx` — PQC tab component (ML-KEM KEM panel)
- [x] `app/page.tsx` — Add ⚛ PQC Layer tab to navigation
- [x] `test/pqc.test.ts` — 31 tests: sign/verify round-trip, tamper detection, KEM round-trip
- [ ] Add PQC_DSA_SIGN / PQC_KEM_ENCAP events to audit trail color map
- [ ] SPHINCS+ (SLH-DSA, FIPS 205) hash-based signature panel

---

## 🔐 Core Pipeline

- [x] SHA-256 input hashing (`lib/crypto.ts`)
- [x] CIV generation (SHA-256 of `inputHash | biometricHash | timestamp`)
- [x] HMAC-SHA3-256 stage (`lib/crypto.ts`)
- [x] CRC32 checksum stage (`lib/crypto.ts`)
- [x] Final GSP ID output (SHA-256 of all stage outputs)
- [x] Simulated mode (random values, labeled `SIM`)
- [x] Real crypto mode (labeled `REAL`)
- [x] 7-layer sovereign identity mode (`lib/identity.ts`)
- [x] Stage-level provenance metadata (timestamp, mode, source)

---

## 🧬 Biometric Capture

- [x] Live camera feed (MediaDevices API)
- [x] Scan overlay animation
- [x] JPEG frame capture via Canvas API
- [x] SHA-256 hash of captured frame
- [x] Biometric hash propagated to global `gspData`
- [ ] Capture retry / re-scan flow
- [ ] Camera permission error state handling

---

## 📋 Input Validation

- [x] Aadhaar validation (Luhn-like checksum)
- [x] PAN validation (`[A-Z]{5}[0-9]{4}[A-Z]`)
- [x] DOB validation (18+ age check)
- [x] Email validation (RFC 5322 pattern)
- [x] Phone validation (10-digit Indian number)
- [x] Input masking before state storage
- [x] SHA-256 hash on validate action
- [ ] Paste detection and auto-trim for Aadhaar

---

## 🪪 ID Card

- [x] Visual GSP card render (photo, GSP ID, masked Aadhaar, dates)
- [x] Embedded QR code in card
- [x] Print / Download action
- [x] JSON export of card data
- [ ] Card validity period (configurable expiry)
- [ ] Watermark / holographic overlay effect

---

## 📱 QR Code

- [x] H-level error-correction QR generation (`qrcode.react`)
- [x] In-app QR verification (integrity check)
- [x] VERIFIED / TAMPERED status display
- [ ] Physical QR scan via camera (MediaDevices)
- [ ] QR data versioning (v1 schema)

---

## 📊 Security Dashboard

- [x] Total operations counter
- [x] Success rate stat
- [x] Entropy level display (220–260 bits)
- [x] Active sessions count
- [x] System component status grid (Crypto Engine, Biometric, QR, Audit)
- [ ] Live chart (Recharts) for operation history over time
- [ ] Entropy trend graph

---

## 🗂️ Audit Trail

- [x] Event log for INPUT_VALIDATION, BIOMETRIC_CAPTURE, ENCRYPTION_STAGE, QR_GENERATION
- [x] Color-coded event timeline UI
- [x] `window.__GSP_AUDIT__` sync
- [x] Stats: total / success / unique event types
- [ ] CSV export of audit log
- [ ] Filter by event type
- [ ] Search by timestamp

---

## 📄 Mentor Report

- [x] 7-item pipeline checklist
- [x] PDF export (jsPDF)
- [x] JSON export
- [ ] Auto-fill checklist from current `gspData` state
- [ ] Email export option

---

## 🧪 Testing

- [x] `test/crypto.test.ts` — SHA-256, HMAC-SHA3, CRC32, CIV
- [x] `test/identity.test.ts` — 7-layer identity, CRC16, Base32
- [x] `test/pipeline.test.ts` — pipeline orchestration (SIM + REAL)
- [x] `test/id-card.test.ts` — `formatGspId` output
- [x] `test/e2e.test.ts` — end-to-end integration
- [ ] Test coverage report (Vitest coverage)
- [ ] CI pipeline integration (GitHub Actions)

---

## 📝 Documentation

- [x] `Readme.md` — platform overview and usage
- [x] `prd.md` — product requirements
- [x] `architecture.md` — system architecture
- [x] `rules.md` — engineering rules
- [x] `design.md` — design system
- [x] `task.md` — this file
- [x] `memory.md` — project memory / context
- [ ] JSDoc on all `lib/` exports
- [ ] Component storybook / visual documentation

---

## 🐛 Known Issues / Bugs

| # | Description | Priority | Status |
|---|---|---|---|
| 1 | Camera permission error has no user-visible message | Medium | Open |
| 2 | Pipeline animation sometimes skips stage 3 on slow devices | High | Open |
| 3 | QR verification always returns VERIFIED (not real verify logic) | Medium | Open |
| 4 | Mentor PDF export font rendering differs across OS | Low | Open |

---

## 🚀 Future Enhancements

- [ ] Physical QR camera scanning
- [ ] CSV export for audit trail
- [ ] Recharts-based entropy trend graph
- [ ] Configurable ID card expiry period
- [ ] Holographic card overlay effect
- [ ] Wallet-compatible credential export (W3C Verifiable Credentials format)
- [ ] Passkey / WebAuthn integration as an alternative biometric binding
