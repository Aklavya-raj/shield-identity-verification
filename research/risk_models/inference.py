"""Use the saved risk models. Nothing here can train one.

A saved pipeline is its scaling and trained numbers (models/), and its probability curve and
alarm levels (protocol.json). Files hold plain numbers, never pickles, which can run code
when opened. Scores are advice: only the policy engine decides.
"""

import gzip
import hashlib
import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import xgboost

from research.risk_models import data

HERE = Path(__file__).parent
SUPERVISED = ("logistic_regression", "xgboost", "neural_network")
MODELS = ("simple_rule", *SUPERVISED, "isolation_forest")
RECORD_FIELDS = {
    "file", "sha256", "features", "preprocessing", "settings", "seed", "trained_with_labels",
    "size", "calibration", "alarm_level", "matched_level",
}
PROTOCOL_FIELDS = {
    "positive_class", "alarm_rule", "matched_rule", "calibration_method", "selection_method",
    "class_imbalance", "data", "splits", "artifacts", "frozen_files", "versions", "seeds",
}

Score = Callable[[np.ndarray], np.ndarray]


def file_name(model: str, label: str) -> str:
    return f"{model}.{label}.json" + (".gz" if model == "isolation_forest" else "")


def encode(saved: dict[str, Any], name: str) -> bytes:
    content = (json.dumps(saved, separators=(",", ":")) + "\n").encode()
    return gzip.compress(content, mtime=0) if name.endswith(".gz") else content


def decode(content: bytes, name: str) -> dict[str, Any]:
    return json.loads(gzip.decompress(content) if name.endswith(".gz") else content)


# --- scoring --------------------------------------------------------------------------------


def scorer(saved: dict[str, Any]) -> Score:
    """The higher the score, the more a session looks like an attack."""
    kind = saved["kind"]
    if kind == "rule":
        return lambda x: x[:, saved["columns"]].sum(axis=1)
    if kind == "xgboost":
        booster = xgboost.Booster({"nthread": 1})
        booster.load_model(bytearray(json.dumps(saved["booster"]).encode()))
        return lambda x: booster.predict(xgboost.DMatrix(x), output_margin=True).astype(float)
    if kind == "forest":
        return forest_scorer(saved)
    mean, spread = np.array(saved["mean"]), np.array(saved["spread"])
    if kind == "linear":
        weights, constant = np.array(saved["weights"]), saved["constant"]
        return lambda x: (x - mean) / spread @ weights + constant
    if kind == "network":
        layers = [(np.array(layer["weights"]), np.array(layer["constants"])) for layer in saved["layers"]]

        def score(x: np.ndarray) -> np.ndarray:
            values = (x - mean) / spread
            for weights, constants in layers[:-1]:
                values = np.maximum(values @ weights.T + constants, 0)
            weights, constants = layers[-1]
            return (values @ weights.T + constants)[:, 0]

        return score
    raise ValueError(f"Unknown kind of model: {kind}")


def forest_scorer(saved: dict[str, Any]) -> Score:
    """An isolation forest: unusual sessions reach the end of a tree in fewer steps."""
    trees = [
        (np.array(t["left"]), np.array(t["right"]), np.array(t["feature"]), np.array(t["threshold"]), np.array(t["steps"]))
        for t in saved["trees"]
    ]

    def score(x: np.ndarray) -> np.ndarray:
        values = x.astype(np.float32)  # as scikit-learn does
        rows = np.arange(len(x))
        total = np.zeros(len(x))
        for left, right, feature, threshold, steps in trees:
            node = np.zeros(len(x), int)
            while (going := left[node] >= 0).any():
                below = values[rows, feature[node]] <= threshold[node]
                node = np.where(going, np.where(below, left[node], right[node]), node)
            total += steps[node]
        return 2.0 ** (-total / (len(trees) * saved["usual_steps"]))

    return score


@dataclass(frozen=True)
class Calibration:
    """Turns a score into a probability with a fitted S-curve (Platt scaling)."""

    slope: float
    constant: float

    def __call__(self, scores: np.ndarray) -> np.ndarray:
        return 1 / (1 + np.exp(-(self.slope * scores + self.constant)))


@dataclass(frozen=True)
class Pipeline:
    score: Score
    probability: Calibration
    alarm_level: float
    matched_level: float


# --- the manifest ---------------------------------------------------------------------------


def verify(folder: Path = HERE) -> dict[str, Any]:
    """The frozen protocol, or a refusal if anything it promises is missing or changed."""
    protocol = json.loads((folder / "protocol.json").read_text())
    problems = [f"protocol.json has no {name}" for name in sorted(PROTOCOL_FIELDS - set(protocol))]
    if problems:
        raise SystemExit("The protocol is incomplete: " + "; ".join(problems))
    expected = {(label, model) for label in data.INPUT_SETS for model in MODELS}
    found = {(label, model) for label, models in protocol["artifacts"].items() for model in models}
    problems += [f"{m} ({s}) is not described" for s, m in sorted(expected - found)]
    problems += [f"{m} ({s}) is not expected" for s, m in sorted(found - expected)]
    for label, model in sorted(expected & found):
        record = protocol["artifacts"][label][model]
        where = f"{model} ({label})"
        gone = sorted(name for name in RECORD_FIELDS if record.get(name) is None)
        if gone:
            problems.append(f"{where} has no {', '.join(gone)}")
            continue
        if record["features"] != data.feature_names(data.INPUT_SETS[label]):
            problems.append(f"{where} was made for other features")
        path = folder / "models" / file_name(model, label)
        if record["file"] != path.name or not path.exists():
            problems.append(f"{where} has no model file")
        elif hashlib.sha256(path.read_bytes()).hexdigest() != record["sha256"]:
            problems.append(f"{path.name} was changed after it was frozen")
    for name, sha256 in protocol["frozen_files"].items():
        path = folder / name
        if not path.exists() or hashlib.sha256(path.read_bytes()).hexdigest() != sha256:
            problems.append(f"{name} is missing or was changed after it was frozen")
    if problems:
        raise SystemExit("The frozen models cannot be used: " + "; ".join(problems))
    return protocol


def load(protocol: dict[str, Any], model: str, label: str, folder: Path = HERE) -> Pipeline:
    record = protocol["artifacts"][label][model]
    path = folder / "models" / record["file"]
    return Pipeline(
        scorer(decode(path.read_bytes(), path.name)),
        Calibration(**record["calibration"]),
        record["alarm_level"],
        record["matched_level"],
    )


def fingerprint(folder: Path = HERE) -> str:
    """Identifies the frozen protocol, and through its checksums everything it covers."""
    return hashlib.sha256((folder / "protocol.json").read_bytes()).hexdigest()
