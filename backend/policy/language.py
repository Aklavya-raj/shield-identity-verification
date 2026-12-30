"""The policy language: a short list of rules, read from top to bottom.

    policy records_desk version 1
    compulsory issuer_signature, holder_proof
    optional face_match
    rule check_failed: deny when any compulsory is failed
    rule all_proven: grant when every compulsory is passed

The first rule that applies decides. If none applies, the result is always deny.
A file that breaks any rule of the language is refused as a whole.
"""

from collections.abc import Collection
from dataclasses import dataclass
from typing import Literal, get_args

from lark import Lark, Token, Transformer
from lark.exceptions import LarkError, UnexpectedInput

Outcome = Literal["passed", "failed", "missing"]
Result = Literal["GRANT", "DENY", "REVIEW"]
OUTCOMES: tuple[Outcome, ...] = get_args(Outcome)

# The reason given when no rule applies.
NO_RULE = "no_rule_applies"

MAX_LENGTH = 10_000

GRAMMAR = r"""
start: "policy" NAME "version" INT compulsory optional? rule+
compulsory: "compulsory" NAME ("," NAME)*
optional: "optional" NAME ("," NAME)*
rule: "rule" NAME ":" RESULT "when" either
either: both ("or" both)*
both: single ("and" single)*
?single: "not" single                  -> negation
       | "(" either ")"
       | NAME "is" OUTCOME             -> check_is
       | "any" "compulsory" "is" OUTCOME   -> any_is
       | "every" "compulsory" "is" OUTCOME -> every_is
RESULT.2: /(grant|deny|review)\b/
OUTCOME.2: /(passed|failed|missing)\b/
INT: /[0-9]+\b/
NAME: /[a-z][a-z0-9_]{0,39}/
COMMENT: /#[^\n]*/
%import common.WS
%ignore WS
%ignore COMMENT
"""


class PolicyError(Exception):
    """The policy cannot be used. The message says why."""


@dataclass(frozen=True)
class Is:
    check: str
    outcome: Outcome


@dataclass(frozen=True)
class Not:
    part: "Condition"


@dataclass(frozen=True)
class And:
    parts: tuple["Condition", ...]


@dataclass(frozen=True)
class Or:
    parts: tuple["Condition", ...]


Condition = bool | Is | Not | And | Or


@dataclass(frozen=True)
class Rule:
    name: str
    result: Result
    condition: Condition


@dataclass(frozen=True)
class Policy:
    name: str
    version: int
    compulsory: tuple[str, ...]
    optional: tuple[str, ...]
    rules: tuple[Rule, ...]


@dataclass(frozen=True)
class _Group:
    """`any compulsory` or `every compulsory`, before the list is filled in."""

    kind: type[And] | type[Or]
    outcome: Outcome


class _Build(Transformer[Token, Policy]):
    def check_is(self, items: list[Token]) -> Is:
        return Is(str(items[0]), items[1].value)

    def any_is(self, items: list[Token]) -> _Group:
        return _Group(Or, items[0].value)

    def every_is(self, items: list[Token]) -> _Group:
        return _Group(And, items[0].value)

    def negation(self, items: list[Condition]) -> Not:
        return Not(items[0])

    def both(self, items: list[Condition]) -> Condition:
        return items[0] if len(items) == 1 else And(tuple(items))

    def either(self, items: list[Condition]) -> Condition:
        return items[0] if len(items) == 1 else Or(tuple(items))

    def compulsory(self, items: list[Token]) -> tuple[str, ...]:
        return tuple(str(item) for item in items)

    optional = compulsory

    def rule(self, items: list) -> Rule:
        return Rule(str(items[0]), items[1].upper(), items[2])

    def start(self, items: list) -> Policy:
        name, version, compulsory, *rules = items
        optional = rules.pop(0) if isinstance(rules[0], tuple) else ()
        filled = (Rule(r.name, r.result, _fill(r.condition, compulsory)) for r in rules)
        return Policy(str(name), int(version), compulsory, optional, tuple(filled))


def _fill(condition: Condition | _Group, compulsory: tuple[str, ...]) -> Condition:
    match condition:
        case _Group(kind, outcome):
            return kind(tuple(Is(check, outcome) for check in compulsory))
        case Not(part):
            return Not(_fill(part, compulsory))
        case And(parts) | Or(parts):
            return type(condition)(tuple(_fill(part, compulsory) for part in parts))
    return condition


def checks_in(condition: Condition) -> set[str]:
    match condition:
        case Is(check, _):
            return {check}
        case Not(part):
            return checks_in(part)
        case And(parts) | Or(parts):
            return set().union(*map(checks_in, parts))
    return set()


# The basic lexer keeps the language's own words reserved everywhere.
_parser = Lark(GRAMMAR, parser="lalr", lexer="basic")


def parse(text: str, known_checks: Collection[str]) -> Policy:
    """Read a policy, or raise PolicyError. Nothing is guessed or skipped."""
    if len(text) > MAX_LENGTH:
        raise PolicyError(f"The policy is longer than {MAX_LENGTH} characters.")
    try:
        policy = _Build().transform(_parser.parse(text))
    except UnexpectedInput as error:
        where = f"line {error.line}, column {error.column}" if error.line > 0 else "the end"
        raise PolicyError(f"The policy cannot be read at {where}.") from error
    except (LarkError, RecursionError) as error:
        raise PolicyError("The policy cannot be read.") from error

    names = [rule.name for rule in policy.rules]
    listed = (*policy.compulsory, *policy.optional)
    unknown = set(listed) - set(known_checks)
    unlisted = set().union(*(checks_in(rule.condition) for rule in policy.rules)) - set(listed)
    problems = [
        (len(policy.name) > 20, "The policy's name is longer than 20 characters."),
        (not 1 <= policy.version <= 9999, "The version must be between 1 and 9999."),
        (len(set(listed)) != len(listed), "A check is listed twice."),
        (len(set(names)) != len(names), "Two rules have the same name."),
        (NO_RULE in names, f"A rule cannot be called {NO_RULE}."),
        (unknown, f"Unknown check: {', '.join(sorted(unknown))}."),
        (unlisted, f"Used but not listed: {', '.join(sorted(unlisted))}."),
    ]
    for found, message in problems:
        if found:
            raise PolicyError(message)
    return policy
