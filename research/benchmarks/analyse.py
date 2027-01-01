"""Turn the raw measurements into tables, plots and a simple timing model.

    backend/.venv/bin/python -m research.benchmarks.analyse           # writes the results
    backend/.venv/bin/python -m research.benchmarks.analyse --check   # repeats and compares

Uses only raw/. Measures nothing, so it gives the same answer each time.
"""

import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from sklearn.linear_model import QuantileRegressor

from research.benchmarks.run import RAW

RESULTS = Path(__file__).parents[1] / "results" / "benchmarks"
# Whole runs are held out, fixed before the measurements were taken.
TRAINING_RUNS = 5
QUANTILES = (0.5, 0.95)
MIN_TRIALS = 100  # fewer than this cannot support a 95th percentile
SIGNED_CREDENTIAL = 7_300

NAMES = {
    "session": "Whole session, required checks only",
    "session_with_advice": "Whole session, with advice",
    "session_with_photo": "Whole session, with a face photo",
    "request_start_session": "Start a session",
    "request_challenge": "Send the challenge",
    "request_advice": "Suggest a check",
    "request_decision": "Decide",
    "request_decision_with_photo": "Decide, with a face photo",
    "wallet_signing_js": "Wallet signs the request (JavaScript)",
    "credential_signing": "Issuer signs a credential",
    "credential_signature_check": "Check the issuer's signature",
    "credential_full_check": "All seven credential checks, with the register",
    "holder_verification": "Check the holder's proof",
    "key_seal_python": "ML-KEM-768: lock a message (Python)",
    "key_open_python": "ML-KEM-768: open a message (Python)",
    "key_seal_js": "ML-KEM-768: lock a message (JavaScript)",
    "key_open_js": "ML-KEM-768: open a message (JavaScript)",
    "face_reading": "Read a face from a photo",
    "face_embedding_only": "Face model alone",
    "policy_evaluation": "Policy decides",
    "policy_proof_at_start": "Prove the policy (once, at start-up)",
    "check_ranking": "Rank the optional checks",
    "risk_simple_rule": "Risk: simple rule",
    "risk_logistic_regression": "Risk: logistic regression",
    "risk_xgboost": "Risk: XGBoost",
    "risk_neural_network": "Risk: neural network",
    "risk_isolation_forest": "Risk: isolation forest",
}
GROUPS = (
    ("Whole sessions, without any person", ("session", "session_with_advice", "session_with_photo")),
    (
        "Requests to the local service, and the wallet",
        ("request_start_session", "request_challenge", "wallet_signing_js", "request_decision",
         "request_decision_with_photo", "request_advice"),
    ),
    (
        "Signatures and keys",
        ("credential_signing", "credential_signature_check", "credential_full_check", "holder_verification",
         "key_seal_python", "key_open_python", "key_seal_js", "key_open_js"),
    ),
    ("Face check", ("face_reading", "face_embedding_only")),
    (
        "Policy, ranking and risk models",
        ("policy_evaluation", "policy_proof_at_start", "check_ranking", "risk_simple_rule",
         "risk_logistic_regression", "risk_xgboost", "risk_neural_network", "risk_isolation_forest"),
    ),
)
# The size shown where one is needed: a signed credential, and a photo as the page sends it.
SHOWN_SIZE = {
    **dict.fromkeys(("key_seal_python", "key_open_python", "key_seal_js", "key_open_js"), SIGNED_CREDENTIAL),
    **dict.fromkeys(("session_with_photo", "request_decision_with_photo", "face_reading"), 640),
    "face_embedding_only": 112,
}

Times = dict[tuple[str, int], dict[int, list[float]]]  # by operation and size, then by run


def read(folder: Path = RAW) -> tuple[Times, int, int]:
    """Measured trials that gave the right answer, and how many trials and failures there were."""
    times: Times = defaultdict(lambda: defaultdict(list))
    trials = failures = 0
    with (folder / "timings.csv").open(newline="") as file:
        for row in csv.DictReader(file):
            if row["warm_up"] == "1":
                continue
            trials += 1
            if row["ok"] != "1":
                failures += 1
                continue
            times[row["operation"], int(row["size"])][int(row["run"])].append(float(row["ms"]))
    return times, trials, failures


def describe(by_run: dict[int, list[float]]) -> dict:
    values = np.concatenate([by_run[run] for run in sorted(by_run)])
    medians = [float(np.median(v)) for v in by_run.values()]
    enough = len(values) >= MIN_TRIALS
    return {
        "trials": len(values),
        "runs": len(by_run),
        "median_ms": round(float(np.median(values)), 4),
        "mean_ms": round(float(values.mean()), 4),
        "p95_ms": round(float(np.percentile(values, 95)), 4) if enough else None,
        "run_medians_ms": [round(min(medians), 4), round(max(medians), 4)],
    }


