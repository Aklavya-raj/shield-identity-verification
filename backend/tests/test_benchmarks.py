"""Phase 10: the benchmarks run, their tables follow from the raw timings, and costs reach the ranking."""

import csv
import json
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("xgboost")
pytest.importorskip("sklearn")

from backend.advice import ranking  # noqa: E402
from research.adaptive import prepare  # noqa: E402
from research.benchmarks import analyse, run, time_people  # noqa: E402

ROOT = Path(__file__).parents[2]
ENVIRONMENT = json.loads((run.RAW / "environment.json").read_text())


@pytest.fixture(scope="module")
def raw() -> list[dict[str, str]]:
    with (run.RAW / "timings.csv").open(newline="") as file:
        return list(csv.DictReader(file))


@pytest.fixture(scope="module")
def results() -> dict:
    return analyse.analyse()


def test_the_saved_tables_follow_from_the_raw_timings() -> None:
    assert analyse.main(["--check"]) == 0


def test_raw_timings_are_complete(raw) -> None:
    """Every run measured the same things, and warm-up trials are kept but marked."""
    assert len({row["run_id"] for row in raw}) == len(ENVIRONMENT["runs"]) == run.RUNS
    per_run = [Counter((r["operation"], r["size"], r["warm_up"]) for r in raw if r["run"] == str(n + 1)) for n in range(run.RUNS)]
    assert all(counts == per_run[0] for counts in per_run)
    assert {row["warm_up"] for row in raw} == {"0", "1"}
    assert all(float(row["ms"]) > 0 for row in raw)
    assert {row["operation"] for row in raw} == set(analyse.NAMES)
    assert {name for _, names in analyse.GROUPS for name in names} == set(analyse.NAMES)


def test_warm_up_and_failures_are_left_out_but_counted(tmp_path) -> None:
    rows = [("a", 0, 1, 99), ("a", 1, 1, 5), ("a", 1, 0, 1), ("a", 1, 1, 7)]  # name, run, ok, ms
    with (tmp_path / "timings.csv").open("w") as file:
        file.write(",".join(run.TIMING_FIELDS) + "\n")
        for trial, (name, number, ok, ms) in enumerate(rows):
            file.write(f"x,{number or 1},{name},0,{trial},{int(number == 0)},{ms},{ok}\n")
    times, trials, failures = analyse.read(tmp_path)
    assert (times["a", 0], trials, failures) == ({1: [5.0, 7.0]}, 3, 1)


def test_percentiles_by_hand_and_none_when_there_are_too_few() -> None:
    many = analyse.describe({1: [float(n) for n in range(1, 101)], 2: [200.0]})
    assert (many["median_ms"], many["trials"], many["runs"], many["p95_ms"]) == (51.0, 101, 2, 96.0)
    assert many["run_medians_ms"] == [50.5, 200.0]
    assert analyse.describe({1: [1.0, 2.0]})["p95_ms"] is None


def test_pinball_loss_by_hand() -> None:
    actual, guess = np.array([10.0, 20.0]), np.array([12.0, 12.0])
    assert analyse.loss(actual, guess, 0.5) == pytest.approx((1 + 4) / 2)
    assert analyse.loss(actual, guess, 0.95) == pytest.approx((0.05 * 2 + 0.95 * 8) / 2)


def test_the_timing_model_never_sees_the_held_out_runs() -> None:
    def made(change: float) -> dict:
        source = np.random.default_rng(1)
        return {
            ("job", size): {
                r: list(size / 100 + source.random(40) + (change if r > analyse.TRAINING_RUNS else 0))
                for r in range(1, 9)
            }
            for size in (100, 500, 1000)
        }

    one, other = (analyse.timing_model(made(change))["job"]["p50"] for change in (0.0, 50.0))
    assert one["constant_ms"] == other["constant_ms"]
    assert one["ms_per_1000_units"] == pytest.approx(10, abs=0.5)
    assert other["regression"]["loss_ms"] > one["regression"]["loss_ms"]
    assert one["regression"]["loss_ms"] < one["one_number"]["loss_ms"]


