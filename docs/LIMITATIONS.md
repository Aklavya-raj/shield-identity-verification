# Known limitations and future scope

**Status:** 1 January 2027. SHIELD is an academic prototype. It is not ready for real use, has had no outside security review, and claims no compliance with any standard.

## Attacks it does not stop

| Attack | What happens | Evidence |
|---|---|---|
| Borrowed, unlocked wallet | `GRANT`, unless an optional check is done and fails | In the final simulation, 99.0% got through at the usual level |
| Relay: a false desk passes a real desk's request to the student | `GRANT` if the student approves | 9.7% got through at the usual level, if the attacker's network and country look unusual. A local attacker would look normal |
| A photo or screen showing the right face | Passes the face check | There is no liveness check |
| A hidden or blurred face, with a borrowed wallet | `GRANT`. An unusable photo counts as no photo, because the check is optional | The reason, such as "No face", appears only beside the result. Staff should then start again with another photo |
| Someone who can edit the service's files, trusted key or policy lists | Can make it accept anything | Assumed not to happen |
| Another program on the same computer | Can start sessions under any verifier name | Verifiers do not sign in |
| Removing the newest audit entries | Not noticed from the log alone | Edits and removals further back are noticed |

## What is not measured

| Not measured | Why | What is used instead |
|---|---|---|
| How long people take to reply, have a photo taken or show a card | Needs people who agree | Our assumptions |
| A real camera reading codes that a person holds | Needs a person | A video in place of the camera: 20 scans, median 4.2 s |
| Face check on real people | Needs written agreement | Computer-rendered faces: 41.3% of same-person pairs not recognised |
| Differences by skin tone, age or gender | The data has no such labels | Nothing. **Unknown** |
| How accurate staff are with a card, and how long a review takes | Needs staff | Our assumptions |
| Real visits to a records desk | No such data | Simulated sessions that follow real website login patterns |
| Other browsers, phones, other computers, screen readers | Not available or not done | Chrome on one M1, with Node.js 22 and 26 |

## Limits of the results

- **Everything about strategies and risk models is simulated.** How often attacks happen is assumed, and attackers copy only 37 real takeovers in the final comparison.
- The Phase 8 test people were used five times, and its fairest comparison was added afterwards. Phase 12 used new people.
- The estimates used for ranking come from the same simulator as the test, which flatters them.
- **The Z3 proof covers the decision rules only.** It assumes that every check reports the truth. It does not cover the code around the rules, the database, timing, relays or borrowed wallets.
- The timings are from one computer on one day.

## Design limits

- Software keys, all on one Mac. They are separate keys, not separate hardware, and neither Python nor JavaScript can reliably erase them from memory.
- The wallet lives in page memory. Refreshing the page empties it.
- A forgotten issuer password means a new key and new credentials for everyone. If the key file is lost, `set-issuer-password --replace-issuer-key` makes a new issuer, but there is no gradual change from one key to the next.
- The verifier needs the register to check revocation. It does not work if the service cannot be reached; it then decides nothing.
- The ML-KEM-768 experiment encrypts messages but does not show who sent them. SHIELD's own flow does not use it.
- The JavaScript library for ML-DSA-65 has had no independent security audit, and JavaScript does not guarantee constant time.
- The code to a registered phone is listed in the policy but not built.

## Future scope

In the order we would do it:

1. **Measure people.** At least 20 timed trials of each check and about 20 real camera scans, with people who agree. The tools exist; see `research/benchmarks/README.md`.
2. **Measure the face check on people who agree in writing,** and choose a new threshold.
3. **Ask for a PIN or fingerprint on the wallet for each request.** This is the most direct answer to borrowed wallets, which no model here could find.
4. **Show the photo's result at once.** Only then could "gain per second" save time.
5. **Rank by the cost of a wrong review,** not only by seconds and uncertainty.
6. **A wallet on a phone,** with its key in the phone's security hardware.
7. **Protection against relays,** such as a short-range link between desk and wallet.
8. **Signed checkpoints for the audit log,** sign-in for verifiers, and a way to change the issuer's key.
9. **Record image quality and scan retries** once real scans exist.
