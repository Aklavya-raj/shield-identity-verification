"""Phase 5 checkpoint: an example policy, a checked property, and a deliberately
faulty control policy that the solver catches."""

import itertools
import random
import sys
from dataclasses import replace
from pathlib import Path

import pytest

from backend import manage
from backend.config import BACKEND_DIR, Settings
from backend.main import create_app
from backend.policy import engine
from backend.policy.language import (
    NO_RULE,
    OUTCOMES,
    And,
    Condition,
    Is,
    Not,
    Or,
    Outcome,
    Policy,
    PolicyError,
    Rule,
    parse,
)
from backend.policy.machine import Ask, Machine, build
from backend.policy.proof import Finding, prove

RECORDS_DESK = BACKEND_DIR / "policy" / "records_desk.policy"
FAULTY = BACKEND_DIR / "policy" / "faulty_control.policy"
ABC = ("a", "b", "c")


def combinations(checks: tuple[str, ...]) -> list[dict[str, Outcome]]:
    return [
        dict(zip(checks, outcomes, strict=True))
        for outcomes in itertools.product(OUTCOMES, repeat=len(checks))
    ]


def statuses(findings: tuple[Finding, ...]) -> dict[str, str]:
    return {finding.property: finding.status for finding in findings}


def small(rules: str) -> Policy:
    return parse(f"policy small version 1 compulsory a, b, c {rules}", ABC)


def test_records_desk_policy_is_proved() -> None:
    checked = engine.load(RECORDS_DESK)
    assert set(statuses(checked.findings).values()) == {"proved"}
    assert checked.policy.compulsory == engine.REQUIRED


def test_records_desk_policy_on_every_combination() -> None:
    """Tries all 177,147 combinations directly, without the solver."""
    machine = engine.load(RECORDS_DESK).machine
    for evidence in combinations((*engine.REQUIRED, *engine.OPTIONAL)):
        outcomes = [evidence[check] for check in engine.REQUIRED]
        if "failed" in outcomes:
            expected = "DENY"
        elif evidence["holder_proof"] == "missing":
            expected = "REVIEW"
        else:
            differs = "failed" in [evidence[check] for check in engine.OPTIONAL]
            expected = "REVIEW" if differs else "DENY" if "missing" in outcomes else "GRANT"
        assert machine.run(evidence).result == expected, evidence


def test_solver_catches_the_faulty_policy() -> None:
    checked = engine.read(FAULTY)
    finding = checked.findings[0]
    assert (finding.property, finding.status) == ("grant_needs_all_evidence", "violated")
    # The combination it found really is granted, without the holder's proof.
    assert finding.example is not None
    assert finding.example["holder_proof"] != "passed"
    assert checked.machine.run(finding.example).result == "GRANT"
    with pytest.raises(PolicyError, match="grant_needs_all_evidence"):
        engine.load(FAULTY)


def test_the_faulty_policy_has_only_the_fault_it_names() -> None:
    """Otherwise the control would not show what leaving out the holder's proof does."""
    real = RECORDS_DESK.read_text().partition("policy records_desk")[2]
    faulty = FAULTY.read_text().partition("policy faulty_control")[2]
    without = "".join(
        line for line in real.splitlines(True) if not line.startswith("rule holder_proof_missing")
    )
    assert faulty.strip() == without.replace(", holder_proof\n", "\n").strip()
    broken = [f.property for f in engine.read(FAULTY).findings if f.status != "proved"]
    assert broken == ["grant_needs_all_evidence", "failure_means_deny"]


def test_no_answer_from_the_solver_is_not_a_proof() -> None:
    checked = engine.load(RECORDS_DESK)
    findings = prove(checked.policy, checked.machine, engine.REQUIRED, engine.OPTIONAL, 1)
    assert statuses(findings)["grant_needs_all_evidence"] == "inconclusive"
    assert not replace(checked, findings=findings).proved


def test_solver_notices_a_machine_that_differs_from_its_rules() -> None:
    checked = engine.load(RECORDS_DESK)
    states = list(checked.machine.states)
    for number, state in enumerate(states):
        if isinstance(state, Ask) and state.check == "not_revoked":
            states[number] = replace(state, next={**state.next, "failed": state.next["passed"]})
    findings = prove(checked.policy, Machine(tuple(states)), engine.REQUIRED)
    assert statuses(findings)["machine_matches_rules"] == "violated"
    assert statuses(findings)["grant_needs_all_evidence"] == "violated"


