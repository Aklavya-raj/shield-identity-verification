# Demonstrations

## A ten-minute demonstration

**Before the audience arrives**

- [ ] Build once: `npm run build`. Start `npm run backend` and `npm run start`. **Overview** says **Ready** and **11 of 11**.
- [ ] Sign in on **Issuer** shortly before you start, because the sign-in lasts 30 minutes.
- [ ] Turn Wi-Fi off. Everything must still work.
- [ ] Try the camera in this room's light. Keep `npm run test:browser` results or a recording as a fallback, and say so if you use it.
- [ ] Do not refresh the page during the demonstration. It empties the wallet.

| Minutes | Show | Say |
|---|---|---|
| 0 to 1 | **Overview** | "A screenshot of an identity card looks the same as the card. We ask the person to prove that they hold the key." |
| 1 to 3 | **Wallet:** create a key. **Issuer:** register `DEMO-LIVE`, issue a credential | "The university signs the credential with a post-quantum signature." |
| 3 to 5 | **Wallet:** show as QR codes. **Verifier:** scan, then **Ask holder for proof**. **Wallet:** approve. Result: `GRANT` | "The codes prove nothing yet. The signed reply does." |
| 5 to 6 | **Send the same reply again.** It is refused | "Each request works once." |
| 6 to 7 | Copy the text from the verifier's box. Make a new wallet key and issue to a second student. Paste the first credential, ask for proof, approve. Result: `DENY` | "The copy is a genuine credential in the wrong hands." |
| 7 to 8 | Terminal: `check-policy`, then the same with `--policy backend/policy/faulty_control.policy` | "We left out one rule on purpose, and the solver shows the attack it would allow." |
| 8 to 9 | **Research** | "On simulated sessions, the AI ranking did no better than a hand-written rule. We report that." |
| 9 to 10 | The limits on **Overview** | "A borrowed, unlocked wallet still passes. Real people and a real camera are not measured yet." |

**If the camera fails,** choose **Show to verifier** on **Wallet** and continue.

**Not rehearsed yet by the team.** The steps are tested automatically, but the times are an estimate.

# Each demonstration in detail

Use made-up details only. Set up the service first (see the README), then start both parts from the project folder:

```bash
npm run backend     # window 1
npm run dev         # window 2, then open http://localhost:3000
```

Demos 1 to 4, 6, 8 and 9 use the **Identity Register** tab, which puts every role on one page. Sign in with the issuer password.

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

**Point:** a signature shows who made the credential and that it is unchanged. The register shows whether it still counts. Neither shows who is holding it; demo 6 does.

Expired and wrongly signed credentials are easier to show with the tests: `npm run test:backend`. The seeded `DEMO-0003` is expired, and its **Copy to verifier** button shows that case on screen.

## Demo 5: two people, two IDs, and an encrypted message

This uses the older tabs, under **Earlier project**, and does not need the service.

1. In **Input Validator**, enter `999941057058` and generate the hash. In **Encryption Pipeline**, tick both boxes and run it. Note the GSP ID.
2. Repeat with `234567890124`. The ID is different. Before Phase 3 it was the same for everyone with the same role and region.
3. Open **PQC Layer**, then **ML-KEM-768**. Generate a key pair and choose **Encrypt and Send** in step 4. The verifier reads the message.
4. Tick **Change one bit on the way** and send again. The message is refused.

**Point:** the ID is still only a label. Encryption hides a message but does not show who sent it. See `research/key_establishment/README.md`.

## Demo 6: a copied credential

1. Create a wallet key, register a student and issue a credential. Choose **Show to verifier**, then **Ask holder for proof**.
2. The wallet shows who is asking. Choose **Approve and sign** within 60 seconds. The decision is `GRANT`, with the policy version that made it.
3. Choose **Send the same reply again**. The repeat is refused.
4. Copy the text in the verifier's box. In the wallet, choose **Make a new key**, then register a second student and issue to them. This wallet is now somebody else's.
5. Paste the first credential back and choose **Check credential**: it is valid. Then choose **Ask holder for proof** and approve. The decision is `DENY`, because this wallet does not have the right key.

**Point:** copying a credential copies the text, not the key.

