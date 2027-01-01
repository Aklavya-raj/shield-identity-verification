"""Create simulated records-desk sessions for training and comparing risk models.

    python research/simulation/simulate.py --sessions 10000 --seed 7

What is real and what is not:
  - Each made-up student follows the login pattern of one real user (group A of the
    RBA data): when they came back, and whether device, network or country was new.
  - What the compulsory checks decide, and how long the service takes, was measured by
    running each scenario through the real service (service_results.json).
  - Which scenario happens, and how long people take, is assumed here.

Writes three files to data/, kept apart so that answers cannot slip into a model:
  sessions.csv         what is known before a decision (the only file with model inputs)
  labels.csv           what really happened, and what the compulsory checks decided
  optional_checks.csv  what each optional check would have shown, had it been used
and simulation_summary.json, with totals and the files' SHA-256 values.
"""

import argparse
import csv
import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from research.simulation.scenarios import BY_NAME, SCENARIOS  # noqa: E402

HERE = Path(__file__).parent
DATA = HERE / "data"
FACE_RESULTS = HERE.parent / "face_comparison" / "results.json"

CONTEXT = (
    "hour", "weekday", "first_visit", "days_since_last", "new_device", "new_network",
    "new_country", "failed_tries_24h",
)
# The only columns a model may use.
INPUTS = (*CONTEXT, "requests_sent", "reply_seconds")
SESSION_FIELDS = ("session_id", "subject_id", "split", "passed_compulsory", *INPUTS, "service_ms")
LABEL_FIELDS = ("session_id", "scenario", "genuine", "policy_result", "policy_reason")
CHECK_FIELDS = ("session_id", "check", "result", "seconds", "basis")

SPLITS = (("train", 0.6), ("validation", 0.2), ("test", 0.2))
MIN_LOGINS, MAX_LOGINS = 4, 40  # enough visits to have a pattern, and no one dominates
REQUEST_SECONDS = 60  # how long a request lasts in the real service

# Assumed: seconds to unlock a phone, read the request and approve it (median, spread).
REPLY = {
    "genuine": (7.0, 0.45),
    "borrowed_wallet": (8.0, 0.50),  # an unfamiliar phone
    "relayed_request": (12.0, 0.50),  # passed on to the student and back
}
# Assumed: how optional checks go, as (passes, fails); the rest are missing.
# These two are not built. They are here so that Phase 9 has something to choose between.
ASSUMED_CHECKS = {
    "staff_card_check": {
        "seconds": (15.0, 0.35), "genuine": (0.96, 0.02), "attacker": (0.10, 0.85),
    },
    "registered_phone_code": {
        "seconds": (20.0, 0.40), "genuine": (0.92, 0.03), "attacker": (0.10, 0.70),
        "borrowed_wallet": (0.90, 0.05),  # the thief is holding the phone
    },
}
FACE_PHOTO_SECONDS = (5.0, 0.35)  # assumed: time to take the photo

Row = dict[str, Any]


def read_features(path: Path, group: str = "A") -> tuple[dict[str, list[Row]], list[Row]]:
    """One group only: ordinary users' logins, and the confirmed takeovers.

    Group B is for the final comparison (research/experiments/) and nothing else here.
    """
    users: dict[str, list[Row]] = defaultdict(list)
    takeovers = []
    with path.open(newline="") as file:
        for row in csv.DictReader(file):
            if row["group"] != group:
                continue
            values = {name: float(row[name]) for name in CONTEXT}
            if row["takeover"] == "1":
                takeovers.append({"user": row["user"], **values})
            else:
                users[row["user"]].append(values)
    suitable = {u: rows for u, rows in users.items() if MIN_LOGINS <= len(rows) <= MAX_LOGINS}
    return suitable, [row for row in takeovers if not row["first_visit"]]


def spread(source: np.random.Generator, median_and_spread: tuple[float, float]) -> float:
    median, sigma = median_and_spread
    return float(source.lognormal(np.log(median), sigma))


def draw(source: np.random.Generator, percentiles: list[float]) -> float:
    """A value from measured percentiles, by drawing a point between them."""
    return float(np.interp(source.random() * (len(percentiles) - 1), range(len(percentiles)), percentiles))


