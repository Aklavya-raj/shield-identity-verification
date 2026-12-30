"""Load the simulated sessions for the risk models, one split at a time."""

import csv
import hashlib
import json
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from research.simulation.simulate import CONTEXT

SIMULATION = Path(__file__).parents[1] / "simulation"
FROZEN = Path(__file__).parent / "frozen"
POSITIVE_CLASS = "attack: the person at the desk is not the student (genuine = 0)"

# Not used, because in the simulator they follow from its own rules and not from attackers:
# a first visit is never an attack, and only genuine students need a second request.
SHORTCUTS = ("first_visit", "requests_sent")

HISTORY = tuple(name for name in CONTEXT if name not in SHORTCUTS)
# The two sets differ only by the reply time, which rests on our own assumption. The second
# is also what the real login data can provide.
INPUT_SETS = {"all": (*HISTORY, "reply_seconds"), "context": HISTORY}
FROZEN_FIELDS = ("session_id", "subject_id", "scenario", "attack", *HISTORY, "requests_sent", "reply_seconds")

Row = dict[str, str]


@dataclass(frozen=True)
class Sessions:
    x: np.ndarray  # one row for each session, one column for each feature
    attack: np.ndarray
    subject: np.ndarray
    scenario: np.ndarray


def feature_names(inputs: tuple[str, ...]) -> list[str]:
    names = ["hour_sin", "hour_cos", "weekday_sin", "weekday_cos"]
    return names + [name for name in inputs if name not in ("hour", "weekday")]


def to_features(rows: list[Row], inputs: tuple[str, ...]) -> np.ndarray:
    """Hours and weekdays go round a circle; long-tailed amounts are put on a log scale."""
    columns = []
    for name, period in (("hour", 24), ("weekday", 7)):
        angle = 2 * np.pi * np.array([float(row[name]) for row in rows]) / period
        columns += [np.sin(angle), np.cos(angle)]
    for name in feature_names(inputs)[4:]:
        values = np.array([float(row[name]) for row in rows])
        if name in ("days_since_last", "failed_tries_24h", "reply_seconds"):
            values = np.log1p(values)
        columns.append(values)
    return np.column_stack(columns)


def read(folder: Path, name: str, expected: str) -> list[Row]:
    content = (folder / name).read_bytes()
    if hashlib.sha256(content).hexdigest() != expected:
        raise SystemExit(f"{name} is not the file described in simulation_summary.json.")
    return list(csv.DictReader(content.decode().splitlines()))


def load_rows(split: str, folder: Path = SIMULATION) -> list[Row]:
    """Return visits of one split that passed every compulsory check.

    Refused sessions need no model, and a first visit has no history to compare with.
    """
    expected = json.loads((folder / "simulation_summary.json").read_text())["sha256"]
    sessions = read(folder / "data", "sessions.csv", expected["sessions.csv"])
    labels = read(folder / "data", "labels.csv", expected["labels.csv"])
    return [
        {
            **{name: row[name] for name in FROZEN_FIELDS if name in row},
            "scenario": label["scenario"],
            "attack": "1" if label["genuine"] == "0" else "0",
        }
        for row, label in zip(sessions, labels, strict=True)
        if row["split"] == split and row["passed_compulsory"] == "1" and row["first_visit"] == "0"
    ]


def count_eligible(split: str, folder: Path = SIMULATION) -> dict[str, int]:
    """How many sessions passed the compulsory checks, and how many of those get no score.

    Reads no labels.
    """
    expected = json.loads((folder / "simulation_summary.json").read_text())["sha256"]
    rows = [
        row
        for row in read(folder / "data", "sessions.csv", expected["sessions.csv"])
        if row["split"] == split and row["passed_compulsory"] == "1"
    ]
    first = sum(row["first_visit"] == "1" for row in rows)
    return {"passed_compulsory": len(rows), "first_visits_not_scored": first, "scored": len(rows) - first}


def to_sessions(rows: list[Row], inputs: tuple[str, ...]) -> Sessions:
    return Sessions(
        x=to_features(rows, inputs),
        attack=np.array([row["attack"] for row in rows], int),
        subject=np.array([row["subject_id"] for row in rows]),
        scenario=np.array([row["scenario"] for row in rows]),
    )


def load_real_logins(folder: Path = SIMULATION) -> list[Row]:
    """Group B of the real login data: users the simulator never saw, on return visits."""
    with (folder / "data" / "login_features.csv").open(newline="") as file:
        return [
            {
                **{name: row[name] for name in HISTORY},
                "subject_id": row["user"],
                "scenario": "takeover" if row["takeover"] == "1" else "normal",
                "attack": row["takeover"],
            }
            for row in csv.DictReader(file)
            if row["group"] == "B" and row["first_visit"] == "0"
        ]


def digest(values: Iterable[str]) -> str:
    """Identifies a set of people or sessions."""
    return hashlib.sha256("\n".join(sorted(set(values))).encode()).hexdigest()


# --- frozen copies, so that a reviewer can repeat the report without the login data ---------


def freeze(rows: list[Row], path: Path) -> None:
    with path.open("w", newline="") as file:
        writer = csv.DictWriter(file, FROZEN_FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def read_frozen(split: str, folder: Path = FROZEN) -> list[Row]:
    with (folder / f"{split}.csv").open(newline="") as file:
        return list(csv.DictReader(file))
