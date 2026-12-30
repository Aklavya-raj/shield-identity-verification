"""How well scores separate attacks from genuine sessions, with intervals that keep people whole."""

from dataclasses import dataclass
from typing import Any

import numpy as np

from research.risk_models.data import Sessions

RESAMPLES = 1000
SPARSE = 50  # fewer cases than this are marked as sparse


class Ranking:
    """Area under the ROC curve and average precision (PR-AUC), quickly, for many weightings."""

    def __init__(self, scores: np.ndarray, attack: np.ndarray) -> None:
        self.values, self.place = np.unique(scores, return_inverse=True)
        self.attack = attack

    def __call__(self, weights: np.ndarray) -> tuple[float, float]:
        size = len(self.values)
        attacks = np.bincount(self.place, weights * self.attack, size)[::-1]  # highest score first
        genuine = np.bincount(self.place, weights * (1 - self.attack), size)[::-1]
        found, alarms = attacks.cumsum(), genuine.cumsum()
        total, others = found[-1], alarms[-1]
        area = float((attacks * (others - alarms + genuine / 2)).sum() / (total * others))
        flagged = np.maximum(found + alarms, 1e-12)
        return area, float((attacks / total * found / flagged).sum())


def resamples(sessions: Sessions, seed: int = 0) -> list[np.ndarray]:
    """Draw whole people with replacement, because one person's sessions are alike."""
    people, place = np.unique(sessions.subject, return_inverse=True)
    source = np.random.default_rng(seed)
    drawn: list[np.ndarray] = []
    while len(drawn) < RESAMPLES:
        weights = np.bincount(source.integers(len(people), size=len(people)), minlength=len(people))
        rows = weights[place].astype(float)
        if (rows * sessions.attack).sum() > 0:
            drawn.append(rows)
    return drawn


def interval(values: list[float]) -> list[float]:
    return [round(float(v), 4) for v in np.percentile(values, [2.5, 97.5])]


def groups(chance: np.ndarray, attack: np.ndarray, count: int = 10) -> list[dict[str, float]]:
    """Sessions in groups of similar predicted probability, about equally large."""
    edges = np.unique(np.quantile(chance, np.linspace(0, 1, count + 1)[1:-1]))
    place = np.searchsorted(edges, chance, side="right")
    return [
        {
            "sessions": int((place == p).sum()),
            "predicted": round(float(chance[place == p].mean()), 4),
            "observed": round(float(attack[place == p].mean()), 4),
        }
        for p in np.unique(place)
    ]


def calibration_error(parts: list[dict[str, float]]) -> float:
    total = sum(p["sessions"] for p in parts)
    return sum(p["sessions"] * abs(p["predicted"] - p["observed"]) for p in parts) / total


@dataclass(frozen=True)
class Scored:
    """One model's scores, and the alarm levels fixed on the validation people."""

    scores: np.ndarray
    chance: np.ndarray | None
    alarm_level: float
    matched_level: float


def share(alarm: np.ndarray, rows: np.ndarray, sessions: Sessions, draws: list[np.ndarray]) -> dict[str, Any]:
    count = int(rows.sum())
    return {
        "flagged": int(alarm[rows].sum()),
        "of": count,
        "people": len(set(sessions.subject[rows].tolist())),
        "share": round(float(alarm[rows].mean()), 4),
        "interval": interval(
            [float(w[rows] @ alarm[rows] / w[rows].sum()) for w in draws if w[rows].sum() > 0]
        ),
        "sparse": count < SPARSE,
    }


def at_level(level: float, scored: Scored, sessions: Sessions, draws: list[np.ndarray]) -> dict[str, Any]:
    """Everything that depends on when the alarm is raised."""
    alarm = scored.scores >= level
    attack = sessions.attack == 1
    tp, fn = int((alarm & attack).sum()), int((~alarm & attack).sum())
    fp, tn = int((alarm & ~attack).sum()), int((~alarm & ~attack).sum())
    precision, recall = tp / (tp + fp) if tp + fp else 0.0, tp / (tp + fn)
    kinds = np.unique(sessions.scenario[attack])
    return {
        "level": level,
        "confusion": {"attack_flagged": tp, "attack_missed": fn, "genuine_flagged": fp, "genuine_passed": tn},
        "accuracy": round((tp + tn) / len(alarm), 4),
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(2 * precision * recall / (precision + recall), 4) if tp else 0.0,
        "false_alarms": share(alarm, ~attack, sessions, draws),
        "attacks_caught": share(alarm, attack, sessions, draws),
        "caught_by_scenario": {
            str(kind): share(alarm, sessions.scenario == kind, sessions, draws) for kind in kinds
        },
    }


def measure(models: dict[str, Scored], sessions: Sessions) -> dict[str, Any]:
    """All measures for each model, and its paired difference from the simple rule."""
    draws = resamples(sessions)
    ones = np.ones(len(sessions.attack))
    attack = sessions.attack == 1
    ranked = {n: [Ranking(m.scores, sessions.attack)(w) for w in draws] for n, m in models.items()}
    rule = models["simple_rule"]
    results: dict[str, Any] = {}
    for name, model in models.items():
        area, precision = Ranking(model.scores, sessions.attack)(ones)
        result: dict[str, Any] = {
            "roc_auc": {"value": round(area, 4), "interval": interval([r[0] for r in ranked[name]])},
            "pr_auc": {"value": round(precision, 4), "interval": interval([r[1] for r in ranked[name]])},
            "at_5_percent": at_level(model.alarm_level, model, sessions, draws),
            "at_the_rules_rate": at_level(model.matched_level, model, sessions, draws),
        }
        if name != "simple_rule":
            result["minus_simple_rule"] = {
                "roc_auc": interval(
                    [a[0] - b[0] for a, b in zip(ranked[name], ranked["simple_rule"], strict=True)]
                )
            }
            for key, level in (("at_5_percent", model.alarm_level), ("at_the_rules_rate", model.matched_level)):
                extra = (model.scores >= level).astype(float) - (rule.scores >= rule.alarm_level)
                result["minus_simple_rule"][key] = {
                    "extra_attacks_caught": int(extra[attack].sum()),
                    "extra_genuine_flagged": int(extra[~attack].sum()),
                    "caught_share_interval": interval(
                        [float(w[attack] @ extra[attack] / w[attack].sum()) for w in draws]
                    ),
                }
        if model.chance is not None:
            parts = groups(model.chance, sessions.attack)
            result |= {
                "brier": round(float(((model.chance - sessions.attack) ** 2).mean()), 5),
                "calibration_error": round(calibration_error(parts), 4),
                "calibration_groups": parts,
            }
        results[name] = result
    return results