def simulate(
    users: dict[str, list[Row]],
    takeovers: list[Row],
    service: dict[str, Any],
    faces: dict[str, Any],
    count: int,
    seed: int,
    splits: tuple[tuple[str, float], ...] = SPLITS,
) -> tuple[list[Row], list[Row], list[Row]]:
    source = np.random.default_rng(seed)
    order = [sorted(users)[i] for i in source.permutation(len(users))]
    chosen: list[str] = []
    total = 0
    for user in order:
        if total >= count:
            break
        chosen.append(user)
        total += len(users[user])
    if total < count:
        raise SystemExit(f"The login data gives only {total} sessions.")

    # Whole people go to one split, and so does each real takeover that is reused.
    limits = np.cumsum([share for _, share in splits])
    names = [name for name, _ in splits]

    def split_at(position: float) -> str:
        return names[int(np.searchsorted(limits, position, side="right").clip(0, len(names) - 1))]

    pools: dict[str, list[Row]] = {name: [] for name in names}
    victims = sorted({row["user"] for row in takeovers})
    for place, index in enumerate(source.permutation(len(victims))):
        name = split_at(place / len(victims))
        pools[name] += [row for row in takeovers if row["user"] == victims[index]]
    if not all(pools.values()):
        raise SystemExit("There are too few takeovers to give each split its own.")

    scenario_names = [s.name for s in SCENARIOS]
    shares = np.array([s.share for s in SCENARIOS])
    honest = [s.genuine for s in SCENARIOS]
    honest_shares = np.where(honest, shares, 0) / shares[honest].sum()

    sessions, labels, checks = [], [], []
    for place, user in enumerate(chosen):
        split = split_at(place / len(chosen))
        for visit in users[user]:
            if len(sessions) == count:
                break
            # Nobody can attack a student who has never been there.
            weights = honest_shares if visit["first_visit"] else shares / shares.sum()
            scenario = BY_NAME[scenario_names[int(source.choice(len(weights), p=weights))]]
            context = dict(visit)
            pool = pools[split]
            if scenario.name in {"copied_credential", "replayed_reply", "forged_credential"}:
                # The attacker uses their own device, as in a real takeover.
                context = {k: v for k, v in pool[int(source.integers(len(pool)))].items() if k != "user"}
            elif scenario.name == "relayed_request":
                # The student's own device replies, but from where the takeover came from.
                other = pool[int(source.integers(len(pool)))]
                context |= {k: other[k] for k in ("new_network", "new_country")}
            # Someone holding the student's own wallet looks like the student.

            outcome = service["outcomes"][scenario.name]
            number = len(sessions) + 1
            session_id = f"sim_{number:05d}"
            seconds, requests = simulate_reply(source, scenario.name)
            sessions.append(
                {
                    "session_id": session_id,
                    "subject_id": f"sub_{place + 1:05d}",
                    "split": split,
                    "passed_compulsory": int(outcome["result"] == "GRANT"),
                    **{k: context[k] if k == "days_since_last" else int(context[k]) for k in CONTEXT},
                    "requests_sent": requests,
                    "reply_seconds": "" if seconds is None else round(seconds, 2),
                    "service_ms": round(service_time(source, service, requests), 3),
                }
            )
            labels.append(
                {
                    "session_id": session_id,
                    "scenario": scenario.name,
                    "genuine": int(scenario.genuine),
                    "policy_result": outcome["result"],
                    "policy_reason": outcome["reason"],
                }
            )
            checks += optional_checks(source, session_id, scenario.name, scenario.genuine, service, faces)
    return sessions, labels, checks


def simulate_reply(source: np.random.Generator, scenario: str) -> tuple[float | None, int]:
    """Seconds until the reply that counted, and how many requests were sent."""
    if scenario == "no_reply":
        return None, 1
    kind = scenario if scenario in REPLY else "genuine"
    seconds = min(spread(source, REPLY[kind]), REQUEST_SECONDS - 1)
    return (seconds, 2) if scenario == "slow_reply" else (seconds, 1)


def service_time(source: np.random.Generator, service: dict[str, Any], requests: int) -> float:
    measured = service["milliseconds"]
    steps = ["start_session", *["challenge"] * requests, *["decision"] * requests]
    return sum(draw(source, measured[step]["every_5th_percentile_ms"]) for step in steps)


def optional_checks(
    source: np.random.Generator,
    session_id: str,
    scenario: str,
    genuine: bool,
    service: dict[str, Any],
    faces: dict[str, Any],
) -> list[Row]:
    test = faces["test"]
    pictures = test["pictures"]
    usable = pictures["usable"] / sum(pictures.values())
    match = 1 - test["false_non_match_rate"] if genuine else test["false_match_rate"]
    face_ms = draw(source, service["milliseconds"]["decision_with_photo"]["every_5th_percentile_ms"])
    # Both the enrolled and the new picture were usable in the measured pairs.
    result = "missing" if source.random() >= usable else "passed" if source.random() < match else "failed"
    rows = [
        {
            "session_id": session_id,
            "check": "face_match",
            "result": result,
            "seconds": round(spread(source, FACE_PHOTO_SECONDS) + face_ms / 1000, 2),
            "basis": "measured on rendered faces",
        }
    ]
    for name, plan in ASSUMED_CHECKS.items():
        passes, fails = plan.get(scenario) or plan["genuine" if genuine else "attacker"]
        point = source.random()
        rows.append(
            {
                "session_id": session_id,
                "check": name,
                "result": "passed" if point < passes else "failed" if point < passes + fails else "missing",
                "seconds": round(spread(source, plan["seconds"]), 2),
                "basis": "assumed",
            }
        )
    return rows


