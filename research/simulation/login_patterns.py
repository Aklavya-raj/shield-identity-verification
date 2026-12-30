"""Turn the public RBA login data into login patterns for the simulator and for testing.

Source: Wiefling and others, "Login Data Set for Risk-Based Authentication" (CC BY 4.0).
Its authors kept how often each user's devices, networks and countries appear, and
replaced the values themselves. So the patterns are real and the addresses are not.

Users are split in two by a hash of their number:
  group A shapes the simulated sessions,
  group B is kept apart, to test the risk models of Phase 8.
Writes data/login_features.csv (not in Git) and login_patterns.json (totals only).
"""

import csv
import hashlib
import json
import re
import subprocess
import sys
import zlib
from collections import defaultdict, deque
from collections.abc import Iterator
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
DATA = HERE / "data"
ARCHIVE = DATA / "rba-dataset.zip"
MD5 = "cc1b1078b3929650e6c08678caffcc57"  # published by Zenodo
ONE_USER_IN = 100
FIELDS = (
    "group", "user", "at", "takeover", "hour", "weekday", "first_visit", "days_since_last",
    "new_device", "new_network", "new_country", "failed_tries_24h",
)
COLUMNS = {"at": 1, "user": 2, "country": 5, "network": 8}


def group_of(user: str) -> str:
    return "A" if hashlib.sha256(f"SHIELD login group {user}".encode()).digest()[0] < 128 else "B"


def lines() -> Iterator[bytes]:
    """The table's rows, read straight from the archive. Unpacked, it would need 9 GB."""
    process = subprocess.Popen(
        ["unzip", "-p", str(ARCHIVE), "rba-dataset.csv"], stdout=subprocess.PIPE, bufsize=1 << 22
    )
    assert process.stdout is not None
    header = process.stdout.readline()
    if not header.startswith(b"index,Login Timestamp,User ID"):
        raise SystemExit("The table does not have the expected columns.")
    yield from process.stdout
    if process.wait() != 0:
        raise SystemExit("The archive could not be read to the end.")


def family(name: str) -> str:
    """`Chrome Mobile 81.0.4044` becomes `Chrome Mobile`, so an update is not a new device."""
    return re.sub(r"\s+[\d.]+.*$", "", name)


def select() -> tuple[dict[str, list[list[str]]], dict[str, int]]:
    """Every row of the chosen users: one in 100, and all with a confirmed takeover."""
    taken, counts = set(), defaultdict(int)
    for line in lines():
        counts["rows"] += 1
        if line.rstrip().endswith(b"True"):
            taken.add(line.split(b",", 3)[2])
            counts["takeover_rows"] += 1
    counts["users_with_a_takeover"] = len(taken)
    rows: dict[str, list[list[str]]] = defaultdict(list)
    chosen = []
    for line in lines():
        user = line.split(b",", 3)[2]
        if zlib.crc32(user) % ONE_USER_IN == 0 or user in taken:
            chosen.append(line.decode())
    for row in csv.reader(chosen):
        rows[row[COLUMNS["user"]]].append(row)
    return rows, dict(counts)


def features(user: str, rows: list[list[str]]) -> Iterator[dict[str, object]]:
    """One record for each successful login, using only what was known before it."""
    seen: dict[str, set[str]] = {"device": set(), "network": set(), "country": set()}
    last: datetime | None = None
    failures: deque[datetime] = deque()  # in the last 24 hours
    ordered = sorted(rows, key=lambda row: (row[COLUMNS["at"]], int(row[0])))
    for row in ordered:
        at = datetime.fromisoformat(row[COLUMNS["at"]])
        while failures and at - failures[0] > timedelta(days=1):
            failures.popleft()
        browser, system, kind, success, attack_address, takeover = row[-6:]
        if success != "True":
            failures.append(at)
            continue
        if attack_address == "True" and takeover != "True":
            continue  # unclear who this was, so it is neither a normal login nor an attack
        now = {
            "device": f"{kind}|{family(system)}|{family(browser)}",
            "network": row[COLUMNS["network"]],
            "country": row[COLUMNS["country"]],
        }
        first = last is None
        yield {
            "group": group_of(user),
            "user": user,
            "at": at.isoformat(timespec="seconds"),
            "takeover": int(takeover == "True"),
            "hour": at.hour,
            "weekday": at.weekday(),
            "first_visit": int(first),
            "days_since_last": 0.0 if last is None else round((at - last) / timedelta(days=1), 4),
            **{f"new_{name}": int(not first and now[name] not in seen[name]) for name in now},
            "failed_tries_24h": len(failures),
        }
        if takeover != "True":  # an attacker's device does not become a known one
            for name, value in now.items():
                seen[name].add(value)
            last = at


def describe(records: list[dict[str, object]]) -> dict[str, object]:
    def share(name: str, rows: list[dict[str, object]]) -> float:
        return round(float(np.mean([int(row[name]) > 0 for row in rows])), 4) if rows else 0.0

    returning = [r for r in records if not r["first_visit"]]
    parts = {}
    for label, wanted in (("normal", 0), ("takeover", 1)):
        rows = [r for r in returning if r["takeover"] == wanted]
        gaps = [float(r["days_since_last"]) for r in rows]  # type: ignore[arg-type]
        parts[label] = {
            "logins_by_returning_users": len(rows),
            **{
                name: share(name, rows)
                for name in ("new_device", "new_network", "new_country", "failed_tries_24h")
            },
            "median_days_since_last": round(float(np.median(gaps)), 2) if gaps else None,
        }
    return {
        "users": len({r["user"] for r in records}),
        "logins": len(records),
        "takeovers": sum(int(r["takeover"]) for r in records),  # type: ignore[call-overload]
        **parts,
    }


def main() -> int:
    digest = hashlib.md5(usedforsecurity=False)
    with ARCHIVE.open("rb") as file:
        while block := file.read(1 << 22):
            digest.update(block)
    if digest.hexdigest() != MD5:
        raise SystemExit("The download is not the published file.")
    rows, counts = select()
    records = [record for user in sorted(rows) for record in features(user, rows[user])]
    with (DATA / "login_features.csv").open("w", newline="") as file:
        writer = csv.DictWriter(file, FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)
    totals = {
        "source": "doi:10.5281/zenodo.6782156, CC BY 4.0, Wiefling and others (2022)",
        "archive_md5": MD5,
        "whole_table": counts,
        "normal_users_kept": f"1 in {ONE_USER_IN}, chosen by a hash of the user number",
        "group_A": describe([r for r in records if r["group"] == "A"]),
        "group_B": describe([r for r in records if r["group"] == "B"]),
        "logins_by_hour": np.bincount(
            [int(r["hour"]) for r in records], minlength=24  # type: ignore[call-overload]
        ).tolist(),
    }
    (HERE / "login_patterns.json").write_text(json.dumps(totals, indent=1) + "\n")
    print(json.dumps(totals, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