def test_nothing_unmeasured_is_given_a_number(results) -> None:
    assert set(results["pending"]) == {"real_camera", "people"}
    assert not any("qr" in name or "camera" in name for name in results["operations"])
    # Scans were timed with a test camera, and the result says so.
    assert "replaced the camera" in results["qr_scans"]["note"]
    with (run.RAW / "qr_scans.csv").open(newline="") as file:
        scans = list(csv.DictReader(file))
    assert len(scans) == results["qr_scans"]["scans"] >= 20
    assert {row["source"] for row in scans} == {"camera"}
    # No scan can be faster than the codes are shown.
    assert all(float(row["scan_ms"]) > (int(row["codes"]) - 2) * 350 for row in scans)


# --- costs for the ranking ------------------------------------------------------------------


def test_the_ranking_uses_the_measured_computing_time(results) -> None:
    saved = json.loads(ranking.ESTIMATES.read_text())["checks"]
    measured = results["processing_ms_for_ranking"]
    assert measured["face_match"] > 0
    for check, ms in measured.items():
        assert saved[check]["computing_seconds"] == pytest.approx(ms / 1000, abs=1e-4)
    loaded = ranking.load()
    assert loaded is not None
    for name, item in saved.items():
        assert item["seconds"] == pytest.approx(item["person_seconds"] + item["computing_seconds"], abs=1e-3)
        assert loaded.checks[name].seconds == item["seconds"]


def test_people_times_are_called_assumed_until_there_are_enough() -> None:
    few, enough = [9.0] * (time_people.MIN_TRIALS - 1), [9.0] * time_people.MIN_TRIALS
    before = prepare.cost("staff_card_check", {"staff_card_check": 0.0}, {"staff_card_check": few})
    after = prepare.cost("staff_card_check", {"staff_card_check": 0.0}, {"staff_card_check": enough})
    assert (before["seconds"], after["seconds"]) == (prepare.ASSUMED_PERSON_SECONDS["staff_card_check"], 9.0)
    assert "assumed" in before["seconds_basis"] and "assumed" not in after["seconds_basis"]
    # 500 milliseconds of computing are half a second.
    assert prepare.cost("face_match", {"face_match": 500.0}, {"face_match": enough})["seconds"] == 9.5
    assert "not built" in prepare.cost("registered_phone_code", {}, {})["seconds_basis"]


def test_the_saved_basis_matches_the_trials_there_are() -> None:
    saved = json.loads(ranking.ESTIMATES.read_text())["checks"]
    for check, trials in time_people.read().items():
        assert ("assumed" in saved[check]["seconds_basis"]) == (len(trials) < time_people.MIN_TRIALS)


def test_the_stopwatch_saves_only_seconds(tmp_path) -> None:
    answers, ticks = iter(["", "", "", "x", "q"]), iter([10.0, 14.5, 20.0, 99.0])
    path = tmp_path / "people.csv"
    assert time_people.record("face_match", path, lambda _: next(answers), lambda: next(ticks)) == 1
    assert time_people.read(path) == {"staff_card_check": [], "face_match": [4.5]}
    lines = path.read_text().splitlines()
    assert lines[0] == "check,date,seconds,kept" and len(lines) == 3


# --- the measuring itself -------------------------------------------------------------------


@pytest.mark.skipif(shutil.which("node") is None, reason="needs Node.js")
def test_a_short_run_measures_everything_without_a_failure(tmp_path) -> None:
    """Checks that the measuring code still works, not how fast this computer is."""
    done = subprocess.run(
        [sys.executable, "-m", "research.benchmarks.run", "--runs", "1", "--warm-up", "1", "--trials", "2", "--out", str(tmp_path)],
        cwd=ROOT, capture_output=True, text=True, timeout=120,
    )
    assert done.returncode == 0, done.stderr
    times, trials, failures = analyse.read(tmp_path)
    assert trials > 0 and failures == 0
    expected = set(analyse.NAMES)
    if not json.loads((tmp_path / "environment.json").read_text())["face_check_measured"]:
        expected -= {"session_with_photo", "request_decision_with_photo", "face_reading", "face_embedding_only"}
    assert {name for name, _ in times} == expected
