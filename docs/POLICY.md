# SHIELD policy

**Status:** 29 December 2026. The code is in `backend/policy/`. The policy in use is `records_desk.policy`.

The policy is the only part that turns evidence into `GRANT`, `DENY` or `REVIEW`. The service collects the evidence and hands it over.

## The rules in use

```text
policy records_desk version 2

compulsory format, trusted_issuer, issuer_signature, in_register,
           not_revoked, not_expired, details_current, holder_proof

optional face_match

rule check_failed:         deny   when any compulsory is failed
rule holder_proof_missing: review when holder_proof is missing
rule face_differs:         review when face_match is failed
rule all_checks_passed:    grant  when every compulsory is passed
```

- Rules are read from top to bottom. The first one that applies decides.
- If no rule applies, the result is `DENY`.
- Each check is `passed`, `failed` or `missing`. A check that was not reached, or has an unknown value, counts as missing.
- An `optional` check may be missing without harm. If it fails, there can be no grant.
- Every check used in a rule must be listed as compulsory or optional.
- Conditions can use `and`, `or`, `not` and brackets. `not` binds tightest, then `and`, then `or`. `#` starts a comment.

## From text to decision

1. **Read.** Lark reads the file. A spelling mistake, unknown check, repeated name or anything left over refuses the whole file, with the line and column where possible.
2. **Build.** The rules become a state machine. Each state asks for one check, and the outcome leads to the next state. The policy in use has 22 states; more than 2,000 is refused.
3. **Prove.** Z3 checks the rules below. The service starts only if every one is proved.
4. **Decide.** The machine runs. The decision stores a version such as `records_desk-2.5e676d64`; the last part comes from the SHA-256 of the exact file.

A running service keeps the policy it started with. Restart it after changing the file.

## What Z3 checks

| Rule | How |
|---|---|
| A grant needs every required check to have passed | Searches for a grant without one |
| A failed required check always means deny | Searches for any other result |
| A failed optional check never leads to a grant | Searches for a grant with one |
| The machine decides exactly as the written rules do | Searches for a difference |
| A grant is possible, and every rule can apply | Searches for one example of each |

The lists of required and optional checks are fixed in `engine.py`, not taken from the policy file. A file cannot make itself look safe by listing fewer checks.

| Z3's answer | Meaning here |
|---|---|
| Proved | No combination breaks the rule |
| Violated | A combination does, and it is shown. For "is possible" rules, no example exists |
| Inconclusive | Z3 stopped without an answer. Treated as not proved, so the policy is refused |

## Results

```bash
backend/.venv/bin/python -m backend.manage check-policy
backend/.venv/bin/python -m backend.manage check-policy --policy backend/policy/faulty_control.policy
```

| Policy | Result |
|---|---|
| `records_desk` | All nine rules proved |
| `faulty_control`, wrong on purpose: `holder_proof` left out | Two rules violated. Z3's example: every credential check passed, `holder_proof=failed`, and the result is still a grant. This is the copied-credential attack |

No inconclusive answer came up in normal use. The tests force one by limiting Z3's effort, and the policy is then refused.

Two checks do not rely on Z3: all 19,683 combinations were tried directly on the policy in use, and Z3's answers matched direct counting for 200 random three-check policies.

## Assumptions and limits

- The proof covers the policy and its state machine only. It assumes each check reports the truth. Whether signatures, expiry or the register are checked correctly is covered by ordinary tests, not by proof.
- It does not cover the code that hands the evidence over, the database, challenge timing, relay attacks or a borrowed wallet.
- Each check is modelled with three outcomes, in any combination. Some combinations cannot occur in practice; including them makes the claim stronger, not weaker.
- The result relies on Z3 and on our translation of the machine into it being correct.
- Someone who can edit the service's files can also edit the required list.
- This does not show that the system is secure or ready for real use.
