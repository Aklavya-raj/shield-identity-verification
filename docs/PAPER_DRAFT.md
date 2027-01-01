# Does ranking optional identity checks help? A local study with post-quantum credentials and a proved policy

**Draft, 1 January 2027. Not submitted, reviewed or accepted anywhere.** Authors and affiliation: *to be added by the team outside this public repository.* Numbers come from the reports named in the last table. References were checked on 1 January 2027; the notes at the end say how.

## Abstract

A copied image of a QR identity card looks the same as the card. We built SHIELD, a prototype for a university records desk in which the person must also prove that they hold the key linked to a signed credential. Credentials and replies are signed with ML-DSA-65. A small policy, whose rules are checked by the Z3 solver, makes every decision. When the policy permits an optional check, such as a face photo or a comparison with a university card, SHIELD can suggest which to do first. We asked whether ranking by expected information gain reduces waiting time and prompts while keeping every mandatory check and comparable error rates. On 36,703 held-out simulated sessions, with a plan fixed beforehand, no mandatory check was skipped. Ranking by information gain behaved exactly like a short hand-written rule. Gain per second was worse: of the genuine sessions that passed every mandatory check, it sent 5.9% to manual review instead of 0.6%. Asking only on unusual or first visits saved time but let 60.6% of the attacks made with the student's own wallet through, against 6.0% when everyone was asked for a card. The benefit we looked for was not shown. Times taken by people are assumed, and face results come from computer-rendered faces.

## 1. Introduction

Our earlier application displayed an identity card with a QR code. Anyone with a screenshot could present it. Signing the card does not help, because a signature is copied with the card. The holder must do something that a copy cannot do.

Verifiable credentials describe the roles of issuer, holder and verifier [1]. NIST's guidelines describe authentication protocols that resist replay [2]. We combine these ideas with post-quantum signatures [3], whose size creates a practical problem: an ML-DSA-65 signature is 3,309 bytes, while the largest QR code holds 2,953 bytes of binary data [4].

After the mandatory checks, a desk may still want more evidence. Risk-based authentication asks for more only when a login looks unusual, and has been studied on real online services [5, 6]. We ask whether the *order* of such extra checks can be chosen better by a calculation than by a simple rule.

**Research question.** Can SHIELD reduce waiting time and prompts while keeping every mandatory check and comparable error rates?

**Contributions**

1. A working local prototype that joins signed credentials, a fresh holder's proof, several QR codes and a policy checked by a solver.
2. A comparison of four strategies with a plan fixed in advance, and a negative result.
3. Measured computing times on one laptop, kept apart from the times we had to assume.

## 2. Design

**Credential.** The issuer signs one exact text with the holder's public key, a reference, and the start and end dates. The verifier's issuer key is installed in advance. The signed credential is about 7.3 KB and is shown as a loop of about 13 QR codes. Their digest finds reading mistakes and proves nothing else.

**Holder's proof.** For each request, the verifier sends a random value that lasts 60 seconds. The wallet signs it together with the session, verifier, purpose and credential. The request is used up in the same database transaction as the decision, so a repeated reply cannot give a second decision.

**Policy.** Rules in a small language are read, turned into a state machine and checked with Z3 [7]. Eight checks are mandatory. A failed one leads to `DENY`, and a missing holder's proof to `REVIEW`. A failed optional check leads to `REVIEW` and can never cause a grant.

**Advice.** The policy says which optional checks are permitted. The ranking estimates the chance of an attack from two signs, a new network and a new country, and updates it with Bayes' rule. Information gain is the expected drop in entropy. The policy never sees the advice.

**Attacks outside the design.** Someone with the student's unlocked wallet, and a false desk that relays a real request, both pass the mandatory checks. Only an optional check can stop them.

## 3. Method

**Sessions.** No data from a real records desk exists. We simulated sessions that follow the return visits of users in a public login dataset [8], described in [5]. Decisions of the mandatory checks were taken from the real service. How often attacks happen, how long people take and how accurate staff are with a card are assumptions.

**Groups.** Each user belongs to one group only. Estimates came from training users and thresholds from validation users. The final comparison used 36,703 sessions of 4,315 users that had shaped neither. An earlier study had scored the logins of this group once, and nothing was chosen from that.

**Strategies.** All four used the same sessions, estimates and starting rule, and differed only in order: A, fixed order; B, a hand-written rule; C, information gain; D, information gain per second.

**Operating points.** *Usual:* suggest a check when the estimated chance of an attack is at least the average, 8.1%. *Strict:* the highest level at which at most 10% of wallet attacks were granted on validation sessions, which meant asking on every visit.

**Plan and intervals.** Measures, levels, comparisons and seeds were committed before the held-out sessions were made. Intervals are 95% and come from drawing whole users again 2,000 times. We also ran 100 trials with new sessions.

