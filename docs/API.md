# SHIELD local service: API

**Status:** 1 January 2027, service version 0.11.0. 26 operations. A test compares the list below with the running code.

The address is `http://127.0.0.1:8000`. Only this computer can reach it, and only pages from `localhost:3000` may call it from a browser. With the service running, the same list with every field is at `http://127.0.0.1:8000/openapi.json`.

## Who may call what

- **Issuer** operations need the header `Authorization: Bearer <token>` from `POST /issuer/session`. The sign-in lasts 30 minutes. Five failed tries lock it for one minute.
- **Open** operations need no sign-in. Any program on this computer can use them, under any verifier name.

## Operations

### Service and policy

| Operation | Access | What it does |
|---|---|---|
| `GET /health` | Open | `ok` if the register can be read and is up to date, otherwise status 503 |
| `GET /policy` | Open | The rules in use and what Z3 found at start-up. They cannot be changed here |

### Issuer

| Operation | Access | What it does |
|---|---|---|
| `POST /issuer/session` | Open | Sign in with `password`. Returns a token and when it ends |
| `DELETE /issuer/session` | Issuer | Sign out |
| `POST /students` | Issuer | Register a student: `reference`, `display_name` |
| `GET /students` | Issuer | List students. Options: `reference`, `limit` (up to 200), `offset` |
| `GET /students/{student_id}` | Issuer | One student |
| `PUT /students/{student_id}/reference` | Issuer | Correct a reference |
| `POST /students/{student_id}/keys` | Issuer | Register the wallet's public key: `algorithm`, `public_key` |
| `GET /students/{student_id}/keys` | Issuer | List a student's keys |
| `GET /students/{student_id}/face` | Issuer | Whether a face is enrolled |
| `PUT /students/{student_id}/face` | Issuer | Enrol a face: `consent` must be `true`, and `photo` |
| `DELETE /students/{student_id}/face` | Issuer | Remove the face template |
| `POST /students/{student_id}/credentials` | Issuer | Sign a credential: `key_id`, `expires_at` (at most five years ahead) |
| `GET /students/{student_id}/credentials` | Issuer | List a student's credentials |
| `GET /credentials/{credential_id}/document` | Issuer | The signed credential, to hand to the wallet |
| `POST /credentials/{credential_id}/revocation` | Issuer | Revoke for good. `reason`: `key_compromised`, `left_university`, `issued_in_error` or `replaced` |
| `GET /audit-events` | Issuer | The audit log |
| `GET /audit-events/check` | Issuer | Whether the log's links are intact |

### Verifier

| Operation | Access | What it does |
|---|---|---|
| `GET /credentials/{credential_id}/status` | Open | `active`, `expired` or `revoked`. No student details |
| `POST /credentials/check` | Open | Check the issuer's signature and the register. Says nothing about who holds the credential |
| `POST /verification-sessions` | Open | Start a session: `verifier_id`. Lasts 10 minutes |
| `GET /verification-sessions/{session_id}` | Open | The session and its decision, if there is one |
| `POST /verification-sessions/{session_id}/challenges` | Open | A fresh request for the wallet. Lasts 60 seconds and cancels the one before |
| `POST /verification-sessions/{session_id}/advice` | Open | Which optional check to do next. Never changes a decision |
| `POST /verification-sessions/{session_id}/decision` | Open | Use up the request, run every check and decide |

## Deciding

The body of `/decision` is what was presented, never a result. A field the service does not know is refused.

```json
{
  "credential": { "payload": "<exact signed text>", "signature": "<base64>" },
  "holder_proof": { "challenge_id": "chl_...", "signature": "<base64>" },
  "face_photo": "<JPEG or PNG, base64, optional>",
  "staff_card": "matches"
}
```

`holder_proof` is left out when the holder did not reply; the result is then `REVIEW` at best. `staff_card` is optional: `matches` or `differs`.

The reply, shortened:

```json
{
  "result": "GRANT",
  "reason": "all_checks_passed",
  "policy_version": "records_desk-3.6b4d114d",
  "checks": { "issuer_signature": "passed", "holder_proof": "passed", "face_match": "missing" },
  "face_result": null
}
```

Each check is `passed`, `failed`, `missing` or `not_reached`. The reasons are listed in [CREDENTIAL_FORMAT.md](CREDENTIAL_FORMAT.md), and the rules in [POLICY.md](POLICY.md).

## Errors

Every error has the same shape. A rejected value is never repeated in it, because it might be a password or a private key.

```json
{ "error": { "code": "session_expired", "message": "This session has expired. Start a new one.", "fields": [] } }
```

| Status | Codes |
|---|---|
| 401 | `issuer_sign_in_required`, `wrong_password` |
| 403 | `origin_not_allowed`: a page from another address |
| 404 | `student_not_found`, `credential_not_found`, `verification_session_not_found`, `challenge_not_found`, `face_template_not_found`, `public_key_not_found`, `route_not_found` |
| 405 | `method_not_allowed` |
| 409 | `duplicate_reference`, `duplicate_public_key`, `active_credential_exists`, `already_revoked`, `key_compromised`, `credential_not_signed`, `session_decided`, `session_expired`, `challenge_expired`, `challenge_already_used` |
| 411 | `length_required` |
| 413 | `request_too_large`, above 512 KB |
| 422 | `invalid_request` with the fields, `invalid_expiry`, and for a photo: `picture_unreadable`, `no_face`, `several_faces`, `face_too_small`, `too_flat`, `too_blurred` |
| 429 | `too_many_attempts` |
| 500 | `internal_error` |
| 503 | `issuer_key_missing`, `trusted_issuer_missing`, `issuer_not_configured`, `model_unavailable`, `face_key_unusable`, `database_unavailable` |

## Try it

```bash
curl -s http://127.0.0.1:8000/health
curl -s -X POST http://127.0.0.1:8000/verification-sessions \
  -H 'Content-Type: application/json' -d '{"verifier_id": "records-desk"}'
```

A full decision needs a wallet to sign the request, so use the screens, or read `test/browser/workflow.mjs` and `research/experiments/live.py`.