# --- the timing model -----------------------------------------------------------------------


def loss(actual: np.ndarray, predicted: np.ndarray, quantile: float) -> float:
    """Pinball loss in milliseconds: lower is better for this percentile."""
    gap = actual - predicted
    return float(np.mean(np.maximum(quantile * gap, (quantile - 1) * gap)))


def timing_model(times: Times) -> dict:
    """Predict the median and 95th percentile from the size of the input, for each operation.

    Two simpler guesses are compared on the held-out runs: one number for the operation, and
    one number for each size.
    """
    sized = sorted({name for name, _ in times if len({s for n, s in times if n == name}) > 1})
    results = {}
    for name in sized:
        sizes = sorted(s for n, s in times if n == name)
        rows = [(s, run, ms) for s in sizes for run, values in times[name, s].items() for ms in values]
        size, run, ms = (np.array(column) for column in zip(*rows, strict=True))
        train, held = run <= TRAINING_RUNS, run > TRAINING_RUNS
        if train.sum() < MIN_TRIALS or held.sum() < MIN_TRIALS:
            continue
        scale = size.max()
        results[name] = {"training_trials": int(train.sum()), "held_out_trials": int(held.sum())}
        for quantile in QUANTILES:
            model = QuantileRegressor(quantile=quantile, alpha=0, solver="highs")
            model.fit((size[train] / scale)[:, None], ms[train])
            by_size = {s: np.percentile(ms[train & (size == s)], 100 * quantile) for s in sizes}
            guesses = {
                "regression": model.predict((size[held] / scale)[:, None]),
                "one_number": np.full(held.sum(), np.percentile(ms[train], 100 * quantile)),
                "one_number_per_size": np.array([by_size[s] for s in size[held]]),
            }
            results[name][f"p{100 * quantile:.0f}"] = {
                "constant_ms": round(float(model.intercept_), 4),
                "ms_per_1000_units": round(float(model.coef_[0]) / scale * 1000, 5),
                **{
                    guess: {
                        "loss_ms": round(loss(ms[held], predicted, quantile), 4),
                        "share_at_or_below": round(float(np.mean(ms[held] <= predicted)), 3),
                    }
                    for guess, predicted in guesses.items()
                },
            }
    return results


# --- what goes to the ranking ---------------------------------------------------------------


def processing_ms(times: Times) -> dict[str, float]:
    """Computing time that each optional check adds, as a median. People's time is not in it."""
    with_photo = describe(times["request_decision_with_photo", SHOWN_SIZE["request_decision_with_photo"]])
    without = describe(times["request_decision", 0])
    return {
        "face_match": round(with_photo["median_ms"] - without["median_ms"], 2),
        # Only a field in a request that is sent anyway.
        "staff_card_check": 0.0,
    }


def qr_scans(folder: Path = RAW) -> dict:
    """Complete scans in a browser with a test camera. Made by test/browser/workflow.mjs."""
    with (folder / "qr_scans.csv").open(newline="") as file:
        rows = list(csv.DictReader(file))

    def spread(column: str) -> dict[str, float]:
        values = [float(row[column]) for row in rows]
        return {"median": round(float(np.median(values)), 1), "lowest": min(values), "highest": max(values)}

    return {
        "note": "A video of the codes replaced the camera, so the pictures were perfect and every scan started at the first code.",
        "scans": len(rows),
        "codes": sorted({int(row["codes"]) for row in rows}),
        "milliseconds_per_code_shown": 350,
        "scan_ms": spread("scan_ms"),
        "search_one_picture_ms": spread("decode_median_ms"),
        "pictures_searched": spread("attempts"),
    }


def analyse(folder: Path = RAW) -> dict:
    times, trials, failures = read(folder)
    unknown = {name for name, _ in times} ^ set(NAMES)
    if unknown:
        raise SystemExit(f"These operations are missing or have no name: {sorted(unknown)}")
    memory = defaultdict(list)
    with (folder / "memory.csv").open(newline="") as file:
        for row in csv.DictReader(file):
            memory[row["process"], row["after"]].append(float(row["megabytes"]))
    return {
        "note": "Measured on one computer. Nobody was waited for: no person or real camera is included.",
        "trials": trials,
        "failures": failures,
        "operations": {
            name: {str(s): describe(times[name, s]) for n, s in sorted(times) if n == name} for name in NAMES
        },
        "memory_mb": [
            {"process": p, "after": a, "median": round(float(np.median(v)), 1), "largest": max(v), "runs": len(v)}
            for (p, a), v in memory.items()
        ],
        "timing_model": {
            "training_runs": TRAINING_RUNS,
            "operations": timing_model(times),
        },
        "processing_ms_for_ranking": processing_ms(times),
        "qr_scans": qr_scans(folder),
        "pending": {
            "real_camera": "A real camera: how long it takes to open, and to read codes that a person holds up.",
            "people": "People: how long they take to reply, show a card or have a photo taken.",
        },
    }


