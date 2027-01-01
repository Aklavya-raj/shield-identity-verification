"""Make the advice estimates and a frozen copy of the validation sessions.

    backend/.venv/bin/python -m research.adaptive.prepare

Needs the simulated sessions (research/simulation/data/). Estimates use the training people
only. Rows of test people are dropped by their split before any label or outcome is kept, so
that Phase 9 learns nothing from the test people.

Writes backend/advice/estimates.json and research/adaptive/frozen/validation.csv.
"""

import csv
import hashlib
import json
import statistics
import sys
from collections import Counter
from pathlib import Path

from backend.advice.ranking import ESTIMATES
from backend.policy.engine import OPTIONAL
from backend.policy.language import OUTCOMES
from research.adaptive.evaluate import FIELDS, FROZEN
from research.benchmarks import time_people
from research.risk_models.data import SIMULATION, Row, read
from research.simulation.simulate import ASSUMED_CHECKS, FACE_PHOTO_SECONDS

MEASURED = Path(__file__).parents[1] / "results" / "benchmarks" / "metrics.json"
# The simulator's own assumptions, used until time_people.py has enough trials.
ASSUMED_PERSON_SECONDS = {
    "face_match": FACE_PHOTO_SECONDS[0],
    **{name: plan["seconds"][0] for name, plan in ASSUMED_CHECKS.items()},
}
OUTCOME_BASIS = {
    "face_match": "measured on computer-rendered faces",
    "staff_card_check": "assumed",
    "registered_phone_code": "assumed",
}


def load_split(split: str) -> list[Row]:
    """Every session of a split, with its label and what each optional check would show."""
    expected = json.loads((SIMULATION / "simulation_summary.json").read_text())["sha256"]
    folder = SIMULATION / "data"
    rows = {
        row["session_id"]: row
        for row in read(folder, "sessions.csv", expected["sessions.csv"])
        if row["split"] == split
    }
    for label in read(folder, "labels.csv", expected["labels.csv"]):
        if label["session_id"] in rows:
            rows[label["session_id"]] |= {"scenario": label["scenario"], "genuine": label["genuine"]}
    for item in read(folder, "optional_checks.csv", expected["optional_checks.csv"]):
        if item["session_id"] in rows:
            rows[item["session_id"]] |= {
                item["check"]: item["result"],
                f"{item['check']}_seconds": item["seconds"],
            }
    return list(rows.values())


def signs(row: Row) -> int:
    return int(row["new_network"]) + int(row["new_country"])


def share(part: int, whole: int, kinds: int) -> float:
    """A share with one added to each kind, so that nothing is ever called impossible."""
    return round((part + 1) / (whole + kinds), 4)


def cost(check: str, processing_ms: dict[str, float], people: dict[str, list[float]]) -> dict:
    """Seconds for one check: computing time as measured, plus the time a person needs."""
    trials = people.get(check, [])
    timed = len(trials) >= time_people.MIN_TRIALS
    person = statistics.median(trials) if timed else ASSUMED_PERSON_SECONDS[check]
    if check not in processing_ms:
        basis = "assumed, because this check is not built"
    elif timed:
        basis = f"measured, person's part over {len(trials)} trials"
    else:
        basis = "person's part assumed, computing measured"
    computing = processing_ms.get(check, 0.0) / 1000
    return {
        "seconds": round(person + computing, 3),
        "person_seconds": round(person, 3),
        "computing_seconds": round(computing, 4),
        "seconds_basis": basis,
    }


def estimate(rows: list[Row], processing_ms: dict[str, float], people: dict[str, list[float]]) -> dict:
    """From return visits that passed every required check, as in Phase 8."""
    rows = [r for r in rows if r["passed_compulsory"] == "1" and r["first_visit"] == "0"]
    groups = {
        "attack": [r for r in rows if r["genuine"] == "0"],
        "genuine": [r for r in rows if r["genuine"] == "1"],
    }
    counts = {name: {c: Counter(r[c] for r in group) for c in OPTIONAL} for name, group in groups.items()}
    seen = Counter(signs(r) for r in rows)
    attacks = Counter(signs(r) for r in groups["attack"])
    return {
        "note": "From SIMULATED training sessions. Not measurements of real people.",
        "made_by": "research/adaptive/prepare.py",
        "sessions": {
            "total": len(rows),
            "attacks": len(groups["attack"]),
            "by_signs": [[attacks[n], seen[n]] for n in range(3)],
        },
        "base_rate": share(len(groups["attack"]), len(rows), 2),
        "by_signs": [share(attacks[n], seen[n], 2) for n in range(3)],
        "checks": {
            check: {
                **{
                    name: {o: share(counts[name][check][o], len(group), len(OUTCOMES)) for o in OUTCOMES}
                    for name, group in groups.items()
                },
                "outcome_basis": OUTCOME_BASIS[check],
                **cost(check, processing_ms, people),
            }
            for check in OPTIONAL
        },
    }


def main() -> int:
    processing_ms = json.loads(MEASURED.read_text())["processing_ms_for_ranking"]
    estimates = estimate(load_split("train"), processing_ms, time_people.read())
    ESTIMATES.write_text(json.dumps(estimates, indent=1) + "\n")
    with FROZEN.open("w", newline="") as file:
        writer = csv.DictWriter(file, FIELDS, lineterminator="\n", extrasaction="ignore")
        writer.writeheader()
        writer.writerows(load_split("validation"))
    print(json.dumps(estimates, indent=1))
    print(f"{FROZEN.name}: {hashlib.sha256(FROZEN.read_bytes()).hexdigest()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
