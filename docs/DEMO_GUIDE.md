# Demonstrations for Phases 1 and 2

Use made-up details only. Set up the service first (see the README), then start both parts from the project folder:

```bash
npm run backend     # window 1
npm run dev         # window 2, then open http://localhost:3000
```

Demos 1 to 3 use the **Identity Register** tab. Sign in with the issuer password.

## Phase 1: one record through the old app

Show the diagram in [IDENTITY_RECORD_TRACE.md](IDENTITY_RECORD_TRACE.md). To show it live, fill in the Input Validator with 999941057058, generate and "verify" a QR code, open the Audit Trail, then refresh the page. Everything is gone.

## Demo 1: correct a reference

1. Register `DEMO-TYP0` with a made-up name. Look it up and issue a credential.
2. Note the student ID and credential ID.
3. Enter `DEMO-TYPO` under **Corrected reference** and choose **Correct reference**.
4. Look up `DEMO-TYP0`: no student is found.
5. Look up `DEMO-TYPO`: same student ID, same credential ID, still active.

**Point:** the reference is a label. The random ID is what identifies the record.

## Demo 2: replace a credential and restart

1. Revoke the credential with the reason **Replaced**, then issue a new one. Copy both credential IDs.
2. Press Control-C in window 1, then run `npm run backend` again.
3. In **Verifier view**, check both IDs.

**Point:** the original is still revoked and the replacement is active, so history survives a restart. The restart also ends the issuer's sign-in.

## Demo 3: issuer and verifier views

1. Restart the service with a one-minute sign-in:
   ```bash
   npm run backend -- --sign-in-minutes 1
   ```
2. Sign in and open the student. The issuer sees the name, reference, versions, dates and reason.
3. Check the same credential in **Verifier view**. The reply is only the ID, status and time checked.
4. Wait for the minute to end without touching anything. The issuer's records disappear, and the verifier can still check.

**Point:** each role sees only what it needs. The normal sign-in is 30 minutes; the option can shorten it but not extend it.

## Automatic checks

`backend/tests/test_demonstrations.py` covers the service's part of all three demos, including running `seed` again after a correction. Run it with `npm run test:backend`. Clearing the screen at expiry was checked in a browser and has no automatic test.