def number(value: float | None) -> str:
    if value is None:
        return "too few trials"
    return f"{value:.4f}" if value < 0.1 else f"{value:.2f}" if value < 10 else f"{value:.1f}"


def tables(results: dict, environment: dict) -> str:
    parts = [
        "# Phase 10: how long SHIELD takes on one computer",
        "**No person or real camera is included.** Made by "
        "`research/benchmarks/analyse.py` from the raw timings.",
        f"{environment['processor']}, {environment['memory_gb']:.0f} GB, Python {environment['python']}, "
        f"Node.js {environment['node'].lstrip('v')}, {environment['power'].replace('Now drawing from ', '').strip(chr(39))}. "
        f"{len(environment['runs'])} runs, {results['trials']:,} measured trials, {results['failures']} failures.",
        "All times are in milliseconds. *Between runs* is the lowest and highest median of a single run.",
    ]
    for title, names in GROUPS:
        lines = [f"## {title}", "", "| Operation | Trials | Median | Mean | P95 | Between runs |", "|---|---|---|---|---|---|"]
        for name in names:
            size = SHOWN_SIZE.get(name, 0)
            r = results["operations"][name][str(size)]
            unit = "bytes" if name.startswith("key_") else "pixels"
            label = NAMES[name] + (f", {size:,} {unit}" if size else "")
            low, high = r["run_medians_ms"]
            lines.append(
                f"| {label} | {r['trials']} | {number(r['median_ms'])} | {number(r['mean_ms'])} | "
                f"{number(r['p95_ms'])} | {number(low)} to {number(high)} |"
            )
        parts.append("\n".join(lines))
    parts.append(
        "## Memory\n\n| Process | After | Median | Largest |\n|---|---|---|---|\n"
        + "\n".join(
            f"| {m['process']} | {m['after']} | {m['median']:.0f} MB | {m['largest']:.0f} MB |" for m in results["memory_mb"]
        )
    )
    lines = [
        "## Predicting the time from the size", "",
        f"Fitted on runs 1 to {TRAINING_RUNS}, tested on the later runs. The loss is the pinball loss in milliseconds; "
        "lower is better. The last column should be close to 50% or 95%.", "",
        "| Operation | Percentile | Regression | One number | One number per size | Held-out trials within the regression |",
        "|---|---|---|---|---|---|",
    ]
    for name, r in results["timing_model"]["operations"].items():
        for part in ("p50", "p95"):
            p = r[part]
            lines.append(
                f"| {NAMES[name]} | {part.upper()} | {p['regression']['loss_ms']:.4f} | {p['one_number']['loss_ms']:.4f} | "
                f"{p['one_number_per_size']['loss_ms']:.4f} | {100 * p['regression']['share_at_or_below']:.0f}% |"
            )
    parts.append("\n".join(lines))
    scans = results["qr_scans"]
    rows = (
        ("From the first code to the last", "scan_ms", " ms"),
        ("Look for a code in one picture", "search_one_picture_ms", " ms"),
        ("Pictures searched for one scan", "pictures_searched", ""),
    )
    parts.append(
        "## Scanning the QR codes, with a test camera\n\n"
        f"{scans['scans']} complete scans of {' or '.join(map(str, scans['codes']))} codes in headless Chrome. {scans['note']} "
        f"Each code was shown for {scans['milliseconds_per_code_shown']} ms, as in the wallet, and that sets most of the time. "
        "With this few scans no 95th percentile is given.\n\n"
        "| | Median | Lowest | Highest |\n|---|---|---|---|\n"
        + "\n".join(
            f"| {label} | {scans[key]['median']:,.0f}{unit} | {scans[key]['lowest']:,.0f}{unit} | {scans[key]['highest']:,.0f}{unit} |"
            for label, key, unit in rows
        )
    )
    parts.append("## Not measured\n\n" + "\n".join(f"- {text}" for text in results["pending"].values()))
    return "\n\n".join(parts) + "\n"


INK, QUIET, GRID, BLUE, ORANGE = "#191919", "#666666", "#ececec", "#257de0", "#f47230"


