# One-to-one face comparison

**Question:** can a small, freely licensed face model add a useful optional check on this Mac?

**Answer so far:** it runs quickly and keeps false matches rare, but on these difficult rendered faces it fails to recognise the same person about 4 times in 10. So a mismatch only asks a person to look (`REVIEW`). It never denies anyone. **Accuracy on real people has not been measured.**

## Licences

| Item | Source | Licence |
|---|---|---|
| YuNet, finds the face | OpenCV Zoo, fixed commit `eb9f4f2` | MIT |
| SFace, turns a face into 128 numbers | OpenCV Zoo, same commit | Apache 2.0 |
| DigiFace-1M, computer-rendered faces of people who do not exist | Microsoft | Research Use of Data Agreement 1.0: **non-commercial research only** |

Neither the models nor the pictures are in this repository. Both models are checked against fixed SHA-256 values before use. The SFace page does not say which photos the model was trained on, so we cannot say whether those people agreed.

## Method

1. Find exactly one face. Refuse a picture with none, several, a very small face or almost no detail.
2. Turn and scale the face so that the eyes, nose and mouth sit where SFace expects them.
3. Compare the two sets of 128 numbers with cosine similarity.

We trained nothing. The only choice made from data is the threshold.

| Group | People | Pictures | Used for |
|---|---|---|---|
| Calibration | 0 to 199 | 1,600 | Quality limits and the threshold |
| Test | 200 to 599 | 3,200 | Measuring, after the threshold was fixed |

No person is in both groups. Each has eight pictures, two from each of four sets of hair and accessories. The target was set in advance: at most 1 in 1,000 pairs of different people may match. That gave a threshold of **0.517**.

## Result: 29 December 2026

| Test group, threshold 0.517 | Value | 95% interval |
|---|---|---|
| Different people wrongly matched | 0.096% of 4,904,920 pairs | 0.076% to 0.120% |
| Same person not matched | 41.3% of 10,760 pairs | 39.1% to 43.4% |
| Pictures refused | 64 of 3,200 (2.0%) | |
| Equal error rate | 9.2% | |
| Time per picture, 112 by 112 pixels | median 12.2 ms, P95 17.0 ms | |

The intervals resample whole people, because one person's pictures are alike.

| Other thresholds, same test group | Wrongly matched | Not matched |
|---|---|---|
| 0.441, chosen on the calibration group for 1 in 100 | 1.0% | 23.6% |
| 0.363, published by OpenCV for real photos (LFW) | 6.0% | 11.7% |

## What it shows

- **A published threshold does not carry over.** OpenCV's value would wrongly match about 6 in 100 pairs here, 60 times our target.
- **The data is hard.** The pictures have side views, shouting faces, wigs and strong shadows. A person facing a desk camera should be easier, but that is an expectation, not a measurement.
- **Brightness was a poor quality test.** On the calibration group it hardly affected the scores, and it could refuse darker skin more often. It was removed.

## Limits

- Rendered faces are not real faces. Neither the error rates nor the threshold can be assumed to hold for real people.
- **There is no liveness check.** A photo or a screen showing the right face passes.
- Results by skin tone, age or gender were not measured. The data has no such labels.
- Lookalikes, twins and ageing were not tested.

**Pending:** the same measurement with photos of people who have agreed in writing.

## Run it again

From the project folder. The first two steps need the internet and download about 140 MB.

```bash
backend/.venv/bin/python -m backend.manage fetch-face-models
backend/.venv/bin/python research/face_comparison/fetch_data.py
backend/.venv/bin/python research/face_comparison/evaluate.py
```

`fetch_data.py` should end with SHA-256 `df02ad268b09e0c3954b8b1edadaae4d0c6e08e8550e0eac591930292feee983`. The totals are in `results.json`.

## Reference

G. Bae and others, "DigiFace-1M: 1 Million Digital Face Images for Face Recognition", WACV 2023.
