# SHIELD credential format

**Status:** 28 December 2026, format `SHIELD-credential-1`. The code is `backend/services/credential_format.py` and `credential_checks.py`.

A credential is one text and one signature:

```json
{ "payload": "<the exact signed text>", "signature": "<base64, 3,309 bytes decoded>" }
```

## Signed fields

| Field | Meaning |
|---|---|
| `format` | Always `SHIELD-credential-1` |
| `credential_id` | Random ID in the register |
| `version` | Counts up for each student |
| `reference` | Made-up reference such as `DEMO-0001`. A label, not proof |
| `holder_public_key` | The wallet's ML-DSA-65 public key, base64 |
| `issuer_id` | `iss_` and part of the SHA-256 of the issuer's public key |
| `issued_at`, `expires_at` | UTC, whole seconds, such as `2027-01-04T09:30:00Z` |

The student's name is left out, because a verifier does not need it.

## One exact text

The payload is JSON with sorted keys, no spaces and ASCII only. The checker reads it, writes it again and refuses it if a single character differs. This rules out repeated fields, extra fields and other spellings of the same data.

The issuer signs the payload's bytes with ML-DSA-65 and the context `SHIELD credential 1`. The context stops a signature made for another purpose from being accepted here.

## How the verifier decides

Checks run in this order and stop at the first failure.

| Check | Reason when it fails |
|---|---|
| Written in the exact form | `credential_malformed` |
| Names the trusted issuer | `issuer_not_trusted` |
| Issuer's signature is valid | `signature_invalid` |
| Matches the register | `credential_unknown` or `register_mismatch` |
| Not revoked | `credential_revoked` |
| Not expired | `credential_expired` |
| Reference is up to date | `reference_out_of_date` |

A credential that passes everything gives `REVIEW` with the reason `holder_proof_not_available`. It never gives `GRANT`, because anyone could be showing a copy.

After a reference is corrected, the credential is still active in the register, but its signed copy shows the old reference and is refused. Revoke it as replaced and issue a new one.

## Keys

| Key | Where it is |
|---|---|
| Issuer, private | `backend/.data/issuer/signing-key.json`, encrypted with AES-256-GCM under the issuer password (scrypt). In memory only while the issuer is signed in |
| Issuer, public | `backend/.data/verifier/trusted-issuer.pem`, installed by `set-issuer-password`. A key inside a credential is never trusted |
| Holder, private | The wallet, in page memory only. Never sent to the service |
| Holder, public | The register, and inside the signed credential |

Git ignores `backend/.data/`.

## Assumptions and limits

- The verifier trusts the installed public key file. Someone who can replace that file, or edit the service, can make it accept their own credentials.
- All roles run on one Mac. The keys are separate, but the hardware is not, and a software key is weaker than one held in security hardware.
- Python and JavaScript cannot reliably erase a key from memory.
- If the issuer password is forgotten, the signing key cannot be recovered. A new key means issuing every credential again.
- Refreshing the page empties the wallet.
- A signed credential is about 7.3 KB, too large for one QR code (at most 2,953 bytes). Phase 11 has to handle this.
