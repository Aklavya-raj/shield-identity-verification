"""Train the risk models. Each trainer returns the numbers to save, and the library's own scores.

The library's scores are kept only to check that the saved model gives the same ones.
"""

import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import numpy as np
import torch
import xgboost
from sklearn.ensemble import IsolationForest
from sklearn.linear_model import LogisticRegression

from research.risk_models.inference import Calibration, Score, scorer

SEED = 8
MAX_WEIGHTS = 100_000
torch.set_num_threads(1)
torch.use_deterministic_algorithms(True)


@dataclass(frozen=True)
class Fitted:
    saved: dict[str, Any]
    original: Score

    @property
    def score(self) -> Score:
        return scorer(self.saved)


def scaling(x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    spread = x.std(axis=0)
    return x.mean(axis=0), np.where(spread > 0, spread, 1.0)


# --- a simple rule, to show whether a trained model is worth having ------------------------


def simple_rule(names: list[str]) -> Fitted:
    """One point for a new network and one for a new country. Nothing is learned."""
    columns = [names.index("new_network"), names.index("new_country")]
    return Fitted({"kind": "rule", "columns": columns}, lambda x: x[:, columns[0]] + x[:, columns[1]])


# --- trained with labels --------------------------------------------------------------------


def logistic_regression(x: np.ndarray, attack: np.ndarray, alpha: float) -> Fitted:
    mean, spread = scaling(x)
    fitted = LogisticRegression(alpha=alpha, max_iter=1000).fit((x - mean) / spread, attack)
    saved = {
        "kind": "linear",
        "mean": mean.tolist(),
        "spread": spread.tolist(),
        "weights": fitted.coef_[0].tolist(),
        "constant": float(fitted.intercept_[0]),
    }
    return Fitted(saved, lambda rows: fitted.decision_function((rows - mean) / spread))


def boosted_trees(x: np.ndarray, attack: np.ndarray, trees: int, depth: int) -> Fitted:
    options = {
        "objective": "binary:logistic", "max_depth": depth, "eta": 0.05, "subsample": 0.8,
        "colsample_bytree": 0.8, "min_child_weight": 5, "seed": SEED, "nthread": 1,
    }
    booster = xgboost.train(options, xgboost.DMatrix(x, label=attack), num_boost_round=trees)
    saved = {"kind": "xgboost", "booster": json.loads(booster.save_raw("json").decode())}
    return Fitted(
        saved, lambda rows: booster.predict(xgboost.DMatrix(rows), output_margin=True).astype(float)
    )


def train_network(
    scaled: np.ndarray,
    attack: np.ndarray,
    hidden: list[int],
    epochs: int,
    after_each: Callable[[torch.nn.Sequential], None] | None = None,
) -> torch.nn.Sequential:
    inputs = torch.tensor(scaled, dtype=torch.float32)
    target = torch.tensor(attack, dtype=torch.float32)
    torch.manual_seed(SEED)
    layers: list[torch.nn.Module] = []
    width = scaled.shape[1]
    for size in hidden:
        layers += [torch.nn.Linear(width, size), torch.nn.ReLU(), torch.nn.Dropout(0.1)]
        width = size
    network = torch.nn.Sequential(*layers, torch.nn.Linear(width, 1))
    if parameters(network) >= MAX_WEIGHTS:
        raise ValueError(f"The network must have fewer than {MAX_WEIGHTS} weights.")
    optimiser = torch.optim.AdamW(network.parameters(), lr=1e-3, weight_decay=1e-2)
    for _ in range(epochs):
        for batch in torch.randperm(len(inputs)).split(128):
            optimiser.zero_grad()
            loss = torch.nn.functional.binary_cross_entropy_with_logits(
                network(inputs[batch])[:, 0], target[batch]
            )
            loss.backward()
            optimiser.step()
        if after_each:
            after_each(network.eval())
            network.train()
    return network.eval()


def parameters(network: torch.nn.Module) -> int:
    return sum(p.numel() for p in network.parameters() if p.requires_grad)


def network_scores(network: torch.nn.Module, scaled: np.ndarray) -> np.ndarray:
    with torch.no_grad():
        return network(torch.tensor(scaled, dtype=torch.float32))[:, 0].numpy().astype(float)


def neural_network(x: np.ndarray, attack: np.ndarray, hidden: list[int], epochs: int) -> Fitted:
    mean, spread = scaling(x)
    network = train_network((x - mean) / spread, attack, hidden, epochs)
    linear = [layer for layer in network if isinstance(layer, torch.nn.Linear)]
    saved = {
        "kind": "network",
        "mean": mean.tolist(),
        "spread": spread.tolist(),
        "layers": [
            {"weights": layer.weight.tolist(), "constants": layer.bias.tolist()} for layer in linear
        ],
    }
    return Fitted(saved, lambda rows: network_scores(network, (rows - mean) / spread))


# --- trained without labels -----------------------------------------------------------------


def average_steps(count: np.ndarray) -> np.ndarray:
    """Average steps to separate one of `count` points at random (Liu and others, 2008)."""
    n = np.maximum(count.astype(float), 2)
    steps = 2 * (np.log(n - 1) + np.euler_gamma) - 2 * (n - 1) / n
    return np.select([count <= 1, count == 2], [0.0, 1.0], steps)


def isolation_forest(x: np.ndarray) -> Fitted:
    """Finds unusual sessions. It is never told which ones were attacks."""
    forest = IsolationForest(n_estimators=300, random_state=SEED, n_jobs=1).fit(x)
    trees = []
    for estimator in forest.estimators_:
        tree = estimator.tree_
        depth = np.zeros(tree.node_count)
        for node in range(tree.node_count):  # a parent always comes before its children
            if tree.children_left[node] >= 0:
                depth[[tree.children_left[node], tree.children_right[node]]] = depth[node] + 1
        leaf = tree.children_left < 0
        steps = np.where(leaf, depth + average_steps(tree.n_node_samples), 0.0)
        trees.append(
            {
                "left": tree.children_left.tolist(),
                "right": tree.children_right.tolist(),
                "feature": np.maximum(tree.feature, 0).tolist(),
                "threshold": np.where(leaf, 0.0, tree.threshold).tolist(),
                "steps": steps.tolist(),
            }
        )
    usual = float(average_steps(np.array([forest.max_samples_]))[0])
    return Fitted(
        {"kind": "forest", "usual_steps": usual, "trees": trees},
        lambda rows: -forest.score_samples(rows),
    )


def size(saved: dict[str, Any]) -> dict[str, int]:
    """What was learned, counted from the saved file."""
    if saved["kind"] == "rule":
        return {"parameters": 0}
    if saved["kind"] == "linear":
        return {"parameters": len(saved["weights"]) + 1}
    if saved["kind"] == "network":
        return {"parameters": sum(np.size(l["weights"]) + np.size(l["constants"]) for l in saved["layers"])}
    if saved["kind"] == "forest":
        return {"trees": len(saved["trees"]), "nodes": sum(len(t["left"]) for t in saved["trees"])}
    trees = saved["booster"]["learner"]["gradient_booster"]["model"]["trees"]
    return {"trees": len(trees), "nodes": sum(len(t["left_children"]) for t in trees)}


# --- calibration and the alarm level --------------------------------------------------------


def calibrate(scores: np.ndarray, attack: np.ndarray) -> Calibration:
    # Almost no regularisation, so that the curve follows the data.
    fitted = LogisticRegression(alpha=1e-6, max_iter=1000).fit(scores[:, None], attack)
    return Calibration(float(fitted.coef_[0, 0]), float(fitted.intercept_[0]))


def alarm_level(scores: np.ndarray, attack: np.ndarray, false_alarms: float) -> float:
    """The lowest score such that at most this share of genuine sessions is at or above it."""
    genuine = np.sort(scores[attack == 0])
    for level in np.unique(genuine):
        if (genuine >= level).mean() <= false_alarms:
            return float(level)
    return float(np.nextafter(genuine[-1], np.inf))
