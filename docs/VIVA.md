# Viva questions with short answers

For the team. Learn the reasons, not the wording. Numbers come from the reports named in brackets.

## The problem and the design

**1. What problem does SHIELD solve?**
A screenshot of a student's QR card looks the same as the card itself. SHIELD makes the person also prove that they hold the secret key linked to the credential.

**2. How does it stop a copied QR code?**
The verifier sends a fresh random request. Only the wallet with the right secret key can sign it. Copying the code copies the text, not the key.

**3. What is new compared with your minor project?**
The minor project's QR check always said "verified". Now there is a real register, signed credentials, a holder's proof, a proved policy and measured results.

**4. Who are the issuer, holder and verifier?**
The university signs, the student keeps the credential and key, and the records desk checks. Each has its own keys.

**5. Why does the verifier not read the issuer's key from the QR code?**
An attacker would simply put their own key in the code. The trusted key is installed in advance.

**6. What stops someone from sending an old reply again?**
Each request is random, lasts 60 seconds and is used once. Using it and deciding happen in one database transaction, so even simultaneous replies get only one decision.

**7. What if the student does not reply?**
`REVIEW`: a person decides. Missing evidence never leads to `GRANT`.

## Cryptography

**8. Why ML-DSA-65 and not RSA or ECDSA?**
A large quantum computer could break RSA and ECDSA. ML-DSA is NIST's standard, FIPS 204, designed to resist that. The cost is size: a signature is 3,309 bytes.

**9. What is ML-KEM-768 for, and where do you use it?**
Two sides use it to agree on a secret key. We tested it in a separate experiment. SHIELD's own flow does not use it.

**10. What happens if an ML-KEM ciphertext is changed?**
It gives a different secret instead of an error. AES-GCM then refuses the message.

**11. Did you write the cryptography yourselves?**
No. We use maintained libraries and check them against official test vectors.

**12. Why 13 QR codes?**
The signed credential is about 7.3 KB and one QR code holds at most 2,953 bytes. We use 600 characters per code, so that a camera can read each one easily.

**13. Does a complete scan prove anything?**
No. Its digest finds reading mistakes only. Anyone can make or copy the codes.

## Policy and proof

**14. What did Z3 prove?**
That no combination of check results leads to a grant without every required check, and that the compiled machine decides as the rules do: 11 statements.

**15. So is the system proved secure?**
No. The proof covers the decision rules only. It assumes that each check reports the truth.

**16. How do you know the proof can find a mistake?**
We removed the holder's proof from a copy of the policy. Z3 showed the exact case that would be wrongly granted, and the service refuses to start with it.

## AI and experiments

**17. What does the AI do?**
It suggests which optional check to do next. It cannot grant, deny or skip a required check.

**18. What is information gain here?**
The expected drop in uncertainty, in bits, about whether this is an attack. We take the uncertainty now and subtract the average uncertainty after the check.

**19. Did the AI help?**
No. It did exactly the same as a short hand-written rule in all 36,703 sessions. Dividing by time was worse, because it chose the quick face check, which fails many genuine people. *(Experiment report)*

**20. Then what is the value of the project?**
The verification works and is tested. And we found out, with a plan fixed beforehand, that a simple rule is enough with two optional checks. That is a result.

**21. Is the data real?**
The sessions are simulated. When people return and from where follows a public login dataset. How often attacks happen and how long people take are our assumptions.

**22. Why not use a neural network to decide?**
On our test, no trained model beat a two-sign rule at matched thresholds. A wrong model must also never be able to grant access. *(Risk models)*

**23. How did you avoid testing on the training data?**
Each person is in one group only, and thresholds were chosen on validation people. The Phase 8 test group was used five times, which we report, so Phase 12 took new people.

**24. How good is the face check?**
On rendered faces, 0.096% of different people matched and 41.3% of same-person pairs failed. So a mismatch only asks a person to look. We have not measured real people. *(Face comparison)*

**25. How fast is it?**
About 20 ms of computing for a whole session and about 4.2 s to scan the codes from a test video. We have not measured how long people take. *(Benchmarks)*

## Limits

**26. What attack still works?**
Borrowing an unlocked wallet. In the simulation, 99% of those passed at the usual level. The next step is a PIN or fingerprint for each request.

**27. What is a relay attack?**
A false desk passes the real desk's request to the student and returns the reply. The wallet shows who is asking, but the student must notice.

**28. Can someone change the audit log?**
Each entry contains the hash of the one before, so a change is noticed. Removing the newest entries is not noticed from the log alone.

**29. Could a university use this tomorrow?**
No. It uses software keys on one computer, has had no security review, and was never tested with real people.

**30. What would you do with one more month?**
Measure real people and a real camera, then add a PIN to the wallet.

## Questions you must answer yourselves

- Who did which part?
- Which tools, including AI assistants, did you use, and how did you check their work? Answer openly and follow your university's rules.
- Which part was hardest, and what would you do differently?