**Face check.** We used the pretrained models YuNet [9] and SFace [10] on rendered faces from DigiFace-1M [11]. The threshold was set on 200 people and measured on 400 others.

**Risk models.** Logistic regression, XGBoost [12], a small neural network and an isolation forest [13] were compared with a rule that counts the two signs. Scikit-learn [14] was used for the baseline. Predicted chances were calibrated, a known need for modern networks [15].

## 4. Results

### 4.1 The mandatory checks

Z3 proved all 11 statements about the policy. A copy without the holder's proof was refused, with the exact case that it would have wrongly granted. In the simulated sessions, the mandatory checks stopped all 2,006 attacks made without the student's working wallet, and none of the 2,363 made with it.

### 4.2 The four strategies

| Level | Strategy | Wallet attacks granted | Genuine sent to review | Prompts per 100 | Extra seconds, mean (assumed) |
|---|---|---|---|---|---|
| Usual | A and D | 60.6% (58.5 to 62.5) | 5.9% | 28.1 | 3.0 |
| Usual | B and C | 60.6% (58.5 to 62.5) | 0.6% | 15.0 | 2.3 |
| Strict | A and D | 0.3% (0.1 to 0.5) | 42.0% | 200 | 21.3 |
| Strict | B and C | 6.0% (5.0 to 7.0) | 3.0% | 103 | 16.1 |

"Genuine sent to review" counts genuine sessions that passed every mandatory check. In another 759 genuine sessions there was no reply, and they go to review under every strategy.

- **C did the same as B in every session, and D the same as A.** With two checks available, both C and B ask for the card first.
- **At the usual level, where false acceptance is equal, D sent 5.3 points more genuine sessions to review** (5.1 to 5.5) than C and took 0.70 seconds longer (0.69 to 0.72).
- At the strict level, false acceptance differs, so neither group is simply better.
- No session was granted without every mandatory check.
- Over 100 new trials, the share of wallet attacks granted at the usual level ran from 57.0% to 67.7%.

**Why D does worse.** It prefers the face check because it is quick. But that check fails often, and its result is known only at the decision, so the card is asked for as well.

### 4.3 Risk models

On 1,607 test sessions with 132 attacks, the rule found 48 of 57 relayed requests and none of 75 borrowed wallets, with 10 false alarms in 1,475 genuine sessions. At thresholds matched to the rule's false alarm rate, no trained model found more. This comparison was added after the test users had been used before. At a looser limit of 5% false alarms, the models found 9 to 11 more attacks, for 65 to 68 more false alarms.

### 4.4 Face check

Of pairs of different rendered people, 0.096% matched (0.076% to 0.120%). Of pairs of the same person, 41.3% did not (39.1% to 43.4%). A published threshold for real photos would have matched 6.0% of different people here.

### 4.5 Computing time

On an Apple M1, a whole session took 19.7 ms of computing (median; 95th percentile 40.7 ms), or 39.7 ms with a photo. The wallet's signature was the largest part. Scanning 13 codes from a test video took a median of 4.2 s. The ranking itself took 0.02 ms.

## 5. Discussion

With two optional checks there is little to rank, and a person can write the best order down. A calculation might help with more checks or with costs that change, but we did not test that. The choice that mattered was *whether* to ask, not in which order. Asking rarely saves time exactly because it misses attackers who look normal.

"Gain per second" shows a general risk: a measure that leaves out the cost of a wrong review will choose quick and unreliable checks.

Borrowed wallets looked like the student to every method here. A PIN or fingerprint for each request seems a more direct answer than a better model.

## 6. Limits

- All strategy and model results are simulated. The estimates and the sessions come from the same simulator, which flatters every strategy.
- Attackers copy the patterns of 37 real account takeovers, so they are less varied than their number suggests. First visits are never attacked in the simulator.
- People's times and staff accuracy are assumed. Every number of seconds depends on them.
- Faces are rendered. Results on real people, and differences between groups of people, are unknown. There is no liveness check.
- The proof covers the decision rules only. It assumes that each check reports the truth.
- One laptop, software keys, and a video in place of a real camera.

## 7. Conclusion

SHIELD refuses a copied credential and kept every mandatory check in every run. Ranking optional checks by information gain gave no benefit over a short hand-written rule, and dividing by time made it worse. We cannot claim shorter waiting times. Measuring real people comes next.

## Where each number comes from

