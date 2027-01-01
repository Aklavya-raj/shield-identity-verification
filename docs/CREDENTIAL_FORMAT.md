# SHIELD credential format

**Status:** 29 December 2026, formats `SHIELD-credential-1` and `SHIELD-holder-proof-1`. The code is `credential_format.py`, `credential_checks.py` and `holder_proof.py` in `backend/services/`, and `lib/shield/holder-proof.ts` in the wallet.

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

Passing all of these shows that the credential is good, not who is showing it. That needs the holder proof below.

After a reference is corrected, the credential is still active in the register, but its signed copy shows the old reference and is refused. Revoke it as replaced and issue a new one.

## Holder proof

1. The verifier starts a session, which lasts 10 minutes, and asks for a challenge, which lasts 60 seconds. A newer challenge cancels the older one.
2. The wallet shows who is asking and why. If the holder approves, it signs one text with the holder's private key and the ML-DSA-65 context `SHIELD holder proof 1`.
3. The wallet sends only the challenge ID and the signature. The service rebuilds the text from its own records and checks the signature with the registered key.

| Signed field | Ties the reply to |
|---|---|
| `session_id`, `challenge_id`, `nonce` | This request and no other |
| `verifier_id`, `purpose` | Who asked, and why |
| `credential_id`, `credential_sha256` | This exact credential |
| `format` | This kind of message |

The text follows the same JSON rules as the credential. Using up the challenge, checking and deciding happen in one database transaction, so of several simultaneous replies at most one is decided.

| Reply | Result |
|---|---|
| Good proof | `GRANT`, `all_checks_passed` |
| Signed with another key, or for another request | `DENY`, `holder_proof_invalid`. The session is over |
| None, or the holder refused | `REVIEW`, `holder_proof_missing` |
| Repeated | Refused, `challenge_already_used`. The first decision stands, and the attempt is logged |
| Late | Refused, `challenge_expired`. The verifier can ask again |

The policy makes the decision; see `POLICY.md`. The audit log keeps codes and random identifiers only: no nonce, signature, name or reference.

## Keys

| Key | Where it is |
|---|---|
| Issuer, private | `backend/.data/issuer/signing-key.json`, encrypted with AES-256-GCM under the issuer password (scrypt). In memory only while the issuer is signed in |
| Issuer, public | `backend/.data/verifier/trusted-issuer.pem`, installed by `set-issuer-password`. A key inside a credential is never trusted |
| Holder, private | The wallet, in page memory only. Never sent to the service |
| Holder, public | The register, and inside the signed credential |

Git ignores `backend/.data/`.

## Assumptions and limits

- The proof shows that someone can use the wallet's key now. It does not show that this person is the student: a borrowed, unlocked wallet gets a `GRANT`. The optional face check can catch this, but only if the verifier uses it, and a photo of the student would pass it.
- The wallet cannot check who is really asking. A false desk could pass a real desk's request on to the holder and return the reply (a relay attack). The wallet shows the verifier's name so that the holder can refuse.
- Verifiers do not sign in. Any program on this computer can start a session under any verifier name.
- The verifier trusts the installed public key file. Someone who can replace that file, or edit the service, can make it accept their own credentials.
- All roles run on one Mac. The keys are separate, but the hardware is not, and a software key is weaker than one held in security hardware.
- Python and JavaScript cannot reliably erase a key from memory.
- If the issuer password is forgotten, the signing key cannot be recovered. A new key means issuing every credential again.
- Refreshing the page empties the wallet.
- A signed credential is about 7.3 KB, too large for one QR code (at most 2,953 bytes), so it is split over several. See *QR codes* below.

## QR codes

Each code holds `SHIELD1|transfer|number|total|length|digest|data`.

| Part | Rule |
|---|---|
| transfer | 16 random hex digits, new each time the codes are shown. Codes of two transfers are never joined |
| number, total | 1 to total, at most 30 |
| length | Characters in the whole text. It must agree with the total and with the length of each part |
| digest | First 32 hex digits of the SHA-256 of the whole text |
| data | 600 printable ASCII characters, fewer in the last code |

| Reader sees | Result |
|---|---|
| Codes in any order, or the same code again | Accepted; repeats are ignored |
| Another QR code, wrong numbers or lengths, or another transfer | That code is ignored and the scan goes on |
| Two versions of one code, or a digest that does not match | The scan is given up |
| No new code for 30 seconds | The scan is given up |

**The digest only finds reading mistakes.** Anyone can make or copy these codes. A complete scan only fills in the verifier's box. The service then checks the signature and register, and the holder must still sign a fresh request.
