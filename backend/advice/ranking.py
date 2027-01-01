"""Suggest which optional check to do next. Advice only: nothing here can decide.

The policy says which checks are permitted. This module only puts those in order and
says whether one is worth asking for. All four strategies share the same starting
estimate and the same stopping rule, so they differ in the order alone.

The estimates (estimates.json) are made from simulated training sessions by
research/adaptive/prepare.py. See research/adaptive/README.md.
"""

import json
import logging
import math
from collections.abc import Collection, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, get_args

from backend.policy.engine import OPTIONAL, CheckedPolicy
from backend.policy.language import OUTCOMES, Outcome

logger = logging.getLogger("shield")

ESTIMATES = Path(__file__).parent / "estimates.json"
Strategy = Literal["fixed_order", "rule_order", "information_gain", "gain_per_second"]
STRATEGIES: tuple[Strategy, ...] = get_args(Strategy)
# A check given as taking no time is counted as this long, so that nothing is divided by zero.
SHORTEST_SECONDS = 1.0

NAMES = {
    "face_match": "Compare a photo of the person with the enrolled face",
    "staff_card_check": "Compare the person with their university card",
    "registered_phone_code": "Send a code to the registered phone",
}


@dataclass(frozen=True)
class CheckEstimate:
    attack: Mapping[Outcome, float]  # how often each outcome, when it is not the student
    genuine: Mapping[Outcome, float]
    outcome_basis: str
    seconds: float | None
    seconds_basis: str


@dataclass(frozen=True)
class Estimates:
    base_rate: float  # share of attacks among visits that passed every required check
    by_signs: tuple[float, float, float]  # the same, by number of unusual signs
    checks: Mapping[str, CheckEstimate]

    @property
    def ask_from(self) -> float:
        """Ask for a check when an attack is at least as likely as on an average visit."""
        return self.base_rate


@dataclass(frozen=True)
class Visit:
    """Signs known about the visit. None means not known."""

    new_network: bool | None = None
    new_country: bool | None = None


@dataclass(frozen=True)
class Ranked:
    check: str
    gain_bits: float | None
    seconds: float | None
    seconds_basis: str | None
    reason: str


@dataclass(frozen=True)
class Advice:
    permitted: tuple[str, ...]
    ranking: tuple[Ranked, ...]
    recommended: str | None
    reason: str
    attack_estimate: float | None
    ask_from: float | None
    low_confidence: bool
    unavailable: Mapping[str, str] = field(default_factory=dict)


# --- estimates ------------------------------------------------------------------------------


def read(content: str) -> Estimates:
    """Raises ValueError, KeyError or TypeError if anything is missing or makes no sense."""
    raw = json.loads(content)

    def share(value: float) -> float:
        if not 0 < float(value) < 1:
            raise ValueError("A share must be between 0 and 1.")
        return float(value)

    def outcomes(given: dict[str, float]) -> dict[Outcome, float]:
        shares = {outcome: share(given[outcome]) for outcome in OUTCOMES}
        if abs(sum(shares.values()) - 1) > 0.001:
            raise ValueError("The shares of a check's outcomes must add up to 1.")
        return shares

    def seconds(value: float | None) -> float | None:
        if value is None:
            return None
        if not math.isfinite(value) or value < 0:
            raise ValueError("A time must not be negative.")
        return float(value)

    none, one, two = (share(value) for value in raw["by_signs"])
    return Estimates(
        base_rate=share(raw["base_rate"]),
        by_signs=(none, one, two),
        checks={
            name: CheckEstimate(
                outcomes(item["attack"]),
                outcomes(item["genuine"]),
                str(item["outcome_basis"]),
                seconds(item["seconds"]),
                str(item["seconds_basis"]),
            )
            for name, item in raw["checks"].items()
            if name in OPTIONAL
        },
    )


