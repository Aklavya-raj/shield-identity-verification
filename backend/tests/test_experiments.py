"""Phase 12: the plan was kept, every strategy saw the same sessions, and the numbers repeat."""

import csv
import gzip
import json
from collections import Counter

import numpy as np
import pytest

pytest.importorskip("xgboost")

from backend.advice import ranking  # noqa: E402
from backend.advice.ranking import STRATEGIES  # noqa: E402
from backend.policy.engine import REQUIRED  # noqa: E402
from research.experiments import compare, live, play, sessions  # noqa: E402
from research.experiments.play import Played, Player, Setup  # noqa: E402

USUAL = ranking.load().ask_from


def row(**changes: str) -> dict[str, str]:
    return {
        "session_id": "s", "subject_id": "p", "scenario": "normal", "genuine": "1", "first_visit": "1",
        "new_network": "0", "new_country": "0", "requests_sent": "1", "reply_seconds": "7", "service_ms": "20",
        "face_match": "passed", "face_match_seconds": "5", "staff_card_check": "passed", "staff_card_check_seconds": "15",
        "registered_phone_code": "passed", "registered_phone_code_seconds": "20",
    } | changes


def player(strategy: str, **changes) -> Player:
    return Player(Setup(strategy, USUAL, **changes), ranking.load())


@pytest.fixture(scope="module")
def metrics() -> dict:
    return json.loads((compare.RESULTS / "metrics.json").read_text())


@pytest.fixture(scope="module")
def heldout() -> list[dict[str, str]]:
    return sessions.read("heldout")


# --- the plan and the saved results ---------------------------------------------------------


def test_the_frozen_plan_follows_from_the_validation_sessions() -> None:
    assert json.loads(json.dumps(compare.freeze())) == compare.read_protocol()


def test_every_number_repeats_from_the_saved_sessions(capsys) -> None:
    assert compare.main(["--check"]) == 0
    assert "Same as the saved results" in capsys.readouterr().out


def test_a_change_after_freezing_is_noticed(monkeypatch, tmp_path) -> None:
    other = tmp_path / "estimates.json"
    other.write_text(ranking.ESTIMATES.read_text() + " ")
    monkeypatch.setattr(ranking, "ESTIMATES", other)
    with pytest.raises(SystemExit, match="estimates"):
        compare.read_protocol()


def test_every_strategy_saw_the_same_sessions(heldout) -> None:
    with gzip.open(compare.RESULTS / "each_session.csv.gz", "rt", newline="") as file:
        done = list(csv.DictReader(file))
    assert [d["session_id"] for d in done] == [r["session_id"] for r in heldout]
    assert set(done[0]) == {"session_id", *(f"{at}.{s}" for at in ("usual", "strict") for s in STRATEGIES)}
    assert all(all(d.values()) for d in done)


def test_denominators_by_hand(heldout, metrics) -> None:
    kinds = Counter(r["scenario"] for r in heldout)
    found = metrics["operating_points"]["usual"]["strategies"]["fixed_order"]
    genuine = sum(r["genuine"] == "1" for r in heldout)
    assert found["false_rejection"]["of"] == found["genuine_sent_to_review"]["of"] == genuine
    assert found["false_acceptance_all"]["of"] == len(heldout) - genuine
    assert found["false_acceptance_wallet"]["of"] == kinds["borrowed_wallet"] + kinds["relayed_request"]
    assert found["served_sent_to_review"]["of"] == found["seconds"]["of"] == kinds["normal"] + kinds["slow_reply"]
    # Denied although genuine: only those whose credential really is out of date.
    assert found["false_rejection"]["count"] == kinds["expired_credential"] + kinds["outdated_reference"]


def test_no_required_check_was_skipped_anywhere(metrics) -> None:
    def every(found) -> list[dict]:
        if not isinstance(found, dict):
            return []
        mine = [found] if "grants_without_every_required_check" in found else []
        return mine + [x for value in found.values() for x in every(value)]

    runs = every(metrics)
    assert len(runs) == 32
    assert sum(r["grants_without_every_required_check"] + r["checks_asked_after_a_required_check_did_not_pass"] for r in runs) == 0
    trials = compare.read_trials()
    assert len(trials) == 100 * 2 * 4 and len({t["seed"] for t in trials}) == 100
    assert {t["violations"] for t in trials} == {"0"}


def test_a_broken_policy_would_be_counted(monkeypatch) -> None:
    rows = [row(), *(row(genuine="0", scenario=s) for s in compare.WALLET_ATTACKS)]
    groups = compare.Groups(rows)
    missing = dict.fromkeys(REQUIRED, "passed") | {"holder_proof": "missing"}
    monkeypatch.setattr(play, "required", lambda scenario: missing)
    monkeypatch.setattr(type(play.policy.machine), "run", lambda self, evidence: Played("GRANT", (), False, 0))
    monkeypatch.setattr(Player, "_next", lambda self, evidence, visit, asked, *rest: None if asked else "face_match")
    found = compare.point(groups, compare.run(rows, Setup("fixed_order", USUAL), ranking.load()))
    assert found["grants_without_every_required_check"] == 3
    assert found["checks_asked_after_a_required_check_did_not_pass"] == 3