def plots(results: dict, times: Times) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({"font.size": 9, "svg.hashsalt": "shield"})

    def clean(axis: "plt.Axes") -> None:
        axis.tick_params(colors=QUIET, length=0)
        axis.grid(axis="x", color=GRID, linewidth=0.8)
        axis.set_axisbelow(True)
        for side in axis.spines.values():
            side.set_visible(False)

    def save(figure: "plt.Figure", name: str) -> None:
        figure.savefig(RESULTS / name, dpi=150, facecolor="white", metadata={"Software": None})
        plt.close(figure)

    shown = [(n, results["operations"][n][str(SHOWN_SIZE.get(n, 0))]) for _, names in GROUPS for n in names]
    shown = sorted((item for item in shown if item[1]["p95_ms"]), key=lambda item: item[1]["median_ms"])
    figure, axis = plt.subplots(figsize=(9, 8), layout="constrained")
    for place, (_, r) in enumerate(shown):
        axis.plot([r["median_ms"], r["p95_ms"]], [place, place], color=BLUE, linewidth=2, alpha=0.5, zorder=2)
    places = range(len(shown))
    axis.scatter([r["median_ms"] for _, r in shown], places, color=BLUE, s=45, edgecolor="white", zorder=3, label="Median")
    axis.scatter([r["p95_ms"] for _, r in shown], places, facecolor="white", edgecolor=BLUE, s=40, linewidth=1.8, zorder=3, label="95th percentile")
    for place, (_, r) in enumerate(shown):
        axis.annotate(f"{number(r['median_ms'])} ms", (r["p95_ms"], place), xytext=(8, 0), textcoords="offset points", va="center", color=QUIET)
    axis.set_xscale("log")
    axis.set_xlim(right=300)
    axis.set_yticks(list(places), [NAMES[n] for n, _ in shown], color=INK)
    axis.set_xlabel("Milliseconds, log scale. Numbers show the median.", color=QUIET)
    axis.set_title("Computing time only, without people, camera or QR scanning", color=INK, loc="left", fontsize=11)
    axis.legend(frameon=False, loc="lower right", labelcolor=QUIET)
    clean(axis)
    save(figure, "latency.png")

    steps = ("request_start_session", "request_challenge", "wallet_signing_js", "request_decision")
    values = [results["operations"][n]["0"]["median_ms"] for n in steps]
    figure, axis = plt.subplots(figsize=(9, 2.8), layout="constrained")
    axis.barh(range(4), values, color=BLUE, height=0.6)
    axis.set_yticks(range(4), [NAMES[n] for n in steps], color=INK)
    axis.invert_yaxis()
    for place, value in enumerate(values):
        axis.annotate(f"{value:.1f}", (value, place), xytext=(5, 0), textcoords="offset points", va="center", color=QUIET)
    axis.set_xlabel("Median milliseconds", color=QUIET)
    axis.set_title("Where the computing time of a session goes", color=INK, loc="left", fontsize=11)
    clean(axis)
    save(figure, "session_steps.png")

    model = results["timing_model"]["operations"].get("face_reading")
    if model:
        sizes = sorted(s for n, s in times if n == "face_reading")
        figure, axis = plt.subplots(figsize=(9, 4), layout="constrained")
        source = np.random.default_rng(0)
        for s in sizes:
            held = [ms for run, v in times["face_reading", s].items() if run > TRAINING_RUNS for ms in v]
            axis.scatter(s + source.uniform(-12, 12, len(held)), held, color="#b5b5b5", s=12, label="Held-out trials" if s == sizes[0] else None)
        ends = np.array([sizes[0], sizes[-1]])
        for part, color, label in (("p50", BLUE, "Predicted median"), ("p95", ORANGE, "Predicted 95th percentile")):
            line = model[part]["constant_ms"] + model[part]["ms_per_1000_units"] * ends / 1000
            axis.plot(ends, line, color=color, linewidth=2, label=label)
        axis.set_ylim(bottom=0)
        axis.set_xlabel("Side of the photo, pixels", color=QUIET)
        axis.set_ylabel("Milliseconds", color=QUIET)
        axis.set_title("Reading a face: photos above 640 pixels are shrunk first, so a straight line fits badly", color=INK, loc="left", fontsize=11)
        axis.legend(frameon=False, labelcolor=QUIET, loc="lower right")
        clean(axis)
        axis.grid(axis="y", color=GRID, linewidth=0.8)
        save(figure, "timing_model.png")


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Turn raw timings into tables and plots.")
    parser.add_argument("--check", action="store_true", help="compare with the saved results, write nothing")
    options = parser.parse_args(arguments)
    results = analyse()
    environment = json.loads((RAW / "environment.json").read_text())
    files = {"metrics.json": json.dumps(results, indent=1) + "\n", "TABLES.md": tables(results, environment)}
    if options.check:
        changed = [name for name, text in files.items() if (RESULTS / name).read_text() != text]
        print(f"Different from the saved results: {', '.join(changed)}" if changed else "Same as the saved results.")
        return int(bool(changed))
    RESULTS.mkdir(parents=True, exist_ok=True)
    for name, text in files.items():
        (RESULTS / name).write_text(text)
    plots(results, read()[0])
    print(files["TABLES.md"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
