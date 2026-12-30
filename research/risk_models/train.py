"""Train the risk models and freeze everything the final evaluation depends on.

    backend/.venv/bin/python -m research.risk_models.train

Uses the training and validation people only:
1. Settings are chosen by cross-validation inside the training people, keeping each person's
   sessions together. Each model is then trained again on all training people.
2. The validation people give the probability curve and the alarm levels.
3. On the validation people, reply_seconds alone is removed, to show what the timing
   assumption is worth.
Writes models/, frozen/validation*.csv, development.json and protocol.json.
"""

import csv
import hashlib
import json
import platform
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
import sklearn
import torch
import xgboost
from sklearn.metrics import average_precision_score, log_loss
from sklearn.model_selection import GroupKFold

from research.risk_models import data, inference, measures, models

HERE = Path(__file__).parent
FOLDS = 5
FALSE_ALARMS = 0.05  # fixed in advance: at most 1 in 20 genuine sessions may raise an alarm
SHUFFLES = 20

Trainer = Callable[..., models.Fitted]
CHOICES: dict[str, tuple[Trainer, list[dict[str, Any]]]] = {
    "logistic_regression": (
        models.logistic_regression, [{"alpha": a} for a in (1000.0, 100.0, 10.0, 1.0, 0.1)]
    ),
    "xgboost": (
        models.boosted_trees,
        [{"trees": t, "depth": d} for d in (1, 2, 3, 4) for t in (50, 100, 200, 400)],
    ),
    "neural_network": (
        models.neural_network,
        [{"hidden": h, "epochs": e} for h in ([16], [32, 16], [64, 32]) for e in (10, 30, 60)],
    ),
}
PREPROCESSING = {
    "circle": "hour (24) and weekday (7) become a sine and a cosine",
    "log1p": ["days_since_last", "failed_tries_24h", "reply_seconds"],
    "scaling": "mean and spread of the training people; logistic regression and neural network only",
}


def cross_validate(trainer: Trainer, options: dict[str, Any], train: data.Sessions) -> float:
    """Average precision on people the model was not trained on, averaged over the folds."""
    results = []
    for fit, held in GroupKFold(FOLDS).split(train.x, train.attack, train.subject):
        model = trainer(train.x[fit], train.attack[fit], **options)
        results.append(average_precision_score(train.attack[held], model.score(train.x[held])))
    return float(np.mean(results))


def train_all(
    names: list[str], train: data.Sessions, validation: data.Sessions
) -> tuple[dict[str, models.Fitted], dict[str, Any], dict[str, Any]]:
    """The fitted models, their records for the protocol, and every setting that was tried."""
    fitted = {"simple_rule": models.simple_rule(names)}
    settings: dict[str, dict[str, Any]] = {"simple_rule": {"points": ["new_network", "new_country"]}}
    tried: dict[str, Any] = {}
    for name, (trainer, options) in CHOICES.items():
        results = [(cross_validate(trainer, choice, train), choice) for choice in options]
        best = max(results, key=lambda item: item[0])  # the first one, and so the simplest, if tied
        fitted[name] = trainer(train.x, train.attack, **best[1])
        settings[name] = best[1]
        tried[name] = [{**choice, "average_precision": round(value, 4)} for value, choice in results]
    fitted["isolation_forest"] = models.isolation_forest(train.x)  # no labels are passed
    settings["isolation_forest"] = {"trees": 300, "tuned": False}

    genuine = validation.attack == 0
    rule = fitted["simple_rule"].score(validation.x)
    rule_rate = (rule[genuine] >= models.alarm_level(rule, validation.attack, FALSE_ALARMS)).mean()
    records = {}
    for name, model in fitted.items():
        scores = model.score(validation.x)
        curve = models.calibrate(scores, validation.attack)
        records[name] = {
            "features": names,
            "preprocessing": PREPROCESSING,
            "settings": settings[name],
            "seed": models.SEED,
            "trained_with_labels": name in inference.SUPERVISED,
            "size": models.size(model.saved),
            "calibration": {"slope": curve.slope, "constant": curve.constant},
            "alarm_level": models.alarm_level(scores, validation.attack, FALSE_ALARMS),
            "matched_level": models.alarm_level(scores, validation.attack, rule_rate),
        }
    return fitted, records, tried


