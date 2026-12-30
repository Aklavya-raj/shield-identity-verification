"""Check the Phase 8 report from saved outputs, without the held-out labels and without training.

    backend/.venv/bin/python -m research.risk_models.review           # check
    backend/.venv/bin/python -m research.risk_models.review --write   # check, and write the trace

Opening the test sessions, the simulator's data or the login data stops the program, and so does
training. Inference is checked on the validation sessions. Test numbers are traced to the saved
metrics.json: they are checked for agreement with each other, not measured again.
Writes headline_trace.csv and HEADLINE_TRACE.md to research/results/risk_models/.
"""

import argparse
import csv
import json
import sys
import tempfile
from pathlib import Path
from typing import Any

import numpy as np

from research.risk_models import data, inference, measures, report

HERE = Path(__file__).parent
CLOSED = {"test.csv", "sessions.csv", "labels.csv", "optional_checks.csv", "login_features.csv"}
POINTS = {
    "at_5_percent": ("5% budget", "alarm_level", "at most 5% of genuine validation sessions flagged"),
    "at_the_rules_rate": (
        "matched", "matched_level", "at most the simple rule's validation false alarms",
    ),
}
FIELDS = (
    "inputs", "model", "operating_point", "threshold", "selected_on", "genuine_flagged", "genuine",
    "attacks_caught", "attacks", "borrowed_caught", "borrowed", "relayed_caught", "relayed",
    "net_genuine_vs_rule", "net_attacks_vs_rule",
)


def close_held_out_files() -> None:
    def watch(event: str, arguments: tuple[Any, ...]) -> None:
        if event == "open" and Path(str(arguments[0])).name in CLOSED:
            raise PermissionError(f"The review may not open {Path(str(arguments[0])).name}.")

    sys.addaudithook(watch)


def trace(protocol: dict[str, Any], metrics: dict[str, Any]) -> list[dict[str, Any]]:
    """One row for each set of inputs, model and operating point, from the saved test counts."""
    rows = []
    for label in data.INPUT_SETS:
        for point, (title, level, selected) in POINTS.items():
            rule = metrics["test"][label]["simple_rule"][point]["confusion"]
            for name in inference.MODELS:
                at = metrics["test"][label][name][point]
                counts, kinds = at["confusion"], at["caught_by_scenario"]
                rows.append(
                    {
                        "inputs": label, "model": name, "operating_point": title,
                        "threshold": protocol["artifacts"][label][name][level], "selected_on": selected,
                        "genuine_flagged": counts["genuine_flagged"],
                        "genuine": counts["genuine_flagged"] + counts["genuine_passed"],
                        "attacks_caught": counts["attack_flagged"],
                        "attacks": counts["attack_flagged"] + counts["attack_missed"],
                        "borrowed_caught": kinds["borrowed_wallet"]["flagged"],
                        "borrowed": kinds["borrowed_wallet"]["of"],
                        "relayed_caught": kinds["relayed_request"]["flagged"],
                        "relayed": kinds["relayed_request"]["of"],
                        "net_genuine_vs_rule": counts["genuine_flagged"] - rule["genuine_flagged"],
                        "net_attacks_vs_rule": counts["attack_flagged"] - rule["attack_flagged"],
                    }
                )
    return rows


def lowest_level(scores: np.ndarray, genuine: np.ndarray, allowed: float) -> float:
    """The threshold rule again, written separately from models.alarm_level."""
    fitting = [s for s in sorted(set(scores[genuine])) if np.count_nonzero(scores[genuine] >= s) <= allowed]
    return fitting[0] if fitting else np.inf


def check_test_counts(protocol: dict[str, Any], metrics: dict[str, Any], rows: list[dict[str, Any]]) -> list[str]:
    """Saved test numbers that disagree with each other or with the frozen thresholds."""
    wrong = []
    test = metrics["test"]
    for row in rows:
        point = next(p for p, (title, _, _) in POINTS.items() if title == row["operating_point"])
        saved = test[row["inputs"]][row["model"]]
        at, where = saved[point], f"{row['model']} ({row['inputs']}, {row['operating_point']})"
        same = [
            (at["level"], row["threshold"]),
            (row["genuine"], test["genuine"]),
            (row["attacks"], test["attacks"]),
            (row["borrowed"] + row["relayed"], row["attacks"]),
            (row["borrowed_caught"] + row["relayed_caught"], row["attacks_caught"]),
            (at["false_alarms"]["flagged"], row["genuine_flagged"]),
            (at["false_alarms"]["share"], round(row["genuine_flagged"] / row["genuine"], 4)),
        ]
        if row["model"] != "simple_rule":
            extra = saved["minus_simple_rule"][point]
            same += [
                (extra["extra_attacks_caught"], row["net_attacks_vs_rule"]),
                (extra["extra_genuine_flagged"], row["net_genuine_vs_rule"]),
            ]
        wrong += [f"{where}: {a} is not {b}" for a, b in same if a != b]
    return wrong