def meaning(condition: Condition, evidence: dict[str, Outcome]) -> bool:
    match condition:
        case Is(check, outcome):
            return evidence[check] == outcome
        case Not(part):
            return not meaning(part, evidence)
        case And(parts):
            return all(meaning(part, evidence) for part in parts)
        case Or(parts):
            return any(meaning(part, evidence) for part in parts)
    return condition


def random_condition(source: random.Random, depth: int = 3) -> str:
    kind = source.choice(["is", "is", "group", "not", "and", "or"]) if depth else "is"
    if kind == "is":
        return f"{source.choice(ABC)} is {source.choice(OUTCOMES)}"
    if kind == "group":
        return f"{source.choice(['any', 'every'])} compulsory is {source.choice(OUTCOMES)}"
    if kind == "not":
        return f"not ({random_condition(source, depth - 1)})"
    left, right = (random_condition(source, depth - 1) for _ in range(2))
    return f"({left} {kind} {right})"


def test_solver_agrees_with_trying_every_combination() -> None:
    """200 random policies, each judged by the solver and by direct enumeration."""
    source = random.Random(5)
    seen = set()
    for _ in range(200):
        policy = small(
            " ".join(
                f"rule r{n}: {source.choice(['grant', 'deny', 'review'])} "
                f"when {random_condition(source)}"
                for n in range(source.randint(1, 4))
            )
        )
        machine = build(policy, ABC)
        granted_wrongly = failure_allowed = granted = False
        for evidence in combinations(ABC):
            rule = next((r for r in policy.rules if meaning(r.condition, evidence)), None)
            decided = machine.run(evidence)
            expected = (rule.result, rule.name) if rule else ("DENY", NO_RULE)
            assert (decided.result, decided.rule) == expected
            granted |= decided.result == "GRANT"
            granted_wrongly |= decided.result == "GRANT" and set(evidence.values()) != {"passed"}
            failure_allowed |= decided.result != "DENY" and "failed" in evidence.values()
        found = statuses(prove(policy, machine, ABC))
        assert (found["grant_needs_all_evidence"] == "violated") == granted_wrongly
        assert (found["failure_means_deny"] == "violated") == failure_allowed
        assert (found["grant_is_possible"] == "proved") == granted
        assert found["machine_matches_rules"] == "proved"
        seen.add((granted_wrongly, failure_allowed, granted))
    assert len(seen) >= 4  # the random policies were not all of one kind


def test_missing_and_unknown_evidence_never_grants() -> None:
    machine = engine.load(RECORDS_DESK).machine
    assert machine.run({}).result == "REVIEW"
    all_passed: dict[str, Outcome] = dict.fromkeys(engine.REQUIRED, "passed")
    assert machine.run(all_passed).result == "GRANT"
    for check in engine.REQUIRED:
        without = {name: outcome for name, outcome in all_passed.items() if name != check}
        assert machine.run(without).result != "GRANT"
        assert machine.run({**without, check: "yes"}).result != "GRANT"  # type: ignore[dict-item]


def test_policy_that_ignores_a_failed_optional_check_is_refused() -> None:
    text = "\n".join(
        line for line in RECORDS_DESK.read_text().splitlines() if "face_differs" not in line
    )
    found = statuses(engine.check(text).findings)
    assert found["optional_failure_never_grants"] == "violated"
    assert found["grant_needs_all_evidence"] == "proved"


def test_when_no_rule_applies_the_result_is_deny() -> None:
    machine = build(small("rule ok: grant when every compulsory is passed"), ABC)
    decided = machine.run({"a": "passed", "b": "passed"})
    assert (decided.result, decided.rule) == ("DENY", NO_RULE)


@pytest.mark.parametrize(
    ("rules", "broken"),
    [
        ("rule no: deny when any compulsory is failed", "grant_is_possible"),
        (
            "rule ok: grant when every compulsory is passed"
            " rule never: review when every compulsory is passed",
            "rule_can_apply:never",
        ),
    ],
)
def test_useless_policies_are_noticed(rules: str, broken: str) -> None:
    policy = small(rules)
    assert statuses(prove(policy, build(policy, ABC), ABC))[broken] == "violated"


HEAD = "policy p version 1 compulsory a, b, c "
GOOD = "rule ok: grant when every compulsory is passed"