# --- what the development data shows ------------------------------------------------------


def timing_comparison(
    settings: dict[str, dict[str, Any]], train: list[data.Row], validation: list[data.Row]
) -> dict[str, Any]:
    """Change one input at a time, with the same people, sessions and settings."""
    full = data.INPUT_SETS["all"]
    variants = {
        "full": full,
        "without reply_seconds": tuple(name for name in full if name != "reply_seconds"),
        "with requests_sent added": (*full, "requests_sent"),
    }
    results: dict[str, Any] = {}
    for name, (trainer, _) in CHOICES.items():
        scored = {}
        for label, inputs in variants.items():
            fit, held = data.to_sessions(train, inputs), data.to_sessions(validation, inputs)
            scores = trainer(fit.x, fit.attack, **settings[name]).score(held.x)
            scored[label] = (scores, scores >= models.alarm_level(scores, held.attack, FALSE_ALARMS))
        draws = measures.resamples(held)
        ones = np.ones(len(held.attack))
        whole = measures.Ranking(scored["full"][0], held.attack)
        results[name] = {}
        for label, (scores, alarm) in scored.items():
            ranking = measures.Ranking(scores, held.attack)
            area, precision = ranking(ones)
            results[name][label] = {
                "roc_auc": round(area, 4),
                "pr_auc": round(precision, 4),
                "roc_auc_minus_full": measures.interval([ranking(w)[0] - whole(w)[0] for w in draws]),
                "genuine_flagged": int(alarm[held.attack == 0].sum()),
                "caught": {
                    str(kind): int(alarm[held.scenario == kind].sum())
                    for kind in np.unique(held.scenario[held.attack == 1])
                },
            }
    return results


def importance(fitted: dict[str, models.Fitted], names: list[str], held: data.Sessions) -> dict[str, Any]:
    """How much AUC is lost when one column is shuffled between sessions."""
    source = np.random.default_rng(models.SEED)
    ones = np.ones(len(held.attack))
    results: dict[str, Any] = {}
    for model in inference.SUPERVISED:
        score = fitted[model].score
        whole = measures.Ranking(score(held.x), held.attack)(ones)[0]
        results[model] = {}
        for column, name in enumerate(names):
            lost = []
            for _ in range(SHUFFLES):
                x = held.x.copy()
                x[:, column] = source.permutation(x[:, column])
                lost.append(whole - measures.Ranking(score(x), held.attack)(ones)[0])
            results[model][name] = round(float(np.mean(lost)), 4)
    return results


def learning_curves(settings: dict[str, Any], train: data.Sessions, held: data.Sessions) -> dict[str, Any]:
    """Loss after each round. For showing only: the settings were already chosen."""

    def loss(sessions: data.Sessions, margins: np.ndarray) -> float:
        return round(float(log_loss(sessions.attack, 1 / (1 + np.exp(-margins)))), 5)

    mean, spread = models.scaling(train.x)
    network: dict[str, list[float]] = {"train": [], "validation": []}

    def note(current: torch.nn.Module) -> None:
        for name, part in (("train", train), ("validation", held)):
            network[name].append(loss(part, models.network_scores(current, (part.x - mean) / spread)))

    models.train_network((train.x - mean) / spread, train.attack, **settings["neural_network"], after_each=note)
    booster = xgboost.Booster({"nthread": 1})
    saved = models.boosted_trees(train.x, train.attack, **settings["xgboost"]).saved["booster"]
    booster.load_model(bytearray(json.dumps(saved).encode()))
    trees = {
        name: [
            loss(part, booster.predict(xgboost.DMatrix(part.x), output_margin=True, iteration_range=(0, n)))
            for n in range(1, settings["xgboost"]["trees"] + 1)
        ]
        for name, part in (("train", train), ("validation", held))
    }
    return {"neural_network": network, "xgboost": trees}


# --- freezing -----------------------------------------------------------------------------


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def describe(rows: list[data.Row], eligible: dict[str, int]) -> dict[str, Any]:
    return {
        **eligible,
        "people": len({row["subject_id"] for row in rows}),
        "attacks": sum(row["attack"] == "1" for row in rows),
        "people_sha256": data.digest(row["subject_id"] for row in rows),
        "sessions_sha256": data.digest(row["session_id"] for row in rows),
    }


