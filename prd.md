# 📋 Product Requirements Document — GSP Security Platform

> **Version**: 1.1  
> **Last Updated**: 2026-09-22  
> **Status**: Active Development  
> **Owner**: Engineering Team

---

## 1. Product Overview

### 1.1 Vision
The **Gig Security Passport (GSP)** is a military-grade digital identity framework that demonstrates how sovereign identity can be derived from personal data using multi-layer cryptographic pipelines — without centralised storage or server-side computation.

### 1.2 Problem Statement
Modern gig workers and freelancers lack a portable, tamper-evident digital identity. Existing solutions rely on centralised databases, making them vulnerable to breaches and single points of failure.

### 1.3 Goals
- Provide a self-contained, client-side identity derivation pipeline
- Demonstrate cryptographic rigour using industry-standard primitives (SHA-256, HMAC-SHA3, CRC32)
- Support biometric binding for enhanced identity assurance
- Generate a human-safe, verifiable GSP ID with QR-encoded proof
- Serve as an educational reference implementation for sovereign identity systems
- **Demonstrate post-quantum cryptography** using NIST-standardized ML-DSA and ML-KEM algorithms

---

## 2. Target Users

| Persona | Description | Primary Need |
|---|---|---|
| **Developer/Student** | Learning cryptographic identity concepts | Understand the pipeline, inspect stage outputs |
| **Security Researcher** | Evaluating identity frameworks | Audit cryptographic choices, export proofs |
| **Demo Reviewer** | Evaluating the platform for adoption | Walk through the full flow end-to-end |
| **Mentor/Evaluator** | Assessing pipeline completeness | Export mentor checklist as PDF/JSON |

---

## 3. Functional Requirements

### 3.1 Input Validation
- **FR-001**: System MUST validate Aadhaar numbers using a Luhn-like checksum algorithm
- **FR-002**: System MUST validate PAN cards using the standard alphanumeric format (`[A-Z]{5}[0-9]{4}[A-Z]`)
- **FR-003**: System MUST validate Date of Birth and enforce an 18+ age requirement
- **FR-004**: System MUST validate email addresses via RFC 5322 pattern matching
- **FR-005**: System MUST validate Indian phone numbers (10-digit, valid operator prefixes)
- **FR-006**: System MUST mask sensitive input values before storing in state (e.g., `XXXXXXXX56`)
- **FR-007**: System MUST compute SHA-256 of validated inputs using the Web Crypto API

### 3.2 Biometric Capture
- **FR-010**: System MUST request camera access via the browser MediaDevices API
- **FR-011**: System MUST render a live camera feed with a scan overlay animation
- **FR-012**: System MUST capture a JPEG frame and compute its SHA-256 hash client-side
- **FR-013**: Biometric images MUST never be transmitted over a network
- **FR-014**: The biometric hash MUST be propagated to the global GSP state for downstream stages

### 3.3 Encryption Pipeline
- **FR-020**: System MUST implement a 5-stage pipeline: Input Processing → CIV Generation → HMAC-SHA3 → CRC Checksum → GSP ID Output
- **FR-021**: System MUST support two modes: **Simulated** (random values, clearly labeled `SIM`) and **Real** (cryptographically correct, labeled `REAL`)
- **FR-022**: System MUST animate stage transitions sequentially (not in parallel)
- **FR-023**: Each stage MUST record a timestamp and provenance metadata
- **FR-024**: System MUST support the **7-layer Sovereign Identity Mode** as an optional toggle
- **FR-025**: Users MUST be able to copy, trace, and view provenance per pipeline stage

### 3.4 ID Card Generation
- **FR-030**: System MUST render a visual GSP ID card with: photo, GSP ID, Aadhaar-masked number, validity dates, and embedded QR code
- **FR-031**: System MUST support Print/Download of the ID card
- **FR-032**: System MUST support JSON export of card data

### 3.5 QR Code Generation & Verification
- **FR-040**: System MUST generate an H-level error-correction QR code from passport metadata
- **FR-041**: System MUST support in-app QR verification with an integrity check
- **FR-042**: Verification MUST return a `VERIFIED` or `TAMPERED` status with a timestamp

