"""The fixed match threshold, from research/face_comparison/results.json.

Chosen on the calibration group so that at most 1 in 1,000 pairs of different
people match. A test keeps this equal to the recorded result. Do not adjust it by hand.
"""

MATCH_THRESHOLD = 0.517
