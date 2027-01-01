# Weekly progress

**For the university portal.** Each entry uses its three fields and describes only work with evidence in this repository.

**Read this first.** The work was done ahead of the plan. Git shows that Phases 1 to 13 were all done **between 28 December 2026 and 1 January 2027**. So the reports below follow the real dates:

- Week 1 was planning. Its report was already written and is kept outside this repository.
- Week 2 has no recorded work in this repository. Write it from your own notes, or say that the register was built in week 3.
- Week 3 holds all 13 phases.
- Weeks 4 to 13 are not filled in, because they have not happened. Suggestions for real work are at the end.

**Do not report a finished phase as the achievement of a later week.** The commit dates are public.

## Week 1: 14 to 20 December 2026

Already reported (WPR-1): reviewed the minor project, studied NIST SP 800-63B-4 and FIPS 204, and wrote the synopsis and presentation. It says that no experiments were done that week, which agrees with this repository.

## Week 2: 21 to 27 December 2026

**Target For The Week:** Build the local identity register.

**Achievements:** *To be written by the team.* There is no commit, test or measurement from this week. The register was built on 28 December.

**Future Work Plans:** Build the register, then sign credentials.

## Week 3: 28 December 2026 to 3 January 2027

**Target For The Week:** Planned: sign credentials and test key exchange (Phase 3). Actual: make up the delay of Phases 1 and 2, then continue as far as the evidence allowed. The question tested was whether SHIELD can reduce waiting time and prompts while keeping every mandatory check and comparable error rates.

**Achievements**

| Date | Phase | What we did | Observed result | Kind of evidence |
|---|---|---|---|---|
| 28 Dec | 1 Audit | Reviewed the minor project and ran its tests | 15 defects found, later 19. The QR check always said "verified" | Tests |
| 28 Dec | 2 Register | Built the FastAPI and SQLite register (`backend/`) with expiry, revocation and a hash-linked log | Revocation shows in the next query and survives a restart | Tests |
| 29 Dec | 3 Signatures | Signed credentials with ML-DSA-65; separate ML-KEM-768 experiment | Official vectors pass. 800 of 800 messages opened; 3,200 of 3,200 changed or misdirected ones refused | Tests, experiment |
| 29 Dec | 4 Holder proof | The wallet signs a fresh request (`lib/shield/holder-proof.ts`) | A copied credential is denied, and a repeated reply is refused | Tests |
| 29 Dec | 5 Policy | Wrote a small policy language and proved its rules with Z3 (`backend/policy/`) | 11 of 11 rules proved; a faulty policy was caught | Proof of the rules only |
| 29 Dec | 6 Faces | Tested an optional face check | 0.096% wrong matches, but 41.3% of same-person pairs not recognised | Measured on **rendered** faces |
| 31 Dec | 7 Sessions | Simulated 10,000 records-desk sessions from real login patterns | Mandatory checks stop all 533 attacks made without the student's working wallet and none of the 640 made with it | **Simulation** |
| 31 Dec | 8 Risk models | Compared three trained models with a two-sign rule | No model beat the rule at matched thresholds | **Simulation** |
| 1 Jan | 9 Ranking | Built advice on which optional check to do next (`backend/advice/`) | No grant without every required check | **Simulation**, tests |
| 1 Jan | 10 Benchmarks | Measured 14,304 trials on the M1 | A whole session takes 19.7 ms of computing (median) | Measurement |
| 1 Jan | 11 QR codes | Split the credential over about 13 QR codes; a screen for each role | 20 scans, median 4.2 s | Measured with a **video in place of the camera** |
| 1 Jan | 12 Comparison | Froze a plan, then compared four strategies on 36,703 sessions | Information gain did the same as a hand-written rule; gain per second was worse | **Simulation** |
| 1 Jan | 13 Review | Compared the work with the synopsis, repeated every check, wrote the documents | See [COMPLETION_REPORT.md](COMPLETION_REPORT.md) | Tests |

**Future Work Plans:** Time real people and a real camera. This needs people who agree, and at least 20 trials of each check. Until then, every waiting time includes our assumptions.

### Diary for this week

From 28 December to 1 January, we rebuilt our minor project into a system that checks the person as well as the card. We first found that the old QR check always answered "verified", so we replaced it with signed credentials and a fresh request that only the student's key can answer. We proved the decision rules with Z3, and we measured the computing time on our laptop. We then tested whether a ranking based on information gain could save students time. It could not do better than a short hand-written rule on our simulated sessions, and we recorded this as our result. We still have to measure real people and a real camera.

## Weeks 4 to 13: suggestions, not achievements

Fill in each week after it has happened.

| Suggested work | Evidence to keep |
|---|---|
| Time 20 trials of each check with people who agree | `research/benchmarks/raw/` with seconds only, then run `prepare` and `compare` again |
| Scan with a real camera about 20 times | The file from **Save the times** |
| Test on Node.js 22, in Safari and Firefox, and with VoiceOver | Commands and results in `PROGRESS.md` |
| Update jsPDF, Zod and Vitest | All tests, then `npm audit` |
| Face check with people who agree in writing | Consent forms kept privately; totals only in the repository |
| University report, slides and rehearsal | The documents, and the time each rehearsal took |
