"""Check a policy's state machine with the Z3 solver.

Each check is modelled as passed, failed or missing, in any combination. For a rule
that must always hold, Z3 searches for a combination that breaks it. "proved" means
there is none; "violated" comes with the combination found; "inconclusive" means
that Z3 stopped without an answer, and is never treated as proved.

This says nothing about whether the checks themselves are right.
"""

from collections.abc import Collection
from dataclasses import dataclass
from typing import Literal

import z3

from backend.policy.language import NO_RULE, OUTCOMES, And, Condition, Is, Not, Or, Outcome, Policy
from backend.policy.machine import Ask, Decided, Machine

Status = Literal["proved", "violated", "inconclusive"]


@dataclass(frozen=True)
class Finding:
    property: str
    statement: str
    status: Status
    # The combination that breaks the rule, or one that shows something is possible.
    example: dict[str, Outcome] | None = None


def prove(
    policy: Policy,
    machine: Machine,
    required: Collection[str],
    optional: Collection[str] = (),
    effort: int = 5_000_000,
) -> tuple[Finding, ...]:
    """`required` and `optional` come from the service, so a policy cannot shorten them.

    `effort` limits Z3's work. Unlike a time limit, it gives the same answer each run.
    """
    context = z3.Context()  # separate, because Z3's shared one is not thread-safe
    checks = sorted({*required, *optional, *policy.compulsory, *_asked(machine)})
    value = {check: z3.Int(check, context) for check in checks}
    allowed = z3.And([z3.And(v >= 0, v < len(OUTCOMES)) for v in value.values()])

    def has(check: str, outcome: Outcome) -> z3.BoolRef:
        return value[check] == OUTCOMES.index(outcome)

    endings = [Decided(rule.result, rule.name) for rule in policy.rules]
    endings.append(Decided("DENY", NO_RULE))

    def number(ending: Decided) -> z3.ArithRef:
        return z3.IntVal(endings.index(ending), context)

    # The machine, as one expression. Later states are built first, so parts are shared.
    built: dict[int, z3.ArithRef] = {}

    def from_state(index: int) -> z3.ArithRef:
        if index not in built:
            state = machine.states[index]
            if isinstance(state, Decided):
                built[index] = number(state)
            else:
                passed, failed, missing = (from_state(state.next[o]) for o in OUTCOMES)
                built[index] = z3.If(
                    has(state.check, "passed"),
                    passed,
                    z3.If(has(state.check, "failed"), failed, missing),
                )
        return built[index]

    # The rules as written, translated separately from the machine.
    def meaning(condition: Condition) -> z3.BoolRef:
        match condition:
            case Is(check, outcome):
                return has(check, outcome)
            case Not(part):
                return z3.Not(meaning(part))
            case And(parts):
                return z3.And([meaning(part) for part in parts])
            case Or(parts):
                return z3.Or([meaning(part) for part in parts])
        return z3.BoolVal(bool(condition), context)

    decision = from_state(0)
    as_written = number(endings[-1])
    for rule, ending in reversed(list(zip(policy.rules, endings, strict=False))):
        as_written = z3.If(meaning(rule.condition), number(ending), as_written)

    def gives(result: str) -> z3.BoolRef:
        matching = [decision == number(e) for e in endings if e.result == result]
        return z3.Or([z3.BoolVal(False, context), *matching])

    def search(formula: z3.BoolRef) -> tuple[z3.CheckSatResult, dict[str, Outcome] | None]:
        solver = z3.Solver(ctx=context)
        solver.set("rlimit", effort)
        solver.add(allowed, formula)
        answer = solver.check()
        if answer != z3.sat:
            return answer, None
        model = solver.model()
        return answer, {
            check: OUTCOMES[model.eval(value[check], model_completion=True).as_long()]
            for check in checks
        }

    def always(name: str, statement: str, broken: z3.BoolRef) -> Finding:
        answer, example = search(broken)
        if answer == z3.unsat:
            return Finding(name, statement, "proved")
        return Finding(name, statement, "violated" if answer == z3.sat else "inconclusive", example)

    def possible(name: str, statement: str, wanted: z3.BoolRef) -> Finding:
        answer, example = search(wanted)
        if answer == z3.sat:
            return Finding(name, statement, "proved", example)
        return Finding(name, statement, "violated" if answer == z3.unsat else "inconclusive")

    return (
        always(
            "grant_needs_all_evidence",
            "A grant is given only if every required check passed.",
            z3.And(gives("GRANT"), z3.Or([z3.Not(has(c, "passed")) for c in sorted(required)])),
        ),
        always(
            "failure_means_deny",
            "If any required check failed, the result is deny.",
            z3.And(z3.Not(gives("DENY")), z3.Or([has(c, "failed") for c in sorted(required)])),
        ),
        *(
            [
                always(
                    "optional_failure_never_grants",
                    "If an optional check failed, the result is not a grant.",
                    z3.And(gives("GRANT"), z3.Or([has(c, "failed") for c in sorted(optional)])),
                )
            ]
            if optional
            else []
        ),
        always(
            "machine_matches_rules",
            "The state machine decides exactly as the written rules do.",
            decision != as_written,
        ),
        possible("grant_is_possible", "Some combination leads to a grant.", gives("GRANT")),
        *(
            possible(
                f"rule_can_apply:{rule.name}",
                f"Some combination is decided by the rule {rule.name}.",
                decision == number(ending),
            )
            for rule, ending in zip(policy.rules, endings, strict=False)
        ),
    )


def _asked(machine: Machine) -> set[str]:
    return {state.check for state in machine.states if isinstance(state, Ask)}