def run_checks(protocol: dict[str, Any], metrics: dict[str, Any], rows: list[dict[str, Any]]) -> list[tuple[str, bool, str]]:
    """Each check as its name, whether it holds, and what was compared."""
    held = data.read_frozen("validation")
    with (data.FROZEN / "validation_scores.csv").open(newline="") as file:
        original = list(csv.DictReader(file))
    latency, real = (json.loads((report.OUTPUT / f"{n}.json").read_text()) for n in ("latency", "real_logins"))
    development = json.loads((HERE / "development.json").read_text())
    openings = json.loads((report.OUTPUT / "openings.json").read_text())
    genuine = np.array([row["attack"] == "0" for row in held])
    results: list[tuple[str, bool, str]] = [
        ("Checksums and manifest", True, f"{sum(map(len, protocol['artifacts'].values()))} models, {len(protocol['frozen_files'])} files")
    ]

    furthest, thresholds, repeated = 0.0, 0, 0
    for label, inputs in data.INPUT_SETS.items():
        sessions = data.to_sessions(held, inputs)
        scored = report.score_all(protocol, label, sessions)
        rule = scored["simple_rule"]
        rule_alarms = np.count_nonzero(rule.scores[genuine] >= rule.alarm_level)
        for name, model in scored.items():
            library = np.array([float(row[f"{name}.{label}"]) for row in original])
            furthest = max(furthest, float(np.abs(library - model.scores).max()))
            for level, allowed in ((model.alarm_level, 0.05 * genuine.sum()), (model.matched_level, rule_alarms)):
                thresholds += bool(np.isclose(lowest_level(model.scores, genuine, allowed), level, atol=1e-9))
        repeated += not report.differences(metrics["validation"][label], measures.measure(scored, sessions))
    results += [
        ("Saved models give the original scores (validation)", furthest < 1e-5, f"largest difference {furthest:.1e}"),
        ("Thresholds follow from validation labels", thresholds == 20, f"{thresholds} of 20"),
        ("Validation metrics repeat", repeated == 2, f"{repeated} of 2 input sets"),
    ]

    wrong = check_test_counts(protocol, metrics, rows)
    results.append(("Saved test counts agree with each other", not wrong, "; ".join(wrong[:3]) or f"{len(rows)} rows"))
    with tempfile.TemporaryDirectory() as folder:
        report.comparison(metrics, Path(folder) / "comparison.csv")
        same = (Path(folder) / "comparison.csv").read_bytes() == (report.OUTPUT / "comparison.csv").read_bytes()
    results += [
        ("comparison.csv repeats from metrics.json", same, "byte for byte"),
        (
            "TABLES.md repeats from the saved outputs",
            report.tables(metrics, real, latency, development) == (report.OUTPUT / "TABLES.md").read_text(),
            "character for character",
        ),
    ]

    people = {s: {r["subject_id"] for r in data.read_frozen("people") if r["split"] == s} for s in ("train", "validation")}
    match = all(data.digest(people[s]) == protocol["splits"][s]["people_sha256"] for s in people)
    match &= data.digest(r["session_id"] for r in held) == protocol["splits"]["validation"]["sessions_sha256"]
    results.append(("Split identifiers, training and validation", match and not people["train"] & people["validation"], f"{len(people['train'])} and {len(people['validation'])} people"))

    full, context = (data.feature_names(data.INPUT_SETS[s]) for s in ("all", "context"))
    results.append(("The input sets differ only by reply_seconds", [n for n in full if n != "reply_seconds"] == context, f"{len(full)} and {len(context)} features, same order"))
    counts = {}
    for label in data.INPUT_SETS:
        record = protocol["artifacts"][label]["neural_network"]
        saved = inference.decode((HERE / "models" / record["file"]).read_bytes(), record["file"])
        counts[label] = sum(np.size(part) for layer in saved["layers"] for part in layer.values())
        counts[label] *= counts[label] == record["size"]["parameters"]
    results.append(("Neural network parameters, counted in the files", all(counts.values()), f"{counts['all']} and {counts['context']}"))
    results.append(("Latency record", latency["batch_sizes"] == {"one_session": 1, "one_batch": len(held)} and latency["protocol_sha256"] == inference.fingerprint(), f"milliseconds; batches of 1 and {len(held)} validation sessions"))
    last = openings[-1]
    results.append(("Last opening used this protocol", last["status"] == "completed" and last["protocol_sha256"] == inference.fingerprint() == metrics["protocol_sha256"], f"opening {len(openings)}, {last['opened']}"))

    # Only logistic regression kept the same settings in both saved sets, so only its row of the
    # comparison that removes reply_seconds can be repeated without training.
    settings = {s: protocol["artifacts"][s]["logistic_regression"]["settings"] for s in data.INPUT_SETS}
    saved_row = development["one_input_at_a_time"]["logistic_regression"]["without reply_seconds"]
    again = metrics["validation"]["context"]["logistic_regression"]
    results.append((
        "Timing comparison repeats, logistic regression only",
        settings["all"] == settings["context"]
        and saved_row["roc_auc"] == again["roc_auc"]["value"]
        and saved_row["genuine_flagged"] == again["at_5_percent"]["confusion"]["genuine_flagged"]
        and all(saved_row["caught"][k] == p["flagged"] for k, p in again["at_5_percent"]["caught_by_scenario"].items()),
        f"ROC-AUC {saved_row['roc_auc']}; XGBoost and the network would need training",
    ))
    return results


