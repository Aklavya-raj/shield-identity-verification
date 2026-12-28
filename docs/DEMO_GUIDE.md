# Demonstrations for Phases 1 to 3

Use made-up details only. Set up the service first (see the README), then start both parts from the project folder:

```bash
npm run backend     # window 1
npm run dev         # window 2, then open http://localhost:3000
```

Demos 1 to 4 use the **Identity Register** tab. Sign in with the issuer password.

## Phase 1: one record through the old app

Show the diagram in [IDENTITY_RECORD_TRACE.md](IDENTITY_RECORD_TRACE.md). To show it live, fill in the Input Validator with 999941057058, generate and "verify" a QR code, open the Audit Trail, then refresh the page. Everything is gone.

## Demo 1: correct a reference

1. In **Student wallet**, choose **Create wallet key**. Register `DEMO-TYP0` with a made-up name, look it up and issue a credential.
2. Note the student ID and credential ID.
3. Enter `DEMO-TYPO` under **Corrected reference** and choose **Correct reference**.
4. Look up `DEMO-TYP0`: no student is found.
5. Look up `DEMO-TYPO`: same student ID, same credential ID, still active.

**Point:** the reference is a label. The random ID is what identifies the record. The signed copy still shows the old reference, so the verifier refuses it until it is replaced (Demo 2, step 1).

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

## Demo 4: signed credentials

1. Choose **Create wallet key** if the wallet is empty. Register a student, look them up and issue a credential.
2. In the wallet, choose **Show to verifier**, then **Check credential**. Every check passes, and the result says the holder is not proven.
3. In the verifier's text box, change one character of the reference and check again. The signature check fails.
4. Choose **Show to verifier** again to restore it, then revoke the credential as the issuer. Check once more: it is refused as revoked, although its signature is still valid.

**Point:** a signature shows who made the credential and that it is unchanged. The register shows whether it still counts. Neither shows who is holding it; that is Phase 4.

Expired and wrongly signed credentials are easier to show with the tests: `npm run test:backend`. The seeded `DEMO-0003` is expired, and its **Copy to verifier** button shows that case on screen.

## Demo 5: two people, two IDs, and an encrypted message

This uses the older tabs and does not need the service.

1. In **Input Validator**, enter `999941057058` and generate the hash. In **Encryption Pipeline**, tick both boxes and run it. Note the GSP ID.
2. Repeat with `234567890124`. The ID is different. Before Phase 3 it was the same for everyone with the same role and region.
3. Open **PQC Layer**, then **ML-KEM-768**. Generate a key pair and choose **Encrypt and Send** in step 4. The verifier reads the message.
4. Tick **Change one bit on the way** and send again. The message is refused.

**Point:** the ID is still only a label. Encryption hides a message but does not show who sent it. See `research/key_establishment/README.md`.

## Automatic checks

`backend/tests/test_demonstrations.py` covers the service's part of demos 1 to 3, including running `seed` again after a correction. `test_signed_credentials.py` covers demo 4. `test/pipeline.test.ts` and `test/key-establishment.test.ts` cover the logic in demo 5. Run it with `npm run test:backend`. Clearing the screen at expiry was checked in a browser and has no automatic test.