def separation(values: list[float], attack: list[int]) -> float:
    """How well one column alone tells attacks from genuine sessions: 0.5 is not at all, 1 fully."""
    numbers = np.array(values)
    order = numbers.argsort(kind="stable")
    ranks = np.empty(len(numbers))
    ranks[order] = np.arange(1, len(numbers) + 1)
    for value in np.unique(numbers):  # ties share their average rank
        same = numbers == value
        ranks[same] = ranks[same].mean()
    wrong = np.array(attack, bool)
    positives, negatives = wrong.sum(), (~wrong).sum()
    area = (ranks[wrong].sum() - positives * (positives + 1) / 2) / (positives * negatives)
    return float(max(area, 1 - area))


def check(sessions: list[Row], labels: list[Row], checks: list[Row]) -> dict[str, float]:
    """Refuse data that breaks a rule. Returns how telling each input is on its own."""
    problems = []
    ids = [row["session_id"] for row in sessions]
    if len(set(ids)) != len(ids):
        problems.append("a session number is repeated")
    if [row["session_id"] for row in labels] != ids:
        problems.append("labels do not line up with sessions")
    if Counter(row["session_id"] for row in checks) != Counter({i: 1 + len(ASSUMED_CHECKS) for i in ids}):
        problems.append("optional checks do not line up with sessions")
    homes = defaultdict(set)
    for row in sessions:
        homes[row["subject_id"]].add(row["split"])
    if any(len(splits) != 1 for splits in homes.values()):
        problems.append("a person is in two splits")
    if set(INPUTS) & (set(LABEL_FIELDS) | set(CHECK_FIELDS) | {"split", "passed_compulsory"}):
        problems.append("an answer is listed as a model input")
    for row, label in zip(sessions, labels, strict=True):
        blank = row["reply_seconds"] == ""
        if (
            set(row) != set(SESSION_FIELDS)
            or not 0 <= row["hour"] <= 23
            or not 0 <= row["weekday"] <= 6
            or row["days_since_last"] < 0
            or blank != (label["scenario"] == "no_reply")
            or (not blank and not 0 < row["reply_seconds"] < REQUEST_SECONDS)
            or row["passed_compulsory"] != int(label["policy_result"] == "GRANT")
        ):
            problems.append(f"{row['session_id']} has an impossible value")
            break
    if problems:
        raise SystemExit("The simulated data was refused: " + "; ".join(problems))

    kept = [(r, 1 - l["genuine"]) for r, l in zip(sessions, labels, strict=True) if r["passed_compulsory"]]
    attack = [a for _, a in kept]
    telling = {name: round(separation([float(r[name]) for r, _ in kept], attack), 3) for name in INPUTS}
    if max(telling.values()) > 0.95:
        raise SystemExit(f"One input almost gives the answer away: {telling}")
    return telling


def write(path: Path, fields: tuple[str, ...], rows: list[Row]) -> str:
    with path.open("w", newline="") as file:
        writer = csv.DictWriter(file, fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description="Create simulated records-desk sessions.")
    parser.add_argument("--sessions", type=int, default=10_000, choices=range(1_000, 20_001), metavar="1000-20000")
    parser.add_argument("--seed", type=int, default=7)
    arguments = parser.parse_args()

    users, takeovers = read_features(DATA / "login_features.csv")
    service = json.loads((HERE / "service_results.json").read_text())
    faces = json.loads(FACE_RESULTS.read_text())
    sessions, labels, checks = simulate(
        users, takeovers, service, faces, arguments.sessions, arguments.seed
    )
    telling = check(sessions, labels, checks)

    by_split = {}
    for name, _ in SPLITS:
        rows = [(s, l) for s, l in zip(sessions, labels, strict=True) if s["split"] == name]
        by_split[name] = {
            "people": len({s["subject_id"] for s, _ in rows}),
            "sessions": len(rows),
            "attacks": sum(1 - l["genuine"] for _, l in rows),
            "attacks_that_pass_every_compulsory_check": sum(
                s["passed_compulsory"] and not l["genuine"] for s, l in rows
            ),
        }
    results: dict[str, Counter] = defaultdict(Counter)
    kind = {l["session_id"]: "genuine" if l["genuine"] else "attack" for l in labels}
    for row in checks:
        results[f"{row['check']}, {kind[row['session_id']]}"][row["result"]] += 1
    summary = {
        "note": "Simulated sessions. Not observations of real people at a records desk.",
        "seed": arguments.seed,
        "sessions": len(sessions),
        "splits": by_split,
        "scenarios": dict(Counter(l["scenario"] for l in labels).most_common()),
        "policy_results": dict(Counter(l["policy_result"] for l in labels)),
        "optional_checks": {name: dict(sorted(c.items())) for name, c in sorted(results.items())},
        "how_telling_each_input_is_alone": telling,
        "median_service_ms": round(float(np.median([s["service_ms"] for s in sessions])), 2),
        "real_users_available": len(users),
        "real_takeovers_available": len(takeovers),
        "sha256": {
            "sessions.csv": write(DATA / "sessions.csv", SESSION_FIELDS, sessions),
            "labels.csv": write(DATA / "labels.csv", LABEL_FIELDS, labels),
            "optional_checks.csv": write(DATA / "optional_checks.csv", CHECK_FIELDS, checks),
        },
    }
    (HERE / "simulation_summary.json").write_text(json.dumps(summary, indent=1) + "\n")
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