def as_markdown(rows: list[dict[str, Any]]) -> str:
    out = [
        "# Headline numbers, one row at a time", "",
        "Made by `review.py` from `protocol.json` and `metrics.json`; do not edit. Simulated test sessions. "
        "Every threshold was selected on validation labels and applied unchanged. 5% is a ceiling on the "
        "validation sessions, not a promise about new ones.", "",
        "**The matched thresholds were frozen before the final run, but that comparison was added after the "
        "test people had been used for earlier runs.**", "",
        "Differences are net: attacks caught by the model but not the rule, minus the reverse. The saved "
        "outputs do not hold the two parts separately. Counts are sessions, not people.",
    ]
    for label, title in (("all", "All inputs"), ("context", "Without reply time")):
        for chosen, heading in ((report.COMPARED, title), (("isolation_forest",), f"{title}: isolation forest, trained without labels")):
            out += ["", f"## {heading}", ""]
            out += ["| Model | Operating point | Threshold (score) | Genuine flagged | Attacks caught | Borrowed | Relayed | Net genuine vs rule | Net attacks vs rule |", "|---|---|---|---|---|---|---|---|---|"]
            for r in rows:
                if r["inputs"] == label and r["model"] in chosen:
                    out.append(
                        f"| {report.NAMES[r['model']]} | {r['operating_point']} | {r['threshold']:.4f} | "
                        f"{r['genuine_flagged']} of {r['genuine']:,} | {r['attacks_caught']} of {r['attacks']} | "
                        f"{r['borrowed_caught']} of {r['borrowed']} | {r['relayed_caught']} of {r['relayed']} | "
                        f"{r['net_genuine_vs_rule']:+d} | {r['net_attacks_vs_rule']:+d} |"
                    )
    out += ["", "**Selection.** " + " ".join(f"*{t}*: lowest score with {s}." for t, _, s in POINTS.values())]
    return "\n".join(out) + "\n"


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check the Phase 8 report without the held-out labels.")
    parser.add_argument("--write", action="store_true", help="also write the headline trace")
    chosen = parser.parse_args(arguments)
    close_held_out_files()
    protocol = inference.verify()
    metrics = json.loads((report.OUTPUT / "metrics.json").read_text())
    rows = trace(protocol, metrics)
    results = run_checks(protocol, metrics, rows)
    for name, holds, detail in results:
        print(f"{'ok  ' if holds else 'FAIL'}  {name}: {detail}")
    if not all(holds for _, holds, _ in results):
        return 1
    if chosen.write:
        with (report.OUTPUT / "headline_trace.csv").open("w", newline="") as file:
            writer = csv.DictWriter(file, FIELDS, lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        (report.OUTPUT / "HEADLINE_TRACE.md").write_text(as_markdown(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
