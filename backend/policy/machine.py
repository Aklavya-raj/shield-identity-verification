"""Turn a policy into a state machine and run it.

Each state asks for one check. Its outcome (passed, failed or missing) leads to the
next state, until a final state gives the decision. A state is what is left of the
rules after the answers so far, so equal remainders share one state.
"""

from collections.abc import Mapping
from dataclasses import dataclass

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
    Result,
    Rule,
    checks_in,
)

MAX_STATES = 2_000


@dataclass(frozen=True)
class Decided:
    result: Result
    rule: str


@dataclass(frozen=True)
class Ask:
    check: str
    next: Mapping[Outcome, int]


@dataclass(frozen=True)
class Machine:
    """State 0 is the start."""

    states: tuple[Ask | Decided, ...]

    def run(self, outcomes: Mapping[str, Outcome]) -> Decided:
        """Decide. A check with no outcome, or an unknown one, counts as missing."""
        state = self.states[0]
        while isinstance(state, Ask):
            outcome = outcomes.get(state.check, "missing")
            state = self.states[state.next[outcome if outcome in OUTCOMES else "missing"]]
        return state


def _answer(condition: Condition, check: str, outcome: Outcome) -> Condition:
    """What is left of a condition once one check's outcome is known."""
    match condition:
        case Is(name, wanted):
            return wanted == outcome if name == check else condition
        case Not(part):
            rest = _answer(part, check, outcome)
            return not rest if isinstance(rest, bool) else Not(rest)
        case And(parts) | Or(parts):
            settles = isinstance(condition, Or)  # True settles an "or", False an "and"
            rest = tuple(dict.fromkeys(_answer(part, check, outcome) for part in parts))
            if settles in rest:
                return settles
            rest = tuple(part for part in rest if not isinstance(part, bool))
            if not rest:
                return not settles
            return rest[0] if len(rest) == 1 else type(condition)(rest)
    return condition


def _remaining(rules: tuple[Rule, ...], check: str, outcome: Outcome) -> tuple[Rule, ...]:
    left = []
    for rule in rules:
        condition = _answer(rule.condition, check, outcome)
        if condition is False:
            continue
        left.append(Rule(rule.name, rule.result, condition))
        if condition is True:
            break  # later rules can no longer be reached
    return tuple(left)


def build(policy: Policy, order: tuple[str, ...]) -> Machine:
    """Build the machine. `order` is the order in which checks are asked for."""
    numbers: dict[tuple[Rule, ...], int] = {policy.rules: 0}
    waiting = [policy.rules]
    states: list[Ask | Decided] = []
    for rules in waiting:  # grows while new states are found
        if not rules:
            states.append(Decided("DENY", NO_RULE))
            continue
        if rules[0].condition is True:
            states.append(Decided(rules[0].result, rules[0].name))
            continue
        needed = set().union(*(checks_in(rule.condition) for rule in rules))
        check = next(name for name in order if name in needed)
        following: dict[Outcome, int] = {}
        for outcome in OUTCOMES:
            left = _remaining(rules, check, outcome)
            if left not in numbers:
                if len(numbers) == MAX_STATES:
                    raise PolicyError(f"The policy needs more than {MAX_STATES} states.")
                numbers[left] = len(numbers)
                waiting.append(left)
            following[outcome] = numbers[left]
        states.append(Ask(check, following))
    return Machine(tuple(states))
