"""Phase 9 checkpoint: advice ranks only permitted checks, and never touches a decision."""

import itertools
import json
import math
import subprocess
import sys
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from backend.advice import ranking
from backend.advice.ranking import STRATEGIES, CheckEstimate, Estimates, Visit, advise
from backend.config import Settings
from backend.policy import engine
from backend.policy.engine import OPTIONAL, REQUIRED
from backend.policy.language import OUTCOMES
from backend.tests.conftest import Desk, code

ROOT = Path(__file__).parents[2]
PASSED = dict.fromkeys(REQUIRED, "passed")
UNUSUAL, USUAL = Visit(True, True), Visit(False, False)


@pytest.fixture(scope="module")
def policy() -> engine.CheckedPolicy:
    return engine.load(Settings().policy_path)


@pytest.fixture(scope="module")
def estimates() -> Estimates:
    loaded = ranking.load()
    assert loaded is not None
    return loaded


def order(advice: ranking.Advice) -> list[str]:
    return [item.check for item in advice.ranking]


# --- what the policy permits ----------------------------------------------------------------


def test_checks_are_permitted_only_while_they_could_change_the_decision(policy) -> None:
    for outcomes in itertools.product(OUTCOMES, repeat=len(REQUIRED)):
        evidence = dict(zip(REQUIRED, outcomes, strict=True))
        assert policy.permitted(evidence) == (OPTIONAL if evidence == PASSED else ())


def test_a_failed_or_tried_check_is_not_offered_again(policy) -> None:
    assert policy.permitted({**PASSED, "staff_card_check": "failed"}) == ()
    assert policy.permitted({**PASSED, "face_match": "passed"}) == OPTIONAL[1:]
    assert policy.permitted(PASSED, tried=("staff_card_check",)) == (OPTIONAL[0], OPTIONAL[2])


def test_waiting_for_a_required_check_does_not_make_it_optional(policy) -> None:
    waiting = {name: "passed" for name in REQUIRED if name != "holder_proof"}
    assert policy.permitted(waiting) == ()
    assert policy.permitted(waiting, pending=("holder_proof",)) == OPTIONAL
    assert policy.machine.run(waiting).result == "REVIEW"  # still no grant without it
    for known in ("failed", "missing"):
        assert policy.permitted({**waiting, "holder_proof": known}, pending=("holder_proof",)) == ()


@pytest.mark.parametrize("strategy", STRATEGIES)
def test_every_strategy_stays_within_the_same_policy(policy, estimates, strategy) -> None:
    """Every combination of two required checks and all optional ones."""
    names = ("not_revoked", "holder_proof", *OPTIONAL)
    for outcomes in itertools.product(OUTCOMES, repeat=len(names)):
        evidence = {**PASSED, **dict(zip(names, outcomes, strict=True))}
        before = policy.machine.run(evidence)
        for visit in (UNUSUAL, USUAL, Visit()):
            advice = advise(policy, evidence, visit, estimates, strategy)
            assert set(order(advice)) == set(policy.permitted(evidence))
            assert advice.recommended is None or advice.recommended == order(advice)[0]
            if evidence["holder_proof"] != "passed" or evidence["not_revoked"] != "passed":
                assert (advice.recommended, advice.ranking) == (None, ())
                assert "required check" in advice.reason
        assert policy.machine.run(evidence) == before


# --- the arithmetic -------------------------------------------------------------------------


def test_bayes_and_entropy_by_hand() -> None:
    check = CheckEstimate(
        {"passed": 0.1, "failed": 0.8, "missing": 0.1},
        {"passed": 0.9, "failed": 0.05, "missing": 0.05}, "test", 10.0, "test",
    )
    assert ranking.update(0.5, check, "passed") == pytest.approx(0.1)
    assert ranking.update(0.2, check, "failed") == pytest.approx(0.16 / 0.20)
    assert ranking.uncertainty(0.5) == 1
    assert ranking.uncertainty(0.0) == ranking.uncertainty(1.0) == 0
    # Mutual information, worked out the other way round: H(outcome) - H(outcome | who it is).
    attack = 0.3
    entropy = lambda shares: -sum(p * math.log2(p) for p in shares)  # noqa: E731
    mixed = [attack * check.attack[o] + (1 - attack) * check.genuine[o] for o in OUTCOMES]
    expected = entropy(mixed) - attack * entropy(check.attack.values()) - (1 - attack) * entropy(check.genuine.values())
    assert ranking.information_gain(attack, check) == pytest.approx(expected)


def test_a_check_that_says_nothing_has_no_gain() -> None:
    same = {"passed": 0.5, "failed": 0.3, "missing": 0.2}
    assert ranking.information_gain(0.4, CheckEstimate(same, same, "", 1, "")) == pytest.approx(0)


