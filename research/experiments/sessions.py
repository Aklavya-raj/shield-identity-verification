"""The sessions of the final comparison.

    backend/.venv/bin/python -m research.experiments.sessions validation   # to choose thresholds
    backend/.venv/bin/python -m research.experiments.sessions heldout      # only after the protocol is frozen
    backend/.venv/bin/python -m research.experiments.sessions reused_test  # Phase 8's test people, for comparison

All need research/simulation/data/. They write small copies to frozen/, so that the results can
be repeated without the login data.

The held-out sessions follow group B of the login data: people whom the simulator, the estimates
and the thresholds never used. (Phase 8 did score group B's logins once, as an outside test.)
"""

import csv
import gzip
import hashlib
import io
import json
import sys
from collections.abc import Iterable
from pathlib import Path
from typing import Any

import numpy as np

from backend.policy.engine import OPTIONAL
from research.simulation import simulate as simulator

HERE = Path(__file__).parent
FROZEN = HERE / "frozen"
PROTOCOL = HERE / "protocol.json"
SPLIT = (("heldout", 1.0),)
FIELDS = (
    "session_id", "subject_id", "scenario", "genuine", *simulator.CONTEXT, "requests_sent", "reply_seconds",
    "service_ms", *(name for check in OPTIONAL for name in (check, f"{check}_seconds")),
)

Row = dict[str, Any]


def join(sessions: Iterable[Row], labels: Iterable[Row], checks: Iterable[Row]) -> list[Row]:
    """One row for each session, with its label and what each optional check would show."""
    rows = {s["session_id"]: dict(s) for s in sessions}
    for label in labels:
        rows[label["session_id"]] |= {"scenario": label["scenario"], "genuine": label["genuine"]}
    for item in checks:
        rows[item["session_id"]] |= {item["check"]: item["result"], f"{item['check']}_seconds": item["seconds"]}
    return [{name: str(row[name]) for name in FIELDS} for row in rows.values()]


def inputs() -> tuple[dict, dict]:
    service = json.loads((simulator.HERE / "service_results.json").read_text())
    return service, json.loads(simulator.FACE_RESULTS.read_text())


def make(users: dict[str, list[Row]], takeovers: list[Row], count: int, seed: int) -> list[Row]:
    made = simulator.simulate(users, takeovers, *inputs(), count, seed, SPLIT)
    simulator.check(*made)
    return join(*made)


def resampled(
    users: dict[str, list[Row]], takeovers: list[Row], seed: int
) -> tuple[dict[str, list[Row]], list[Row]]:
    """Draw people, and the takeovers that attackers copy, again with replacement.

    Few takeovers exist, so how much a result depends on those few has to show in its interval.
    """
    source = np.random.default_rng(seed)
    names = sorted(users)
    people = {f"{names[i]}/{n}": users[names[i]] for n, i in enumerate(source.integers(len(names), size=len(names)))}
    drawn = [takeovers[i] | {"user": f"{takeovers[i]['user']}/{n}"} for n, i in enumerate(source.integers(len(takeovers), size=len(takeovers)))]
    return people, drawn


def save(rows: list[Row], path: Path) -> str:
    text = io.StringIO()
    writer = csv.DictWriter(text, FIELDS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    path.write_bytes(gzip.compress(text.getvalue().encode(), mtime=0))
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(name: str) -> list[Row]:
    with gzip.open(FROZEN / f"{name}.csv.gz", "rt", newline="") as file:
        return list(csv.DictReader(file))


def main(arguments: list[str]) -> int:
    if arguments not in (["validation"], ["reused_test"], ["heldout"]):
        raise SystemExit("Say which: validation, reused_test or heldout")
    if arguments != ["validation"] and not PROTOCOL.exists():
        raise SystemExit("Freeze the protocol first: research.experiments.compare --freeze")
    if arguments != ["heldout"]:
        from research.adaptive.prepare import load_split

        split = "test" if arguments == ["reused_test"] else "validation"
        rows = [{name: row[name] for name in FIELDS} for row in load_split(split)]
    else:
        plan = json.loads(PROTOCOL.read_text())["heldout"]
        users, takeovers = simulator.read_features(simulator.DATA / "login_features.csv", plan["group"])
        rows = make(users, takeovers, sum(map(len, users.values())), plan["seed"])
    print(len(rows), "sessions,", save(rows, FROZEN / f"{arguments[0]}.csv.gz"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
