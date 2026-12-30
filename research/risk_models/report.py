"""Make the Phase 8 report from the frozen files. Nothing is trained.

    backend/.venv/bin/python -m research.risk_models.report           # write the report
    backend/.venv/bin/python -m research.risk_models.report --check   # only compare the numbers

Needs neither the login data nor the simulator: the frozen validation and test sessions are
in frozen/. The real-login results and the timings are shown as they were recorded.
Writes metrics.json, comparison.csv, TABLES.md and the plots to research/results/risk_models/.
"""

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any

from research.risk_models import data, inference, measures

OUTPUT = Path(__file__).parents[1] / "results" / "risk_models"
NAMES = {
    "simple_rule": "Simple rule",
    "logistic_regression": "Logistic regression",
    "xgboost": "XGBoost",
    "neural_network": "Neural network",
    "isolation_forest": "Isolation forest",
}
COMPARED = ("simple_rule", *inference.SUPERVISED)


def score_all(
    protocol: dict[str, Any], label: str, sessions: data.Sessions, calibrated: bool = True
) -> dict[str, measures.Scored]:
    scored = {}
    for name in inference.MODELS:
        pipeline = inference.load(protocol, name, label)
        scores = pipeline.score(sessions.x)
        chance = pipeline.probability(scores) if calibrated else None
        scored[name] = measures.Scored(scores, chance, pipeline.alarm_level, pipeline.matched_level)
    return scored


def compute(protocol: dict[str, Any]) -> dict[str, Any]:
    results: dict[str, Any] = {"protocol_sha256": inference.fingerprint()}
    for split in ("validation", "test"):
        rows = data.read_frozen(split)
        results[split] = {
            "sessions": len(rows),
            "attacks": sum(row["attack"] == "1" for row in rows),
            "genuine": sum(row["attack"] == "0" for row in rows),
            "people": len({row["subject_id"] for row in rows}),
        }
        for label, inputs in data.INPUT_SETS.items():
            sessions = data.to_sessions(rows, inputs)
            results[split][label] = measures.measure(score_all(protocol, label, sessions), sessions)
    return results


def check_test_sessions(openings: list[dict[str, Any]]) -> None:
    """The frozen test sessions must be those of the last completed opening."""
    completed = [o for o in openings if o["status"] == "completed" and "sessions_sha256" in o]
    rows = data.read_frozen("test")
    if not completed or completed[-1]["sessions_sha256"] != data.digest(r["session_id"] for r in rows):
        raise SystemExit("frozen/test.csv does not belong to the last completed evaluation.")
    if completed[-1]["protocol_sha256"] != inference.fingerprint():
        raise SystemExit("The last completed evaluation used another protocol.")


# --- tables -------------------------------------------------------------------------------


def percent(part: dict[str, Any]) -> str:
    low, high = part["interval"]
    mark = " *" if part["sparse"] else ""
    return f"{part['flagged']} of {part['of']}, {part['share']:.1%} ({low:.1%} to {high:.1%}){mark}"


def table(results: dict[str, Any], names: tuple[str, ...], level: str) -> list[str]:
    kinds = list(next(iter(results.values()))[level]["caught_by_scenario"])
    head = ["Model", "False alarms per 100 genuine sessions", *[f"{k.replace('_', ' ').capitalize()} caught" for k in kinds]]
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for name in names:
        r = results[name][level]
        false = r["false_alarms"]
        low, high = false["interval"]
        cells = [
            NAMES[name],
            f"{100 * false['share']:.1f} ({100 * low:.1f} to {100 * high:.1f}); {false['flagged']} of {false['of']}",
            *[percent(r["caught_by_scenario"][kind]) for kind in kinds],
        ]
        lines.append("| " + " | ".join(cells) + " |")
    return lines