def test_each_strategy_orders_by_its_own_rule(policy, estimates) -> None:
    def ranked(strategy, visit=UNUSUAL):
        return advise(policy, PASSED, visit, estimates, strategy)

    assert tuple(order(ranked("fixed_order"))) == policy.policy.optional
    assert tuple(order(ranked("rule_order"))) == ranking.rule_order(UNUSUAL) != ranking.rule_order(USUAL)
    gains = [item.gain_bits for item in ranked("information_gain").ranking]
    assert gains == sorted(gains, reverse=True)
    rates = [item.gain_bits / item.seconds for item in ranked("gain_per_second").ranking]
    assert rates == sorted(rates, reverse=True)
    assert order(ranked("gain_per_second")) != order(ranked("information_gain"))


def test_zero_and_unknown_times(policy, estimates) -> None:
    def with_seconds(**times):
        checks = {n: replace(c, seconds=times.get(n, c.seconds)) for n, c in estimates.checks.items()}
        return advise(policy, PASSED, UNUSUAL, replace(estimates, checks=checks), "gain_per_second")

    assert order(with_seconds(registered_phone_code=0.0))[0] == "registered_phone_code"
    unknown = with_seconds(face_match=None)
    assert order(unknown)[-1] == "face_match"
    assert "How long it takes is not known." in unknown.ranking[-1].reason


def test_a_check_without_figures_is_ranked_last(policy, estimates) -> None:
    checks = {n: c for n, c in estimates.checks.items() if n != "staff_card_check"}
    for strategy in ("information_gain", "gain_per_second"):
        last = advise(policy, PASSED, UNUSUAL, replace(estimates, checks=checks), strategy).ranking[-1]
        assert (last.check, last.gain_bits) == ("staff_card_check", None)
        assert "no figures" in last.reason


# --- when to ask ----------------------------------------------------------------------------


def test_unknown_details_lead_to_a_check_and_are_called_a_guess(policy, estimates) -> None:
    usual = advise(policy, PASSED, USUAL, estimates, "information_gain")
    assert (usual.recommended, usual.low_confidence) == (None, False)
    for visit in (Visit(), Visit(False, None), Visit(None, False)):
        advice = advise(policy, PASSED, visit, estimates, "information_gain")
        assert advice.recommended is not None and advice.low_confidence
        assert "rough guess" in advice.reason
    assert ranking.starting_estimate(Visit(), estimates) == (estimates.base_rate, True)


def test_a_pass_lowers_the_estimate_and_ends_the_questions(policy, estimates) -> None:
    before = advise(policy, PASSED, Visit(), estimates, "information_gain")
    after = advise(policy, {**PASSED, "staff_card_check": "passed"}, Visit(), estimates, "information_gain")
    assert after.attack_estimate < before.attack_estimate
    assert after.recommended is None


def test_unavailable_checks(policy, estimates) -> None:
    one = advise(policy, PASSED, UNUSUAL, estimates, "fixed_order", unavailable={"face_match": "No camera."})
    assert "face_match" in one.permitted and "face_match" not in order(one)
    assert one.unavailable == {"face_match": "No camera."}
    none = advise(policy, PASSED, UNUSUAL, estimates, "fixed_order", unavailable=dict.fromkeys(OPTIONAL, "-"))
    assert (none.recommended, none.ranking) == (None, ())
    assert "policy decides" in none.reason


def test_without_estimates_the_fixed_order_is_used(policy, tmp_path) -> None:
    good = json.loads(ranking.ESTIMATES.read_text())
    bad = tmp_path / "estimates.json"
    assert ranking.load(bad) is None
    for change in (
        {"base_rate": 0}, {"base_rate": "x"}, {"by_signs": [0.1]}, {"checks": None}, {"checks": {"face_match": {}}},
        {"checks": {"face_match": {**good["checks"]["face_match"], "seconds": -1}}},
        {"checks": {"face_match": {**good["checks"]["face_match"], "attack": dict.fromkeys(OUTCOMES, 0.5)}}},
    ):
        bad.write_text(json.dumps(good | change))
        assert ranking.load(bad) is None, change
    advice = advise(policy, PASSED, UNUSUAL, None, "gain_per_second")
    assert tuple(order(advice)) == policy.policy.optional
    assert advice.recommended == policy.policy.optional[0]
    assert advice.low_confidence and "no estimates" in advice.reason


# --- the service ----------------------------------------------------------------------------


def ask(desk: Desk, session: str, document: dict[str, str], **more: Any) -> Any:
    return desk.client.post(f"/verification-sessions/{session}/advice", json={"credential": document, **more})


@pytest.fixture
def presented(desk: Desk) -> tuple[str, dict[str, str]]:
    return desk.session(), desk.document(desk.credential()["id"])