def test_the_real_service_did_the_same() -> None:
    with (compare.RESULTS / "live.csv").open(newline="") as file:
        rows = list(csv.DictReader(file))
    assert len(rows) == len(STRATEGIES) * len(live.VISITS) * 9 + len(live.REFUSED)
    assert all(r["same"] == "1" and r["live_result"] == r["offline_result"] for r in rows)


# --- the player -----------------------------------------------------------------------------


def test_the_photo_says_nothing_until_the_decision() -> None:
    assert player("fixed_order").play(row()).asked == ("face_match", "staff_card_check")
    bad = player("fixed_order").play(row(face_match="failed"))
    assert (bad.result, bad.asked) == ("REVIEW", ("face_match", "staff_card_check"))
    assert player("fixed_order", photo_known_at_once=True).play(row()).asked == ("face_match",)
    assert player("information_gain").play(row()).asked == ("staff_card_check",)


def test_the_phone_code_is_asked_for_only_in_its_own_experiment() -> None:
    nothing = row(face_match="missing", staff_card_check="missing")
    assert "registered_phone_code" not in player("fixed_order").play(nothing).asked
    assert "registered_phone_code" in player("fixed_order", with_phone_code=True).play(nothing).asked


def test_sessions_with_the_same_outcomes_but_another_order_are_not_mixed_up() -> None:
    random = player("information_gain", random_order=True)
    firsts = Counter(random.play(row(session_id=f"s{i}")).asked[0] for i in range(400))
    assert set(firsts) == {"face_match", "staff_card_check"} and min(firsts.values()) > 120


def test_seconds_by_hand() -> None:
    one = row(requests_sent="2")
    assert play.seconds(one, ("staff_card_check",)) == pytest.approx(play.SCAN_SECONDS + 60 + 7 + 0.02 + 15)
    assert play.seconds(row(reply_seconds=""), ()) == pytest.approx(play.SCAN_SECONDS + 60 + 0.02)


# --- the statistics -------------------------------------------------------------------------


def test_equal_strategies_differ_by_exactly_nothing_and_others_do_not(heldout) -> None:
    some, estimates = heldout[:3000], ranking.load()
    runs = {s: compare.run(some, Setup(s, USUAL), estimates) for s in STRATEGIES}
    found = compare.compare(some, runs, 1)["differences"]
    assert found["information_gain minus rule_order"]["extra_seconds"] == {"difference": 0.0, "interval": [0.0, 0.0]}
    d = found["gain_per_second minus information_gain"]["extra_seconds"]
    assert d["interval"][0] < d["difference"] < d["interval"][1]


def test_people_are_drawn_whole() -> None:
    rows = [row(subject_id=p) for p in "aaaaaaaaab"]
    groups = compare.Groups(rows)
    means = compare.Resampler(groups, 0).mean(np.array([1.0] * 9 + [0.0]), groups.served)
    assert set(means.round(3)) == {0.0, 0.9, 1.0}


def test_shifting_moves_one_level_and_keeps_the_order() -> None:
    chances = [0.1, None, 0.5, 0.8, 0.9]
    moved = compare.shifted(chances, 0.8, USUAL)
    assert moved[1] is None and moved[3] == USUAL
    kept = [m for m in moved if m is not None]
    assert kept == sorted(kept)


def test_a_longer_photo_saves_less(metrics) -> None:
    saved = {(w["face_fails_genuine"], w["photo_seconds"]): w["seconds_saved_per_session"] for w in metrics["what_if"]}
    assert saved[0.1, 2.0] > saved[0.1, 5.0] > saved[0.1, 8.0] > saved[0.1, 12.0] > 0


def test_a_trial_draws_people_and_takeovers_again() -> None:
    users = {name: [{"n": name}] for name in "abcdefgh"}
    takeovers = [{"user": name} for name in "uvwxyz"]
    people, drawn = sessions.resampled(users, takeovers, 3)
    assert len(people) == 8 and len(drawn) == 6
    assert len({name.split("/")[0] for name in people}) < 8
    assert all(rows == users[name.split("/")[0]] for name, rows in people.items())
    assert len({t["user"] for t in drawn}) == 6  # a repeated takeover counts as another person


def test_thresholds_are_chosen_without_held_out_sessions(monkeypatch) -> None:
    real, opened = sessions.read, []
    monkeypatch.setattr(sessions, "read", lambda name: opened.append(name) or real(name))
    compare.freeze()
    assert set(opened) == {"validation"}


def _people_read(tmp_path, group: str) -> set[str]:
    path = tmp_path / "logins.csv"
    with path.open("w", newline="") as file:
        writer = csv.DictWriter(file, ("group", "user", "takeover", *sessions.simulator.CONTEXT))
        writer.writeheader()
        for who in "AB":
            writer.writerows([{"group": who, "user": who, "takeover": 0, **dict.fromkeys(sessions.simulator.CONTEXT, 0)}] * 5)
    return set(sessions.simulator.read_features(path, group)[0])


def test_the_comparison_uses_group_b_people_only(tmp_path) -> None:
    assert compare.read_protocol()["heldout"]["group"] == "B"
    assert _people_read(tmp_path, "B") == {"B"}