### 3.6 Security Audit Trail
- **FR-050**: System MUST log all significant events: `INPUT_VALIDATION`, `BIOMETRIC_CAPTURE`, `ENCRYPTION_STAGE`, `QR_GENERATION`
- **FR-051**: Audit events MUST include: event type, timestamp, status, and a short description
- **FR-052**: Audit trail MUST be accessible via `window.__GSP_AUDIT__` for debugging
- **FR-053**: UI MUST display events in a color-coded, reverse-chronological timeline

### 3.7 Security Dashboard
- **FR-060**: Dashboard MUST show live stats: total operations, success rate, entropy level (220–260 bits), active sessions
- **FR-061**: Dashboard MUST show system component status (Crypto Engine, Biometric Scanner, QR Module, Audit Logger)

### 3.8 Mentor Report
- **FR-070**: System MUST provide a 7-item pipeline completeness checklist
- **FR-071**: Report MUST be exportable as PDF (via jsPDF) and JSON

### 3.9 Post-Quantum Cryptography (PQC) Layer
- **FR-080**: System MUST provide a dedicated **PQC Layer** tab demonstrating NIST post-quantum standards
- **FR-081**: System MUST implement **ML-DSA-65** (FIPS 204) digital signature: keypair generation, signing, and signature verification of the GSP ID
- **FR-082**: The ML-DSA-65 panel MUST allow users to simulate a tampered message and observe that verification fails (`INVALID ✗`)
- **FR-083**: System MUST implement **ML-KEM-768** (FIPS 203) key encapsulation: keypair generation, encapsulation, and decapsulation round-trip
- **FR-084**: The KEM panel MUST display the recovered shared secret and confirm it matches the encapsulated secret (`MATCH ✓`)
- **FR-085**: Both panels MUST display algorithm metadata: algorithm name, NIST standard (FIPS 203/204), NIST security level, key sizes in bytes
- **FR-086**: Both panels MUST include an expandable educational explainer describing how the algorithm works and why it is quantum-safe
- **FR-087**: PQC operations MUST emit audit log events (`PQC_DSA_KEYGEN`, `PQC_DSA_SIGN`, `PQC_DSA_VERIFY`, `PQC_KEM_KEYGEN`, `PQC_KEM_ENCAP`, `PQC_KEM_DECAP`)
- **FR-088**: The tab MUST include a comparison table showing classical algorithms vs PQC equivalents (sig/ciphertext sizes, quantum safety)

---

## 4. Non-Functional Requirements

### 4.1 Security
- **NFR-001**: All cryptographic operations MUST run client-side; no identity data may be sent to a server
- **NFR-002**: The platform MUST clearly distinguish simulated outputs from real cryptographic outputs
- **NFR-003**: Default demo salts MUST be documented as insecure for production use

### 4.2 Performance
- **NFR-010**: Pipeline stage animations MUST complete in ≤ 5 seconds total for the 5-stage flow
- **NFR-011**: SHA-256 computation MUST complete in < 500ms for typical input sizes
- **NFR-012**: QR code generation MUST complete in < 1 second

### 4.3 Compatibility
- **NFR-020**: Must support Chromium-based browsers (Chrome ≥ 90, Edge ≥ 90)
- **NFR-021**: Must support Firefox ≥ 88 and Safari ≥ 14
- **NFR-022**: Camera access requires HTTPS or localhost

### 4.4 Accessibility
- **NFR-030**: All interactive elements MUST have accessible labels (ARIA)
- **NFR-031**: Color coding MUST not be the sole means of conveying status (text labels required)

---

## 5. Out of Scope

- Server-side storage of identity data
- Real Aadhaar API integration (UIDAI)
- Mobile native application (iOS/Android)
- Multi-user/multi-session support
- Real biometric verification (liveness detection, facial recognition ML)
- Blockchain anchoring of GSP IDs

---

## 6. Success Metrics

| Metric | Target |
|---|---|
| End-to-end pipeline completion rate | > 95% of demo sessions |
| SHA-256 computation latency | < 500ms (p95) |
| Mentor checklist export success | 100% |
| Zero server-side data transmission | Verified via network inspector |

---

## 7. Open Questions

- [ ] Should the 7-layer mode expose individual layer intermediates in the Stage Inspector?
- [ ] Should QR verification support scanning a physical QR via the camera?
- [ ] Should the Audit Trail support CSV export in addition to JSON?
- [ ] What entropy calculation methodology should be documented for the 220–260 bit range?