def test_permitted_checks_ranking_and_decision_for_one_request(desk: Desk, presented) -> None:
    session, document = presented
    challenge = desk.challenge(session)
    reply = ask(desk, session, document, visit={"new_network": True, "new_country": True})
    assert reply.status_code == 200, reply.text
    advice = reply.json()
    assert advice["permitted"] == list(OPTIONAL)
    assert [item["check"] for item in advice["unavailable"]] == ["registered_phone_code", "face_match"]
    assert advice["recommended"] == "staff_card_check"
    assert (advice["policy_result_now"], advice["policy_reason_now"]) == ("REVIEW", "holder_proof_missing")
    assert desk.audit()[0]["action"] == "check_advised"

    decision = desk.client.post(
        f"/verification-sessions/{session}/decision",
        json={"credential": document, "holder_proof": desk.prove(challenge, document), "staff_card": "matches"},
    ).json()
    assert (decision["result"], decision["checks"]["staff_card_check"]) == ("GRANT", "passed")
    assert decision["policy_version"] == advice["policy_version"]


@pytest.mark.parametrize(("card", "result", "reason"), [
    ("matches", "GRANT", "all_checks_passed"), ("differs", "REVIEW", "card_differs"), (None, "GRANT", "all_checks_passed"),
])
def test_the_card_can_send_to_review_but_ignoring_advice_changes_nothing(
    desk: Desk, presented, card, result, reason
) -> None:
    session, document = presented
    proof = desk.prove(desk.challenge(session), document)
    ask(desk, session, document, visit={"new_network": True, "new_country": True})
    body = {"credential": document, "holder_proof": proof, "staff_card": card}
    decision = desk.client.post(f"/verification-sessions/{session}/decision", json=body).json()
    assert (decision["result"], decision["reason"]) == (result, reason)


def test_a_matching_card_does_not_replace_the_holder_proof(desk: Desk, presented) -> None:
    session, document = presented
    for proof, expected in ((None, "REVIEW"), ("wrong", "DENY")):
        session = desk.session()
        challenge = desk.challenge(session)
        body = {
            "credential": document, "staff_card": "matches",
            "holder_proof": proof and desk.prove(challenge, document, label="another wallet"),
        }
        decision = desk.client.post(f"/verification-sessions/{session}/decision", json=body).json()
        assert (decision["result"], decision["checks"]["staff_card_check"]) == (expected, "not_reached")


def test_no_check_is_offered_for_a_refused_credential(desk: Desk) -> None:
    credential = desk.credential()
    document = desk.document(credential["id"])
    desk.revoke(credential["id"])
    advice = ask(desk, desk.session(), document, visit={"new_network": True, "new_country": True}).json()
    assert (advice["permitted"], advice["ranking"], advice["recommended"]) == ([], [], None)
    assert advice["policy_result_now"] == "DENY"
    assert "required check failed" in advice["reason"]


def test_advice_does_not_use_up_the_request_or_reopen_a_session(desk: Desk, presented) -> None:
    session, document = presented
    proof = desk.prove(desk.challenge(session), document)
    for strategy in STRATEGIES:
        assert ask(desk, session, document, strategy=strategy, photo_taken=True).status_code == 200
    assert desk.decide(session, document, proof).json()["result"] == "GRANT"
    assert code(ask(desk, session, document)) == "session_decided"


def test_an_answer_or_an_unknown_strategy_is_refused(desk: Desk, presented) -> None:
    session, document = presented
    for more in ({"strategy": "best"}, {"attack_estimate": 0.0}, {"staff_card": "passed"}, {"visit": {"risk": 1}}):
        assert ask(desk, session, document, **more).status_code == 422


# --- the evaluation -------------------------------------------------------------------------


def test_the_evaluation_repeats_and_breaks_no_required_check() -> None:
    pytest.importorskip("xgboost")
    done = subprocess.run(
        [sys.executable, "-m", "research.adaptive.evaluate", "--check"],
        cwd=ROOT, capture_output=True, text=True, timeout=120,
    )
    assert done.returncode == 0, done.stdout + done.stderr
    saved = json.loads((ROOT / "research/results/adaptive/metrics.json").read_text())
    runs = [*saved["for_reference"].values(), *(r for group in saved["strategies"].values() for r in group.values())]
    assert len(runs) == 2 + 2 * len(STRATEGIES)
    for run in runs:
        assert run["stopped_sessions"] > 0
        assert run["grants_without_every_required_check"] == 0
        assert run["checks_asked_after_a_required_check_did_not_pass"] == 0
        assert (run["genuine_sessions"], run["stopped_results"]) == (runs[0]["genuine_sessions"], runs[0]["stopped_results"])


def test_only_validation_people_are_in_the_evaluation() -> None:
    import csv

    with (ROOT / "research/risk_models/frozen/people.csv").open() as file:
        groups = {row["subject_id"]: row["split"] for row in csv.DictReader(file)}
    with (ROOT / "research/adaptive/frozen/validation.csv").open() as file:
        people = {row["subject_id"] for row in csv.DictReader(file)}
    assert len(people) == 231
    assert {groups[person] for person in people} == {"validation"}