@pytest.mark.parametrize(
    "text",
    [
        "",
        "not a policy",
        HEAD,
        HEAD + "rule ok: allow when a is passed",
        HEAD + "rule ok: grant",
        HEAD + "rule ok: grant when a is maybe",
        HEAD + "rule ok: grant when a",
        HEAD + "rule ok: grant when a is passed or",
        HEAD + "rule ok: grant when (a is passed",
        HEAD + "rule ok: grant when a is passedor b is passed",
        HEAD + "rule ok: grant when d is passed",
        HEAD + "rule passed: grant when a is passed",
        HEAD + f"rule {NO_RULE}: deny when a is failed",
        HEAD + GOOD + " " + GOOD,
        HEAD + GOOD + " trailing",
        HEAD + GOOD + " \N{ZERO WIDTH SPACE}",
        "policy p version 1 " + GOOD,
        "policy p version 0 compulsory a " + GOOD,
        f"policy p version {'9' * 5000} compulsory a " + GOOD,
        "policy p version 1 compulsory a, a " + GOOD,
        "policy p version 1 compulsory a, d " + GOOD,
        "policy p version 1 compulsory a optional a " + GOOD,
        "policy p version 1 compulsory a optional d " + GOOD,
        "policy p version 1 compulsory a rule ok: grant when b is passed",
        f"policy {'p' * 21} version 1 compulsory a " + GOOD,
        HEAD + GOOD + " #" + "x" * 10_000,
    ],
)
def test_malformed_policy_is_refused(text: str) -> None:
    with pytest.raises(PolicyError):
        parse(text, ABC)


def test_policy_that_would_grow_out_of_hand_is_refused() -> None:
    with pytest.raises(PolicyError):
        engine.check(
            "policy deep version 1 compulsory format rule r: deny when "
            + "not " * 2_000
            + "format is failed"
        )


def test_too_many_states_are_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("backend.policy.machine.MAX_STATES", 3)
    with pytest.raises(PolicyError, match="states"):
        build(small(GOOD), ABC)


def test_conditions_follow_the_usual_order() -> None:
    """`not` binds tightest, then `and`, then `or`."""
    policy = small("rule r: deny when not a is passed and b is passed or c is passed")
    a, b, c = (Is(name, "passed") for name in ABC)
    assert policy.rules == (Rule("r", "DENY", Or((And((Not(a), b)), c))),)


@pytest.mark.parametrize("problem", ["faulty", "malformed", "not text", "no file"])
def test_service_does_not_start_without_a_proved_policy(
    settings: Settings,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    problem: str,
) -> None:
    path = tmp_path / "test.policy"
    if problem == "faulty":
        path = FAULTY
    elif problem == "malformed":
        path.write_text(RECORDS_DESK.read_text().replace("when every", "if every"))
    elif problem == "not text":
        path.write_bytes(b"\xff\xfe")
    unusable = replace(settings, policy_path=path)
    with pytest.raises(PolicyError):
        create_app(unusable)

    started: list[object] = []
    monkeypatch.setattr("uvicorn.run", lambda *args, **options: started.append(args))
    monkeypatch.setattr(manage, "Settings", lambda **_: unusable)
    monkeypatch.setattr(sys, "argv", ["manage", "serve"])
    assert manage.main() == 1
    assert "not started" in capsys.readouterr().out
    assert started == []


@pytest.mark.parametrize(("path", "exit_code"), [(RECORDS_DESK, 0), (FAULTY, 1), (Path("no"), 1)])
def test_check_policy_command(
    monkeypatch: pytest.MonkeyPatch, path: Path, exit_code: int
) -> None:
    monkeypatch.setattr(sys, "argv", ["manage", "check-policy", "--policy", str(path)])
    assert manage.main() == exit_code


def test_version_names_the_exact_text() -> None:
    text = RECORDS_DESK.read_text()
    original, changed = engine.check(text), engine.check(text + "# note\n")
    assert original.version.startswith("records_desk-3.")
    assert original.version != changed.version
    assert len(original.version) <= 40  # the column's size


def test_the_service_shows_the_policy_it_uses_and_no_way_to_change_it(client) -> None:
    shown = client.get("/policy").json()
    used = engine.load(RECORDS_DESK)
    assert (shown["version"], shown["text"]) == (used.version, used.text)
    assert (shown["required"], shown["optional"]) == (list(engine.REQUIRED), list(engine.OPTIONAL))
    assert [f["status"] for f in shown["findings"]] == ["proved"] * len(used.findings)
    for method in ("POST", "PUT", "PATCH", "DELETE"):
        assert client.request(method, "/policy").status_code == 405
