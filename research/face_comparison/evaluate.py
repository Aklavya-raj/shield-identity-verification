"""Choose the match threshold on one group of people, then measure it on another.

Run `fetch_data.py` and `fetch-face-models` first. Writes results.json, which holds
only totals: no pictures and no embeddings.
"""

import json
import platform
import sys
import time
from collections import Counter
from pathlib import Path

import cv2
import numpy as np
import onnxruntime
from numpy.typing import NDArray

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from backend.biometrics import face, models  # noqa: E402
from research.face_comparison.fetch_data import DATA, IMAGES  # noqa: E402

HERE = Path(__file__).parent
MODELS = HERE.parents[1] / "backend" / ".data" / "models"

# No person is in both groups. The first ten were looked at while writing the code,
# so they belong to the calibration group.
CALIBRATION = range(0, 200)
TEST = range(200, 600)
TARGET_FALSE_MATCH_RATE = 0.001
LOOSER_RATE = 0.01  # reported for comparison, not used by the service
OPENCV_THRESHOLD = 0.363  # published for LFW, a set of real photographs
RESAMPLES = 1_000
SEED = 6

Scores = NDArray[np.float32]


def read_all(reader: face.FaceReader, people: range) -> tuple[dict, Counter, list[float]]:
    readings, problems, times = {}, Counter(), []
    for person in people:
        for image in IMAGES:
            picture = (DATA / str(person) / f"{image}.png").read_bytes()
            start = time.perf_counter()
            reading = reader.read(picture)
            times.append((time.perf_counter() - start) * 1000)
            problems[reading.problem or "usable"] += 1
            if reading.embedding is not None:
                readings[person, image] = reading.embedding
    return readings, problems, times


def compare(readings: dict) -> tuple[Scores, Scores, NDArray, NDArray]:
    """Every pair once: same-person scores, different-person scores, and who they belong to."""
    people = np.array([person for person, _ in readings])
    matrix = np.stack(list(readings.values()))
    first, second = np.triu_indices(len(people), 1)
    scores = (matrix @ matrix.T)[first, second]
    same = people[first] == people[second]
    pairs = np.stack([people[first], people[second]], 1)
    return scores[same], scores[~same], pairs[same][:, 0], pairs[~same]


def rates(same: Scores, different: Scores, threshold: float) -> dict[str, float]:
    return {
        "false_match_rate": float((different >= threshold).mean()),
        "false_non_match_rate": float((same < threshold).mean()),
    }


def threshold_for(different: Scores, target: float) -> float:
    """The lowest threshold that keeps false matches within the target, rounded up."""
    limit = np.sort(different)[-int(len(different) * target) - 1]
    return round(float(np.ceil(limit * 1000 + 1e-6)) / 1000, 3)


def equal_error(same: Scores, different: Scores) -> tuple[float, float]:
    """The error rate where both kinds of error are equally common, and its threshold."""
    grid = np.linspace(-0.2, 1, 2401)
    misses = np.searchsorted(np.sort(same), grid) / len(same)
    false_matches = 1 - np.searchsorted(np.sort(different), grid) / len(different)
    at = int(np.argmin(np.abs(misses - false_matches)))
    return float((misses[at] + false_matches[at]) / 2), float(grid[at])


def intervals(
    same: Scores, different: Scores, owners: NDArray, pairs: NDArray, people: range, threshold: float
) -> dict[str, list[float]]:
    """95% intervals, resampling whole people because one person's pictures are alike."""
    source = np.random.default_rng(SEED)
    count = len(people)
    size = (count, count)
    a, b = pairs[:, 0] - people.start, pairs[:, 1] - people.start
    flat = a * count + b
    wrong = np.bincount(flat[different >= threshold], minlength=count * count).reshape(size)
    tried = np.bincount(flat, minlength=count * count).reshape(size)
    owner = owners - people.start
    missed = np.bincount(owner[same < threshold], minlength=count)
    own = np.bincount(owner, minlength=count)
    match_rates, miss_rates = [], []
    for _ in range(RESAMPLES):
        weight = np.bincount(source.integers(0, count, count), minlength=count).astype(float)
        match_rates.append((weight @ wrong @ weight) / (weight @ tried @ weight))
        miss_rates.append((weight @ missed) / (weight @ own))
    return {
        name: [float(x) for x in np.percentile(values, [2.5, 97.5])]
        for name, values in (
            ("false_match_rate", match_rates),
            ("false_non_match_rate", miss_rates),
        )
    }


def main() -> int:
    reader = face.FaceReader(MODELS)
    reader.read((DATA / "0" / "0.png").read_bytes())  # load the models before timing

    chosen_from, calibration_problems, _ = read_all(reader, CALIBRATION)
    same, different, _, _ = compare(chosen_from)
    threshold = threshold_for(different, TARGET_FALSE_MATCH_RATE)
    looser = threshold_for(different, LOOSER_RATE)
    error, at = equal_error(same, different)
    calibration = {
        "people": len(CALIBRATION),
        "pictures": dict(calibration_problems),
        "same_person_pairs": len(same),
        "different_person_pairs": len(different),
        **rates(same, different, threshold),
        "equal_error_rate": error,
        "equal_error_threshold": at,
    }

    measured, test_problems, times = read_all(reader, TEST)
    same, different, owners, pairs = compare(measured)
    error, at = equal_error(same, different)
    test = {
        "people": len(TEST),
        "pictures": dict(test_problems),
        "same_person_pairs": len(same),
        "different_person_pairs": len(different),
        **rates(same, different, threshold),
        "intervals_95": intervals(same, different, owners, pairs, TEST, threshold),
        "equal_error_rate": error,
        "equal_error_threshold": at,
        "at_looser_threshold": {
            "target_false_match_rate": LOOSER_RATE,
            "threshold": looser,
            **rates(same, different, looser),
        },
        "at_opencv_threshold": rates(same, different, OPENCV_THRESHOLD),
        "milliseconds_per_picture": {
            "median": float(np.median(times)),
            "p95": float(np.percentile(times, 95)),
        },
    }
    results = {
        "data": "DigiFace-1M, computer-rendered faces of people who do not exist",
        "images_per_person": len(IMAGES),
        "models": {m.name: m.sha256 for m in (models.DETECTOR, models.EMBEDDER)},
        "target_false_match_rate": TARGET_FALSE_MATCH_RATE,
        "threshold": threshold,
        "opencv_threshold": OPENCV_THRESHOLD,
        "calibration": calibration,
        "test": test,
        "environment": {
            "machine": platform.machine(),
            "python": platform.python_version(),
            "opencv": cv2.__version__,
            "onnxruntime": onnxruntime.__version__,
        },
    }
    text = json.dumps(results, indent=1, sort_keys=False)
    (HERE / "results.json").write_text(text + "\n")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