def load(path: Path = ESTIMATES) -> Estimates | None:
    """None if the file cannot be used. Advice then falls back to the policy's order."""
    try:
        return read(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        logger.warning("No check estimates, so advice uses the fixed order: %s", type(error).__name__)
        return None


# --- the arithmetic -------------------------------------------------------------------------


def starting_estimate(visit: Visit, estimates: Estimates) -> tuple[float, bool]:
    """The chance of an attack before any optional check, and whether it rests on a guess.

    If a sign is not known, the average is used, or more if a known sign is unusual.
    """
    signs = (visit.new_network, visit.new_country)
    found = estimates.by_signs[sum(sign is True for sign in signs)]
    if None in signs:
        return max(estimates.base_rate, found), True
    return found, False


def update(attack: float, check: CheckEstimate, outcome: Outcome) -> float:
    """Bayes' rule: the chance of an attack once this outcome has been seen."""
    if_attack = attack * check.attack[outcome]
    return if_attack / (if_attack + (1 - attack) * check.genuine[outcome])


def uncertainty(attack: float) -> float:
    """Entropy in bits: 0 when sure, 1 when it is an even chance."""
    return -sum(p * math.log2(p) for p in (attack, 1 - attack) if p > 0)


def information_gain(attack: float, check: CheckEstimate) -> float:
    """How much the check is expected to reduce the uncertainty, over its possible outcomes."""
    left = 0.0
    for outcome in OUTCOMES:
        chance = attack * check.attack[outcome] + (1 - attack) * check.genuine[outcome]
        left += chance * uncertainty(update(attack, check, outcome))
    return max(uncertainty(attack) - left, 0.0)


# --- the four orders ------------------------------------------------------------------------


def rule_order(visit: Visit) -> tuple[str, ...]:
    """Written by hand. The face check is last or second because it often fails genuine people.

    From a new network and country the request may have been passed on, and then the real
    student still holds the phone, so a code helps. Otherwise a borrowed phone is the worry,
    and a code would go to whoever holds it.
    """
    if visit.new_network and visit.new_country:
        return ("staff_card_check", "registered_phone_code", "face_match")
    return ("staff_card_check", "face_match", "registered_phone_code")


def _order(
    strategy: Strategy, checks: Collection[str], visit: Visit, attack: float, estimates: Estimates
) -> list[tuple[str, float | None]]:
    """The checks, best first, with the expected gain of each. Ties keep the policy's order."""
    gains = {
        name: information_gain(attack, estimates.checks[name]) if name in estimates.checks else None
        for name in checks
    }

    def key(name: str) -> tuple[bool, float]:
        gain, known = gains[name], estimates.checks.get(name)
        if gain is None or known is None:
            return (True, 0.0)  # nothing to go on: last
        if strategy == "information_gain":
            return (False, -gain)
        if known.seconds is None:
            return (True, -gain)  # its time is not known: after those whose time is
        return (False, -gain / max(known.seconds, SHORTEST_SECONDS))

    names = list(checks)
    if strategy == "rule_order":
        names.sort(key=rule_order(visit).index)
    elif strategy != "fixed_order":
        names.sort(key=key)
    return [(name, gains[name]) for name in names]


def _explain(strategy: Strategy, name: str, estimates: Estimates | None) -> str:
    why = {
        "fixed_order": "Next in the fixed order.",
        "rule_order": "Next in the hand-written order for this kind of visit.",
        "information_gain": "Expected to tell us most about who this is.",
        "gain_per_second": "Expected to tell us most for the time it takes.",
    }[strategy]
    check = estimates.checks.get(name) if estimates else None
    if check is None:
        return "There are no figures for this check, so it is not compared with the others."
    time = (
        "How long it takes is not known."
        if check.seconds is None
        else f"Takes about {check.seconds:.0f} seconds ({check.seconds_basis})."
    )
    return (
        f"{why} It passes about {100 * check.genuine['passed']:.0f} in 100 genuine students and "
        f"{100 * check.attack['passed']:.0f} in 100 other people ({check.outcome_basis}). {time}"
    )


def advise(
    policy: CheckedPolicy,
    evidence: Mapping[str, Outcome],
    visit: Visit,
    estimates: Estimates | None,
    strategy: Strategy,
    *,
    pending: Collection[str] = (),
    tried: Collection[str] = (),
    unavailable: Mapping[str, str] | None = None,
    attack: float | None = None,
) -> Advice:
    """Rank the checks the policy permits, and say whether to ask for the first.

    `tried` are checks already asked for without a usable result. `attack` replaces the
    starting estimate, for experiments with another model.
    """
    permitted = policy.permitted(evidence, pending, tried)
    blocked = {name: why for name, why in (unavailable or {}).items() if name in permitted}
    usable = [name for name in permitted if name not in blocked]

    guess = False
    if estimates is not None:
        if attack is None:
            attack, guess = starting_estimate(visit, estimates)
        for name in OPTIONAL:
            outcome = evidence.get(name, "missing")
            if outcome != "missing" and name in estimates.checks:
                attack = update(attack, estimates.checks[name], outcome)
    else:
        attack = None

    def answer(recommended: str | None, reason: str, ranked: tuple[Ranked, ...] = ()) -> Advice:
        ask_from = estimates.ask_from if estimates else None
        return Advice(
            permitted, ranked, recommended, reason, attack, ask_from, guess or not estimates, blocked
        )

    if not permitted:
        if "failed" in (evidence.get(name) for name in policy.policy.compulsory):
            return answer(None, "A required check failed. No other check can make up for it.")
        if any(evidence.get(n) != "passed" and n not in pending for n in policy.policy.compulsory):
            return answer(None, "A required check is missing. No other check can make up for it.")
        if "failed" in (evidence.get(name) for name in policy.policy.optional):
            return answer(None, "An optional check failed, so the policy asks a person to look.")
        return answer(None, "Every optional check has been tried. The policy decides.")
    if not usable:
        return answer(None, "No optional check is available here. The policy decides without one.")

    if estimates is None or attack is None:
        ranked = tuple(
            Ranked(name, None, None, None, _explain("fixed_order", name, None)) for name in usable
        )
        return answer(ranked[0].check, "There are no estimates, so the fixed order is used.", ranked)

    ranked = tuple(
        Ranked(
            name,
            gain,
            estimates.checks[name].seconds if name in estimates.checks else None,
            estimates.checks[name].seconds_basis if name in estimates.checks else None,
            _explain(strategy, name, estimates),
        )
        for name, gain in _order(strategy, usable, visit, attack, estimates)
    )
    likely = f"about {100 * attack:.1f} in 100"
    average = f"{100 * estimates.ask_from:.1f} in 100"
    if attack < estimates.ask_from:
        return answer(
            None,
            f"No extra check is suggested. The estimated chance that this is not the student is "
            f"{likely}, below the average visit ({average}).",
            ranked,
        )
    unsure = " Some details of the visit are not known, so this is a rough guess." if guess else ""
    return answer(
        ranked[0].check,
        f"{NAMES[ranked[0].check]}. The estimated chance that this is not the student is {likely}; "
        f"a check is suggested from {average}.{unsure}",
        ranked,
    )