def main() -> int:
    for folder in (HERE / "models", HERE / "frozen"):
        folder.mkdir(exist_ok=True)
    rows = {split: data.load_rows(split) for split in ("train", "validation")}
    if {r["subject_id"] for r in rows["train"]} & {r["subject_id"] for r in rows["validation"]}:
        raise SystemExit("A person is in both the training and the validation group.")
    artifacts: dict[str, Any] = {}
    development: dict[str, Any] = {"note": "Training and validation people only. Simulated sessions."}
    originals: dict[str, np.ndarray] = {}
    for label, inputs in data.INPUT_SETS.items():
        names = data.feature_names(inputs)
        train, held = (data.to_sessions(rows[split], inputs) for split in ("train", "validation"))
        fitted, artifacts[label], tried = train_all(names, train, held)
        for name, model in fitted.items():
            path = HERE / "models" / inference.file_name(name, label)
            path.write_bytes(inference.encode(model.saved, path.name))
            artifacts[label][name] |= {"file": path.name, "sha256": sha256(path)}
            originals[f"{name}.{label}"] = model.original(held.x)
        development[label] = {
            "settings_tried": tried,
            "learning_curves": learning_curves(
                {name: artifacts[label][name]["settings"] for name in CHOICES}, train, held
            ),
            "auc_lost_when_shuffled": importance(fitted, names, held),
        }
    development["one_input_at_a_time"] = timing_comparison(
        {name: artifacts["all"][name]["settings"] for name in CHOICES}, rows["train"], rows["validation"]
    )
    (HERE / "development.json").write_text(json.dumps(development, indent=1) + "\n")
    data.freeze(rows["validation"], HERE / "frozen" / "validation.csv")
    with (HERE / "frozen" / "validation_scores.csv").open("w", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["session_id", *originals])
        columns = [[repr(float(v)) for v in values] for values in originals.values()]
        writer.writerows(zip([r["session_id"] for r in rows["validation"]], *columns, strict=True))

    people = sorted({(split, row["subject_id"]) for split in rows for row in rows[split]})
    text = "\n".join(["split,subject_id", *(",".join(pair) for pair in people)]) + "\n"
    (HERE / "frozen" / "people.csv").write_text(text)

    summary = json.loads((data.SIMULATION / "simulation_summary.json").read_text())
    protocol = {
        "note": "Fixed before the final evaluation. Trained on simulated sessions.",
        "positive_class": data.POSITIVE_CLASS,
        "eligible": "sessions that passed every compulsory check, return visits only",
        "alarm_rule": f"lowest level with at most {FALSE_ALARMS:.0%} of genuine validation sessions flagged",
        "matched_rule": "same, but at most the simple rule's own validation false alarm rate",
        "calibration_method": "Platt scaling on the validation people",
        "selection_method": f"best mean average precision over {FOLDS} folds of the training people, by person",
        "class_imbalance": "no reweighting, so that probabilities stay meaningful; the alarm level sets the trade-off",
        "splits": {split: describe(rows[split], data.count_eligible(split)) for split in rows},
        "data": {
            "simulation_seed": summary["seed"],
            **{name: summary["sha256"][name] for name in ("sessions.csv", "labels.csv")},
            "login_features.csv": sha256(data.SIMULATION / "data" / "login_features.csv"),
        },
        "artifacts": artifacts,
        "frozen_files": {
            name: sha256(HERE / name)
            for name in (
                "development.json", "frozen/people.csv", "frozen/validation.csv", "frozen/validation_scores.csv",
            )
        },
        "seeds": {"models": models.SEED, "resampling": 0},
        "versions": {
            "python": platform.python_version(), "numpy": np.__version__,
            "scikit-learn": sklearn.__version__, "xgboost": xgboost.__version__,
            "torch": torch.__version__, "machine": platform.machine(),
        },
    }
    (HERE / "protocol.json").write_text(json.dumps(protocol, indent=1) + "\n")
    inference.verify()
    for label, records in artifacts.items():
        for name, record in records.items():
            print(f"{label:8} {name:20} {record['settings']} {record['size']} {record['sha256'][:12]}")
    print("protocol", inference.fingerprint())
    return 0


if __name__ == "__main__":
    sys.exit(main())