## Demo 7: a dangerous policy is caught

No service is needed.

1. Run `backend/.venv/bin/python -m backend.manage check-policy`. All 11 rules are proved.
2. Open `backend/policy/faulty_control.policy`. It looks reasonable, but `holder_proof` is missing from the list.
3. Run the same command with `--policy backend/policy/faulty_control.policy`. Z3 shows the exact case: every credential check passed, the holder proof failed, and the result is still a grant.

**Point:** a small mistake in the rules would bring back the copied-credential attack. The solver finds it, and the service refuses to start with such a policy.

## Demo 8: the optional face check

Install the models and the rendered faces first; see `research/face_comparison/README.md`. The pictures are in `research/face_comparison/data/`, one folder per made-up person.

1. Issue a credential to a student and keep it in the wallet. Under **Optional face check**, choose **Use a picture file** and pick `4/27.png`. Tick the agreement box and choose **Enrol face**.
2. Choose **Show to verifier**. Under the optional photo, pick `4/18.png`, the same made-up person. Ask for proof and approve. The decision is `GRANT` and the face matches.
3. Do it again with `5/9.png`, a different person. The decision is `REVIEW`, because the faces differ.
4. Do it again with no photo. The decision is `GRANT`, and the face check shows as missing.

**Point:** the face check can stop a grant, but can never cause one. It cannot tell a person from a photo of them.

## Demo 9: a suggested check

1. Issue a credential, choose **Show to verifier**, then **Ask holder for proof**. The **Suggested optional check** panel opens. It lists what the policy permits and says that a phone code is not available.
2. Set the visit to **Example: usual network and country**. No extra check is suggested.
3. Set it to **Example: new network and new country**. The university card is suggested, with the reason. The policy's result so far is `REVIEW`, because the holder has not replied.
4. Change the order to **Information gain per second**. The face photo comes first, because it is quicker.
5. Set **University card** to **The person matches the card** and approve in the wallet. The decision is `GRANT`.
6. Repeat with **The person does not match**. The decision is `REVIEW`. Repeat with a match but **Decide without a reply**: still `REVIEW`, because no optional check replaces the holder's proof.

**Point:** the advice only orders checks that the policy permits. The policy decides, and the required checks always apply.

## Demo 10: scan a credential, and fail to copy one

Two devices are not needed: save the codes as pictures, or point a phone photo or video of them at the camera.

1. On **Issuer**, sign in and register a student. On **Wallet**, create a key. Back on **Issuer**, open the student and issue the credential.
2. On **Wallet**, choose **Show as QR codes** and film the whole loop with a phone.
3. On **Verifier**, choose **Scan with the camera** and hold the phone's video up to it. The numbers light up as codes are read. At the end it says "Nothing is verified yet".
4. Choose **Ask holder for proof**, then **Approve and sign** on **Wallet**. The decision on **Verifier** is `GRANT`.
5. **Incomplete scan:** on **Wallet**, tick **Demonstration: leave out the last code** and film again. The scan names the missing code, gives up after 30 seconds and passes nothing on.
6. **Copied codes:** on **Wallet**, make a new key, then register and issue to a second student. This wallet is now somebody else's. Scan the first video again and ask for proof. With no reply the decision is `REVIEW`; if this wallet approves, it is `DENY`.
7. **No camera:** refuse the camera permission. The page offers video or picture files, or pasting the text.

**Point:** the codes only carry the credential. A copy carries it just as well, and still cannot pass.

**To time a real camera:** do step 3 about 20 times, then choose **Save the times**. The file holds only times.

## Automatic checks

`npm run test:browser` runs demo 10 and opens every screen, with a video in place of the camera.


`backend/tests/test_demonstrations.py` covers the service's part of demos 1 to 3, including running `seed` again after a correction. `test_signed_credentials.py` covers demo 4. `test/pipeline.test.ts` and `test/key-establishment.test.ts` cover the logic in demo 5. `test_verification.py` covers demo 6, `test_policy.py` demo 7, `test_face.py` demo 8 and `test_advice.py` demo 9. Run it with `npm run test:backend`. Clearing the screen at expiry was checked in a browser and has no automatic test.