| Section | Report | Raw data | Repeat with |
|---|---|---|---|
| 4.1 | [Policy](POLICY.md), [experiment report](../research/EXPERIMENT_REPORT.md) | [each_session.csv.gz](../research/results/experiments/each_session.csv.gz) | `backend.manage check-policy` |
| 4.2 | [Experiment report](../research/EXPERIMENT_REPORT.md) | [metrics.json](../research/results/experiments/metrics.json), [trials.csv](../research/results/experiments/trials.csv) | `research.experiments.compare --check` |
| 4.3 | [Risk models](../research/risk_models/README.md) | [metrics.json](../research/results/risk_models/metrics.json) | `research.risk_models.report --check` |
| 4.4 | [Face comparison](../research/face_comparison/README.md) | [results.json](../research/face_comparison/results.json) | `research/face_comparison/evaluate.py` |
| 4.5 | [Benchmarks](../research/benchmarks/README.md) | [timings.csv](../research/benchmarks/raw/timings.csv), [qr_scans.csv](../research/benchmarks/raw/qr_scans.csv) | `research.benchmarks.analyse --check` |

## References

1. W3C, *Verifiable Credentials Data Model v2.0*, W3C Recommendation, 15 May 2025. <https://www.w3.org/TR/2025/REC-vc-data-model-2.0-20250515/>
2. NIST, *Digital Identity Guidelines: Authentication and Authenticator Management*, SP 800-63B-4, 2025. doi:10.6028/NIST.SP.800-63B-4
3. NIST, *Module-Lattice-Based Digital Signature Standard*, FIPS 204, 2024. doi:10.6028/NIST.FIPS.204
4. DENSO WAVE, *Information capacity and versions of the QR Code*. <https://www.qrcode.com/en/about/version.html>
5. S. Wiefling, P. R. Jørgensen, S. Thunem and L. Lo Iacono, "Pump Up Password Security! Evaluating and Enhancing Risk-Based Authentication on a Real-World Large-Scale Online Service," *ACM Transactions on Privacy and Security*, vol. 26, no. 1, pp. 1–36, 2022. doi:10.1145/3546069
6. S. Wiefling, L. Lo Iacono and M. Dürmuth, "Is This Really You? An Empirical Study on Risk-Based Authentication Applied in the Wild," *ICT Systems Security and Privacy Protection*, pp. 134–148, 2019. doi:10.1007/978-3-030-22312-0_10
7. L. de Moura and N. Bjørner, "Z3: An Efficient SMT Solver," *TACAS 2008*, LNCS 4963, pp. 337–340, 2008. doi:10.1007/978-3-540-78800-3_24
8. S. Wiefling, P. R. Jørgensen, S. Thunem and L. Lo Iacono, *Login Data Set for Risk-Based Authentication*, version 1.0.0, Zenodo, 2022. doi:10.5281/zenodo.6782156
9. W. Wu, H. Peng and S. Yu, "YuNet: A Tiny Millisecond-level Face Detector," *Machine Intelligence Research*, vol. 20, no. 5, pp. 656–665, 2023. doi:10.1007/s11633-023-1423-y
10. Y. Zhong, W. Deng, J. Hu, D. Zhao, X. Li and D. Wen, "SFace: Sigmoid-Constrained Hypersphere Loss for Robust Face Recognition," *IEEE Transactions on Image Processing*, vol. 30, pp. 2587–2598, 2021. doi:10.1109/TIP.2020.3048632
11. G. Bae and others, "DigiFace-1M: 1 Million Digital Face Images for Face Recognition," *IEEE/CVF WACV*, pp. 3515–3524, 2023. doi:10.1109/WACV56688.2023.00352
12. T. Chen and C. Guestrin, "XGBoost: A Scalable Tree Boosting System," *ACM SIGKDD*, pp. 785–794, 2016. doi:10.1145/2939672.2939785
13. F. T. Liu, K. M. Ting and Z.-H. Zhou, "Isolation Forest," *IEEE ICDM*, pp. 413–422, 2008. doi:10.1109/ICDM.2008.17
14. F. Pedregosa and others, "Scikit-learn: Machine Learning in Python," *Journal of Machine Learning Research*, vol. 12, pp. 2825–2830, 2011. <https://jmlr.org/papers/v12/pedregosa11a.html>
15. C. Guo, G. Pleiss, Y. Sun and K. Q. Weinberger, "On Calibration of Modern Neural Networks," *ICML*, pp. 1321–1330, 2017. <https://proceedings.mlr.press/v70/guo17a.html>

**How they were checked.** Titles, authors, years and pages were compared with Crossref (2, 3, 5 to 7, 9 to 13), Zenodo (8) or the publisher's own page (1, 14, 15). For 4, the page exists, but it shows its capacity table only in parts; the 2,953-byte figure was confirmed in other published tables. For 11, the open-access copy gives pages 3526–3535 instead. **Checking a record is not reading the paper.** The team must read each source before submitting, above all 1, 2, 5 and 6, and add more related work on credential holder binding and relay attacks.

## Before submitting anywhere

- Add authors, and a statement on the use of AI tools as the venue requires.
- Measure people's times, or keep "assumed" next to every number of seconds.
- Ask the project guide whether the venue needs ethics approval for the face part.
