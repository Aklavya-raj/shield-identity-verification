"""The simulated sessions: repeatable, split by person, and without answers in the inputs.

These tests use a small invented login table, so they do not need the 1.1 GB download.
"""

import copy
import csv
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from backend.config import Settings
from backend.policy import engine
from research.simulation import login_patterns, simulate
from research.simulation.scenarios import BY_NAME, SCENARIOS

FOLDER = Path(simulate.__file__).parent
SERVICE = json.loads((FOLDER / "service_results.json").read_text())
FACES = json.loads(simulate.FACE_RESULTS.read_text())


def login(**changes: float) -> dict[str, float]:
    usual = dict.fromkeys(simulate.CONTEXT, 0.0) | {"hour": 10.0, "days_since_last": 1.0}
    return usual | changes


@pytest.fixture(scope="module")
def people() -> dict[str, list[dict[str, float]]]:
    source = np.random.default_rng(1)
    return {
        f"user{n}": [login(first_visit=1.0, days_since_last=0.0)]
        + [
            login(hour=float(source.integers(24)), new_network=float(source.random() < 0.1))
            for _ in range(int(source.integers(4, 12)))
        ]
        for n in range(500)
    }


@pytest.fixture(scope="module")
def takeovers() -> list[dict[str, Any]]:
    # The time since the last login marks which takeover a session was copied from.
    return [
        {"user": f"victim{n}", **login(new_network=1.0, new_country=1.0, days_since_last=1000.0 + n)}
        for n in range(20)
    ]


def run(people, takeovers, count=3000, seed=7):
    return simulate.simulate(people, takeovers, SERVICE, FACES, count, seed)


@pytest.fixture(scope="module")
def made(people, takeovers):
    return run(people, takeovers)


def test_the_same_seed_gives_the_same_data_and_another_seed_does_not(people, takeovers, made):
    assert run(people, takeovers) == made
    assert run(people, takeovers, seed=8) != made


def test_nobody_is_in_two_splits_and_the_splits_have_the_planned_sizes(made):
    homes = defaultdict(set)
    for row in made[0]:
        homes[row["subject_id"]].add(row["split"])
    assert all(len(splits) == 1 for splits in homes.values())
    counts = {name: sum(splits == {name} for splits in homes.values()) for name, _ in simulate.SPLITS}
    for name, share in simulate.SPLITS:
        assert counts[name] / len(homes) == pytest.approx(share, abs=0.01)


def test_a_real_takeover_is_reused_in_one_split_only(made):
    homes = defaultdict(set)
    for row in made[0]:
        if row["days_since_last"] >= 1000:
            homes[row["days_since_last"]].add(row["split"])
    assert len(homes) > 10
    assert all(len(splits) == 1 for splits in homes.values())


def test_decisions_are_those_the_real_service_gave(made):
    for row, label in zip(made[0], made[1], strict=True):
        measured = SERVICE["outcomes"][label["scenario"]]
        assert (label["policy_result"], label["policy_reason"]) == (measured["result"], measured["reason"])
        assert label["genuine"] == int(BY_NAME[label["scenario"]].genuine)
        assert row["passed_compulsory"] == int(measured["result"] == "GRANT")


def test_the_measured_decisions_hold_under_the_current_policy():
    """Measured under version 2. The timings stay, because the frozen sessions use them."""
    assert SERVICE["policy_version"] == "records_desk-2.5e676d64"
    assert set(SERVICE["outcomes"]) == set(BY_NAME)
    machine = engine.load(Settings().policy_path).machine
    for name, found in SERVICE["outcomes"].items():
        evidence = {check: "missing" if o == "not_reached" else o for check, o in found["checks"].items()}
        assert machine.run(evidence).result == found["result"], name


def test_inputs_hold_no_answers(made):
    answers = {"scenario", "genuine", "policy_result", "policy_reason", "result", "check"}
    assert not answers & set(made[0][0])
    assert not {"split", "passed_compulsory", "session_id", "subject_id", "service_ms"} & set(simulate.INPUTS)
    assert set(simulate.INPUTS) < set(simulate.SESSION_FIELDS)


def test_scenarios_appear_about_as_often_as_planned(made):
    assert sum(s.share for s in SCENARIOS) == pytest.approx(1)
    later = [l["scenario"] for s, l in zip(made[0], made[1], strict=True) if not s["first_visit"]]
    for scenario in SCENARIOS:
        allowed = 4 * (scenario.share * (1 - scenario.share) / len(later)) ** 0.5
        assert later.count(scenario.name) / len(later) == pytest.approx(scenario.share, abs=allowed)


def test_a_first_visit_is_never_an_attack(made):
    first = [l["genuine"] for s, l in zip(made[0], made[1], strict=True) if s["first_visit"]]
    assert first and all(first)


def test_a_borrowed_wallet_keeps_the_students_own_pattern(made):
    borrowed = [
        s for s, l in zip(made[0], made[1], strict=True) if l["scenario"] == "borrowed_wallet"
    ]
    relayed = [
        s for s, l in zip(made[0], made[1], strict=True) if l["scenario"] == "relayed_request"
    ]
    assert borrowed and not any(row["new_country"] for row in borrowed)
    assert relayed and all(row["new_country"] for row in relayed)


