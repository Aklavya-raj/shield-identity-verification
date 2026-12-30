"""Time one decision's worth of model work on this computer's processor.

    backend/.venv/bin/python -m research.risk_models.latency

One session: from the ten raw values to a score, a probability and an alarm.
One batch: the same for every validation session at once.
Loading the model is not included. One thread, no graphics processor.
"""

import json
import platform
import subprocess
import sys
import time
from collections.abc import Callable

import numpy as np

from research.risk_models import data, inference, report

WARM_UP, RUNS, BATCH_RUNS = 200, 2000, 50


def timed(work: Callable[[], object], runs: int) -> dict[str, float]:
    times = []
    for _ in range(runs):
        start = time.perf_counter_ns()
        work()
        times.append((time.perf_counter_ns() - start) / 1e6)
    return {
        "median_ms": round(float(np.median(times)), 4),
        "mean_ms": round(float(np.mean(times)), 4),
        "p95_ms": round(float(np.percentile(times, 95)), 4),
    }


def main() -> int:
    protocol = inference.verify()
    rows = data.read_frozen("validation")
    results: dict[str, object] = {}
    for name in inference.MODELS:
        pipeline = inference.load(protocol, name, "all")

        def decide(chosen: list[data.Row], pipeline: inference.Pipeline = pipeline) -> object:
            scores = pipeline.score(data.to_features(chosen, data.INPUT_SETS["all"]))
            return pipeline.probability(scores), scores >= pipeline.alarm_level

        order = iter(np.random.default_rng(0).integers(len(rows), size=WARM_UP + RUNS))
        for _ in range(WARM_UP):
            decide([rows[next(order)]])
        single = timed(lambda: decide([rows[next(order)]]), RUNS)
        results[name] = {"one_session": single, "one_batch": timed(lambda: decide(rows), BATCH_RUNS)}
    chip = subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True, text=True)
    output = {
        "timed": "raw values to features, score, probability and alarm; loading the model is not included",
        "batch_sizes": {"one_session": 1, "one_batch": len(rows)},
        "runs": {"warm_up": WARM_UP, "one_session": RUNS, "one_batch": BATCH_RUNS},
        "processor": chip.stdout.strip() or platform.processor(),
        "threads": 1,
        "protocol_sha256": inference.fingerprint(),
        "models": results,
    }
    (report.OUTPUT / "latency.json").write_text(json.dumps(output, indent=1) + "\n")
    print(json.dumps(results, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
