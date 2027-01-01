# SHIELD user manual

For anyone trying the SHIELD prototype: as the university (issuer), the student (wallet) or the records desk (verifier). To install it, see [INSTALL_MACOS.md](INSTALL_MACOS.md).

**Use made-up details only.** This is an academic prototype, not ready for real use. All roles are on one page here, so that one person can show the whole process.

## Screens

| Screen | For |
|---|---|
| Overview | Whether the service is ready, how a check works, and the limits |
| Issuer | Register students, issue and revoke credentials |
| Wallet | The student's key and credential |
| Verifier | Check a credential and the person holding it |
| Policy | The decision rules and what the solver proved |
| Audit log | What happened, without names |
| Research | The main results |
| Identity Register | Issuer, wallet and verifier together on one page |

**Earlier project** holds the minor project's screens. They do not take part in SHIELD's checks.

**Do not refresh the page** during a demonstration. The wallet lives only in the page, so its key and credential would be lost.

## The issuer

1. On **Issuer**, enter the password and choose **Sign in**. You are signed out after 30 minutes.
2. Enter a reference such as `DEMO-AB12` and a made-up name without digits, then choose **Register student**.
3. Ask the student to create a key on **Wallet** (see below).
4. Find the student with **Look up**, choose when the credential ends, and choose **Issue credential**. It goes to the wallet.

| To | Do this |
|---|---|
| Correct a reference | Enter it under **Corrected reference** and choose **Correct reference**. Then revoke the credential as **Replaced** and issue a new one, because the old one still shows the wrong reference |
| Cancel a credential | Choose a reason, then **Revoke**. This cannot be undone. After **key compromised**, the student must choose **Make a new key** before a new credential |
| Enrol a face | With the student's agreement, add a photo and choose **Enrol face**. Only an encrypted template is kept. **Remove face** deletes it |

A student can have one active credential at a time.

## The student

1. On **Wallet**, choose **Create wallet key**.
2. After the issuer has issued the credential, choose **Show as QR codes**. A loop of about 13 codes starts. Or choose **Show to verifier** to skip the scan on this computer.
3. When a request appears, read who is asking and why. Choose **Approve and sign** only if you are at that desk. Otherwise choose **Refuse**. You have 60 seconds.

**Make a new key** replaces the wallet. The old key and credential are lost.

## The records desk

1. On **Verifier**, choose **Scan with the camera** and hold the codes steady in view. The numbers light up as they are read. You can also use **Use a video or pictures**, or paste the credential.
2. Choose **Check credential** to see whether it is genuine and current. **This does not show who is holding it.**
3. Choose **Ask holder for proof**. The student approves on the wallet.
4. If a check is suggested, take a photo or compare the person with their university card, and record what you saw. You may ignore the suggestion.
5. Read the decision.

| Decision | Meaning | What to do |
|---|---|---|
| `GRANT` | Every required check passed, and no optional check failed | Go ahead |
| `DENY` | A required check failed: for example the credential was changed, expired or revoked, or the wallet has the wrong key | Do not release the record. The reason is shown |
| `REVIEW` | The holder did not reply, or an optional check failed | A person decides, with other evidence |

If the student does not reply, choose **Decide without a reply**. The result is `REVIEW` at best.

**When a face does not match, do not accuse anyone.** In our tests, the face check failed to recognise the same person about 4 times in 10, on computer-rendered faces.

## Messages

| Message | Meaning |
|---|---|
| Scan incomplete, so nothing was passed on | A code was missing or damaged. Scan again |
| This request has expired | More than 60 seconds passed. Choose **Ask holder for proof** again |
| Reply refused: this reply was already used | Someone sent the same reply twice. The first decision stands |
| Unavailable, so nothing was decided | The service could not be reached. Nothing was granted |
| Your sign-in expired | Sign in again as the issuer |

## Privacy

- Everything stays on this computer.
- Photos at the desk are compared and not stored.
- The audit log holds codes and random IDs, never names, photos or credentials.
- The wallet's secret key never leaves the page.

What SHIELD cannot protect against is in [LIMITATIONS.md](LIMITATIONS.md).