def test_face_results_follow_the_measured_error_rates(made):
    genuine = {l["session_id"] for l in made[1] if l["genuine"]}
    seen = [
        row["result"]
        for row in made[2]
        if row["check"] == "face_match" and row["session_id"] in genuine and row["result"] != "missing"
    ]
    assert seen.count("failed") / len(seen) == pytest.approx(
        FACES["test"]["false_non_match_rate"], abs=0.04
    )
    assert {r["basis"] for r in made[2] if r["check"] != "face_match"} == {"assumed"}


def test_good_data_is_accepted(made):
    assert set(simulate.check(*made)) == set(simulate.INPUTS)


@pytest.mark.parametrize(
    ("spoil", "message"),
    [
        (lambda s, l, c: s[1].update(session_id=s[0]["session_id"]), "repeated"),
        (lambda s, l, c: l.reverse(), "labels do not line up"),
        (lambda s, l, c: c.pop(), "optional checks do not line up"),
        (lambda s, l, c: s[0].update(split="test"), "two splits"),
        (lambda s, l, c: s[0].update(genuine=1), "impossible value"),
        (lambda s, l, c: s[0].update(hour=24), "impossible value"),
        (lambda s, l, c: s[0].update(reply_seconds=61.0), "impossible value"),
        (lambda s, l, c: s[0].update(passed_compulsory=1 - s[0]["passed_compulsory"]), "impossible"),
    ],
)
def test_spoiled_data_is_refused(made, spoil, message):
    spoiled = copy.deepcopy(made)
    spoil(*spoiled)
    with pytest.raises(SystemExit, match=message):
        simulate.check(*spoiled)


def test_an_input_that_gives_the_answer_away_is_refused(made):
    spoiled = copy.deepcopy(made)
    for row, label in zip(spoiled[0], spoiled[1], strict=True):
        row["failed_tries_24h"] = 5 * (1 - label["genuine"])
    with pytest.raises(SystemExit, match="gives the answer away"):
        simulate.check(*spoiled)


def test_too_little_login_data_is_refused(people, takeovers):
    with pytest.raises(SystemExit, match="gives only"):
        run(people, takeovers, count=20_000)
    with pytest.raises(SystemExit, match="too few takeovers"):
        run(people, takeovers[:2])


def test_only_group_a_users_reach_the_simulator(tmp_path):
    path = tmp_path / "login_features.csv"
    with path.open("w", newline="") as file:
        writer = csv.DictWriter(file, login_patterns.FIELDS)
        writer.writeheader()
        for group in "AB":
            for takeover in (0, 1):
                for _ in range(5):
                    writer.writerow(
                        {"group": group, "user": f"{group}{takeover}", "takeover": takeover, **login()}
                    )
    users, attacks = simulate.read_features(path)
    assert set(users) == {"A0"}
    assert {row["user"] for row in attacks} == {"A1"}


# --- reading the login data ---------------------------------------------------------------


def entry(
    number: int, at: str, *, country="NO", network="1", browser="Chrome 81.0.4", ok=True, attack=False, taken=False
) -> list[str]:
    return [
        str(number), at, "u", "", "10.0.0.1", country, "-", "-", network, "agent, with comma",
        browser, "iOS 13.4", "mobile", str(ok), str(attack), str(taken),
    ]


def test_each_login_is_compared_only_with_earlier_ones():
    rows = [
        entry(3, "2020-03-04 09:00:00.000", network="2", browser="Chrome 90.1"),
        entry(1, "2020-03-01 09:00:00.000"),
        entry(2, "2020-03-04 08:00:00.000", ok=False),
        entry(4, "2020-03-02 08:00:00.000", ok=False),  # more than a day before
    ]
    first, second = login_patterns.features("u", rows)
    assert (first["first_visit"], first["new_network"], first["days_since_last"]) == (1, 0, 0.0)
    assert (second["first_visit"], second["new_network"], second["new_country"]) == (0, 1, 0)
    assert second["new_device"] == 0  # a browser update is not a new device
    assert (second["days_since_last"], second["failed_tries_24h"]) == (3.0, 1)


def test_an_attackers_device_does_not_become_a_known_one():
    rows = [
        entry(1, "2020-03-01 09:00:00.000"),
        entry(2, "2020-03-02 09:00:00.000", country="XX", taken=True),
        entry(3, "2020-03-03 09:00:00.000", country="XX"),
    ]
    _, attack, after = login_patterns.features("u", rows)
    assert (attack["takeover"], attack["new_country"]) == (1, 1)
    assert (after["takeover"], after["new_country"], after["days_since_last"]) == (0, 1, 2.0)


def test_a_login_from_an_attack_address_without_a_takeover_is_left_out():
    rows = [entry(1, "2020-03-01 09:00:00.000"), entry(2, "2020-03-02 09:00:00.000", attack=True)]
    assert len(list(login_patterns.features("u", rows))) == 1


def test_users_are_divided_evenly_and_always_the_same_way():
    groups = [login_patterns.group_of(str(n)) for n in range(4000)]
    assert groups == [login_patterns.group_of(str(n)) for n in range(4000)]
    assert groups.count("A") / 4000 == pytest.approx(0.5, abs=0.03)
