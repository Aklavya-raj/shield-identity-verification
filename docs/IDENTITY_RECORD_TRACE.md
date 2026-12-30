# Tracing one identity record

This follows one made-up person through the existing app to show where the minor project ends and why SHIELD needs a local register.

![An identity record lives only in page memory in the minor project; SHIELD adds a local service and a saved register](diagrams/identity-record-trace.svg)

**Method.** On 28 December 2026 the built app was run in headless Chrome with the name "Esha Invented", the demo number 999941057058, role GSP and region DEL. The camera was Chrome's test pattern, not a real face. The values below were read from the screen and the exported files. The PQC row comes from reading the code.

**Changed since:** D1, D2, D16 and D17 below were fixed on 29 December 2026. This page keeps the result of the original run.

## What each part receives and checks

| Part | Receives | What its label says | What is really checked |
|---|---|---|---|
| Input form | Full number, name, role, region | "Verified ✓" | Twelve digits, first digit and checksum. Not whose number it is |
| Camera | One photo | "Confidence 98.5%", "Encrypted: Yes" | Nothing. Both were fixed text, removed in Phase 6; the photo file is hashed |
| Encryption pipeline | Input hash, photo hash, role, region | "Final encrypted passport" | Nothing. By default all five values are random characters |
| ID card | Name, role, region, dates, photo, masked number, GSP ID | None | Nothing |
| QR tab | Input hash and type | "VERIFIED", "Integrity Check PASSED" | Nothing. It waits 1.5 s and always passes |
| Dashboard | Form data | "Verified" | Only that form data exists |
| Mentor JSON | Hashes, masked number, name, pipeline values, events | "OK" for each item | Only that a value is present |
| Audit Trail tab | Actions and pipeline values | "QR code generated and verified" | Nothing. It is written when the QR is generated, before any check (D17) |
| PQC tab | GSP ID | "VALID" | A real ML-DSA-65 signature, but by a temporary key made in the same tab |

## What the run showed

- **The record lives only in page memory.** Local storage, session storage, cookies and IndexedDB were all empty. After a refresh, the audit trail and the QR tab had nothing. Only downloaded files remain.
- **The old tabs sent no requests** to the local service.
- **The same GSP ID appears for different people.** With the 7-layer option on, this person got `GSP-DEL-PK0STGAR-D705`, the same ID the audit recorded for two other inputs (D2).
- **The two QR codes are unrelated.** The card's code holds the GSP ID. The QR tab's code holds the input hash. Neither is signed.
- **The full number was not exported,** but its plain SHA-256 was, and that can be guessed (D16).

## Why SHIELD needs a local register

| Question at a records desk | Minor project | SHIELD after Phase 2 |
|---|---|---|
| Is this the same student as last week? | No saved record | Random student ID that never changes |
| Was this credential withdrawn or replaced? | Cannot be known | Status worked out again for each question |
| Can someone else check it? | No, it is in one browser tab | Yes, by credential ID, without seeing the student's details |
| What happened to it? | Lost on refresh | Saved, hash-linked audit log |

**Solved in Phase 3:** the issuer signs each credential, so a changed or made-up one is refused.

**Solved in Phase 4:** the holder proves they have the key, and the fake QR check is gone.

**Not solved yet:** no face is compared (Phase 6).