def quality(results: dict[str, Any], names: tuple[str, ...]) -> list[str]:
    lines = [
        "| Model | ROC-AUC | PR-AUC | Brier | Accuracy | Precision | Recall | F1 | Caught / missed / false alarm / passed |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for name in names:
        r, at = results[name], results[name]["at_5_percent"]
        ranges = [f"{r[m]['value']:.3f} ({r[m]['interval'][0]:.3f} to {r[m]['interval'][1]:.3f})" for m in ("roc_auc", "pr_auc")]
        cells = [
            NAMES[name], *ranges, f"{r['brier']:.4f}" if "brier" in r else "not calibrated",
            *[f"{at[m]:.3f}" for m in ("accuracy", "precision", "recall", "f1")],
            " / ".join(str(v) for v in at["confusion"].values()),
        ]
        lines.append("| " + " | ".join(cells) + " |")
    return lines


def tables(metrics: dict[str, Any], real: dict[str, Any], latency: dict[str, Any], development: dict[str, Any]) -> str:
    test = metrics["test"]
    out = [
        "# Phase 8 tables", "",
        "Made by `report.py`; do not edit. `*` marks a group with fewer than "
        f"{measures.SPARSE} cases. Ranges are 95% intervals from drawing whole people "
        f"{measures.RESAMPLES:,} times. Positive class: {data.POSITIVE_CLASS}.", "",
        "Both alarm levels were chosen on validation labels and applied unchanged. The second was added after "
        "the test people had been used for earlier runs. Counts are sessions, not people.", "",
        "# A. Simulated records-desk sessions", "",
        f"Test people: {test['people']} people, {test['sessions']:,} scored sessions, "
        f"{test['attacks']} attacks, {test['genuine']:,} genuine.", "",
    ]
    for label, title in (("all", "All inputs"), ("context", "Without reply time")):
        out += [f"## {title}: at the 5% validation budget", "", *table(test[label], COMPARED, "at_5_percent"), ""]
        out += [*quality(test[label], COMPARED), ""]
        out += [f"## {title}: at the simple rule's own false alarm rate", ""]
        out += [*table(test[label], COMPARED, "at_the_rules_rate"), ""]
    out += ["## Difference from the simple rule, same sessions", ""]
    out += ["| Inputs | Model | Level | Extra attacks caught | Extra genuine flagged | Change in share caught | Change in ROC-AUC |", "|---|---|---|---|---|---|---|"]
    for label in data.INPUT_SETS:
        for name in inference.SUPERVISED:
            d = test[label][name]["minus_simple_rule"]
            for level, title in (("at_5_percent", "5% budget"), ("at_the_rules_rate", "rule's rate")):
                low, high = d[level]["caught_share_interval"]
                out.append(
                    f"| {label} | {NAMES[name]} | {title} | {d[level]['extra_attacks_caught']:+d} | "
                    f"{d[level]['extra_genuine_flagged']:+d} | {low:+.1%} to {high:+.1%} | "
                    f"{d['roc_auc'][0]:+.3f} to {d['roc_auc'][1]:+.3f} |"
                )
    out += ["", "## What the timing assumption is worth: validation people, same settings", ""]
    out += ["| Model | Inputs | ROC-AUC | Change from full | PR-AUC | Borrowed caught | Relayed caught | Genuine flagged |", "|---|---|---|---|---|---|---|---|"]
    for name, variants in development["one_input_at_a_time"].items():
        for label, r in variants.items():
            low, high = r["roc_auc_minus_full"]
            change = "" if label == "full" else f"{low:+.3f} to {high:+.3f}"
            out.append(
                f"| {NAMES[name]} | {label} | {r['roc_auc']:.3f} | {change} | {r['pr_auc']:.3f} | "
                f"{r['caught']['borrowed_wallet']} | {r['caught']['relayed_request']} | {r['genuine_flagged']} |"
            )
    out += ["", "# B. Isolation forest, trained without labels", ""]
    for label, title in (("all", "all inputs"), ("context", "without reply time")):
        out += [f"Simulated test sessions, {title}:", ""]
        out += [*table(test[label], ("isolation_forest",), "at_5_percent"), "", *quality(test[label], ("isolation_forest",)), ""]
    out += [
        "# C. Real website logins, not desk visits", "",
        f"{real['users']:,} users of the public login data that the simulator never used. Models without "
        "reply time, trained on simulated sessions only. As recorded by `evaluate.py`.", "",
        *table(real["models"], inference.MODELS, "at_5_percent"), "", *quality(real["models"], inference.MODELS), "",
        "# D. Time on this computer", "",
        f"{latency['processor']}, one thread. Timed: {latency['timed']}.", "",
        f"| Model | One session: median (P95) | {latency['batch_sizes']['one_batch']:,} sessions at once: median (P95) |",
        "|---|---|---|",
    ]
    for name, r in latency["models"].items():
        one, many = r["one_session"], r["one_batch"]
        out.append(
            f"| {NAMES[name]} | {one['median_ms']:.3f} ms ({one['p95_ms']:.3f}) | "
            f"{many['median_ms']:.2f} ms ({many['p95_ms']:.2f}) |"
        )
    return "\n".join(out) + "\n"


def comparison(metrics: dict[str, Any], path: Path) -> None:
    fields = [
        "split", "inputs", "model", "trained_with_labels", "sessions", "attacks", "genuine", "level",
        "false_alarms_per_100_genuine", "borrowed_wallet_caught", "borrowed_wallet_total",
        "relayed_request_caught", "relayed_request_total", "accuracy", "precision", "recall", "f1",
        "roc_auc", "roc_auc_low", "roc_auc_high", "pr_auc", "pr_auc_low", "pr_auc_high", "brier",
        "calibration_error",
    ]
    with path.open("w", newline="") as file:
        writer = csv.DictWriter(file, fields, lineterminator="\n")
        writer.writeheader()
        for split in ("validation", "test"):
            for label in data.INPUT_SETS:
                for name, r in metrics[split][label].items():
                    for level in ("at_5_percent", "at_the_rules_rate"):
                        at = r[level]
                        row = {
                            "split": split, "inputs": label, "model": name, "level": level,
                            "trained_with_labels": name in inference.SUPERVISED,
                            **{k: metrics[split][k] for k in ("sessions", "attacks", "genuine")},
                            "false_alarms_per_100_genuine": round(100 * at["false_alarms"]["share"], 2),
                            **{k: at[k] for k in ("accuracy", "precision", "recall", "f1")},
                            "brier": r["brier"], "calibration_error": r["calibration_error"],
                        }
                        for kind, part in at["caught_by_scenario"].items():
                            row |= {f"{kind}_caught": part["flagged"], f"{kind}_total": part["of"]}
                        for m in ("roc_auc", "pr_auc"):
                            row |= {m: r[m]["value"], f"{m}_low": r[m]["interval"][0], f"{m}_high": r[m]["interval"][1]}
                        writer.writerow(row)


# --- plots --------------------------------------------------------------------------------

INK, QUIET, GRID, BLUE, ORANGE = "#191919", "#666666", "#ececec", "#257de0", "#f47230"


def tidy(axis: Any, title: str) -> None:
    axis.set_title(title, color=INK, fontsize=11, loc="left")
    axis.tick_params(colors=QUIET, length=0)
    for side in axis.spines.values():
        side.set_visible(False)
    axis.grid(color=GRID, linewidth=0.8)
    axis.set_axisbelow(True)


def plots(metrics: dict[str, Any], development: dict[str, Any], folder: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    def save(figure: Any, name: str) -> None:
        figure.savefig(folder / name, dpi=150, facecolor="white", metadata={"Software": None})
        plt.close(figure)

    def calibration(names: tuple[str, ...], file: str) -> None:
        titles = {"all": "all inputs", "context": "without reply time"}
        lines, columns = (2, len(names)) if len(names) > 1 else (1, 2)
        figure, axes = plt.subplots(
            lines, columns, figsize=(2.9 * columns + 0.6, 3.1 * lines), sharex=True, sharey=True,
            squeeze=False, layout="constrained",
        )
        for line, label in zip(axes.reshape(2, len(names)), data.INPUT_SETS, strict=True):
            for axis, name in zip(line, names, strict=True):
                result = metrics["test"][label][name]
                parts = result["calibration_groups"]
                axis.plot([0, 0.5], [0, 0.5], color="#c8c8c8", linewidth=1, zorder=1)
                axis.plot(
                    [p["predicted"] for p in parts], [p["observed"] for p in parts], color=BLUE,
                    linewidth=2, marker="o", markersize=7, markeredgecolor="white", zorder=2,
                )
                tidy(axis, f"{NAMES[name]},\n{titles[label]}")
                axis.set(xlim=(-0.01, 0.51), ylim=(-0.01, 0.51), aspect="equal")
                axis.set_xticks((0, 0.25, 0.5), ("0%", "25%", "50%"))
                axis.set_yticks((0, 0.25, 0.5), ("0%", "25%", "50%"))
                axis.text(
                    0.97, 0.05, f"average gap {result['calibration_error']:.3f}", color=QUIET,
                    fontsize=9, ha="right", transform=axis.transAxes,
                )
        figure.supylabel("Really attacks", color=QUIET, fontsize=10)
        figure.supxlabel(
            "Predicted chance of an attack\nSimulated test sessions, up to ten groups. Grey line: perfect.",
            color=QUIET, fontsize=10,
        )
        save(figure, file)

    calibration(COMPARED, "calibration.png")
    calibration(("isolation_forest",), "calibration_isolation_forest.png")

    figure, axes = plt.subplots(1, 2, figsize=(9, 3.6), layout="constrained")
    for axis, (name, unit) in zip(axes, (("neural_network", "Passes over the data"), ("xgboost", "Trees")), strict=True):
        curves = development["all"]["learning_curves"][name]
        for part, color in (("train", BLUE), ("validation", ORANGE)):
            values = curves[part]
            axis.plot(range(1, len(values) + 1), values, color=color, linewidth=2, label=f"{part.capitalize()} people")
        tidy(axis, NAMES[name])
        axis.set_xlabel(unit, color=QUIET)
    axes[0].set_ylabel("Loss (lower is better)", color=QUIET)
    axes[1].legend(frameon=False, labelcolor=QUIET)
    save(figure, "training_curves.png")

    shuffled = development["all"]["auc_lost_when_shuffled"]
    order = sorted(next(iter(shuffled.values())), key=lambda n: sum(m[n] for m in shuffled.values()))
    figure, axes = plt.subplots(1, len(shuffled), figsize=(11, 3.8), sharex=True, sharey=True, layout="constrained")
    for axis, (name, lost) in zip(axes, shuffled.items(), strict=True):
        axis.barh(order, [lost[n] for n in order], color=BLUE, height=0.6)
        tidy(axis, NAMES[name])
        axis.grid(axis="y", visible=False)
    figure.supxlabel("ROC-AUC lost when one input is shuffled. Simulated validation sessions.", color=QUIET, fontsize=10)
    save(figure, "feature_importance.png")


# --- the command --------------------------------------------------------------------------


def differences(old: Any, new: Any, where: str = "") -> list[str]:
    """Where two results differ by more than rounding."""
    if isinstance(old, dict) and isinstance(new, dict) and old.keys() == new.keys():
        return [d for key in old for d in differences(old[key], new[key], f"{where}/{key}")]
    if isinstance(old, list) and isinstance(new, list) and len(old) == len(new):
        return [d for n, pair in enumerate(zip(old, new, strict=True)) for d in differences(*pair, f"{where}/{n}")]
    if isinstance(old, float) and isinstance(new, (int, float)):
        return [] if abs(old - new) <= 2e-4 else [f"{where}: {old} is now {new}"]
    return [] if old == new else [f"{where}: {old} is now {new}"]


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Make the Phase 8 report from the frozen files.")
    parser.add_argument("--check", action="store_true", help="compare with the saved numbers, write nothing")
    chosen = parser.parse_args(arguments)
    protocol = inference.verify()
    check_test_sessions(json.loads((OUTPUT / "openings.json").read_text()))
    metrics = compute(protocol)
    if chosen.check:
        found = differences(json.loads((OUTPUT / "metrics.json").read_text()), metrics)
        if found:
            raise SystemExit("The report does not match the frozen files: " + "; ".join(found[:5]))
        print("Every number matches the saved report.")
        return 0
    real, latency, development = (
        json.loads(path.read_text())
        for path in (OUTPUT / "real_logins.json", OUTPUT / "latency.json", Path(__file__).parent / "development.json")
    )
    (OUTPUT / "metrics.json").write_text(json.dumps(metrics, indent=1) + "\n")
    comparison(metrics, OUTPUT / "comparison.csv")
    (OUTPUT / "TABLES.md").write_text(tables(metrics, real, latency, development))
    plots(metrics, development, OUTPUT)
    print(f"Report written to {OUTPUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
