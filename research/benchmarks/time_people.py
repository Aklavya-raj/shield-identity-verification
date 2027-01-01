"""A stopwatch for the part no program can measure: how long a check takes a person.

    backend/.venv/bin/python -m research.benchmarks.time_people staff_card_check
    backend/.venv/bin/python -m research.benchmarks.time_people face_match

Press Enter when staff ask for the check, and again when it is done. Type x to drop a trial
that went wrong, or q to stop. Only for people who have agreed. Saves the seconds and the
date, and nothing about the person. Writes raw/people.csv, which prepare.py then uses.
"""

import argparse
import csv
import sys
import time
from collections.abc import Callable
from datetime import date
from pathlib import Path

from research.benchmarks.run import RAW

PEOPLE = RAW / "people.csv"
FIELDS = ("check", "date", "seconds", "kept")
CHECKS = ("staff_card_check", "face_match")
MIN_TRIALS = 20  # fewer are not used for the ranking


def read(path: Path = PEOPLE) -> dict[str, list[float]]:
    """The kept times for each check, if there are any."""
    times: dict[str, list[float]] = {check: [] for check in CHECKS}
    if path.exists():
        with path.open(newline="") as file:
            for row in csv.DictReader(file):
                if row["kept"] == "1":
                    times[row["check"]].append(float(row["seconds"]))
    return times


def record(
    check: str, path: Path, ask: Callable[[str], str] = input, clock: Callable[[], float] = time.perf_counter
) -> int:
    """Returns how many trials were kept."""
    new = not path.exists()
    kept = 0
    with path.open("a", newline="") as file:
        writer = csv.DictWriter(file, FIELDS, lineterminator="\n")
        if new:
            writer.writeheader()
        while ask(f"Trial {kept + 1}. Enter to start, q to stop: ").strip().lower() != "q":
            start = clock()
            dropped = ask("Running. Enter when done, x to drop: ").strip().lower() == "x"
            seconds = clock() - start
            # A dropped trial is saved too, so that the file shows how many there were.
            writer.writerow(
                {"check": check, "date": date.today().isoformat(), "seconds": round(seconds, 2), "kept": int(not dropped)}
            )
            file.flush()
            kept += not dropped
    return kept


def main() -> int:
    parser = argparse.ArgumentParser(description="Time a check done by a person who has agreed.")
    parser.add_argument("check", choices=CHECKS)
    check = parser.parse_args().check
    record(check, PEOPLE)
    total = len(read()[check])
    print(f"{total} trials kept for {check}. At least {MIN_TRIALS} are needed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
