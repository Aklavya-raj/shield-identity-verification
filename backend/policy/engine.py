"""Load a policy for use. Only one whose properties are all proved can decide."""

import hashlib
from collections.abc import Collection, Mapping
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from backend.policy.language import OUTCOMES, Outcome, Policy, PolicyError, parse
from backend.policy.machine import Machine, build
from backend.policy.proof import Finding, prove
from backend.services.credential_checks import CHECKS

# Every grant needs all of these. Fixed here, so that no policy file can leave one out.
REQUIRED: tuple[str, ...] = (*CHECKS, "holder_proof")
# May be left out, but a failure must never lead to a grant.
OPTIONAL: tuple[str, ...] = ("face_match", "staff_card_check", "registered_phone_code")


@dataclass(frozen=True)
class CheckedPolicy:
    text: str
    policy: Policy
    machine: Machine
    findings: tuple[Finding, ...]

    @property
    def version(self) -> str:
        """Names the exact text, so that a decision can be traced to its rules."""
        digest = hashlib.sha256(self.text.encode()).hexdigest()[:8]
        return f"{self.policy.name}-{self.policy.version}.{digest}"

    @property
    def proved(self) -> bool:
        return all(finding.status == "proved" for finding in self.findings)

    def permitted(
        self,
        evidence: Mapping[str, Outcome],
        pending: Collection[str] = (),
        tried: Collection[str] = (),
    ) -> tuple[str, ...]:
        """The optional checks that could still turn a grant into something else, in order.

        `pending` are required checks still being waited for, taken as passed for this
        question only. Nothing is permitted once a grant is out of reach, so an optional
        check can never be offered as a way round a required one.
        """

        def could_matter(check: str) -> bool:
            results = {self.machine.run({**hoped, check: outcome}).result for outcome in OUTCOMES}
            return "GRANT" in results and len(results) > 1

        hoped = {**evidence, **{check: "passed" for check in pending if check not in evidence}}
        return tuple(
            check
            for check in self.policy.optional
            if check not in tried
            and hoped.get(check, "missing") == "missing"
            and could_matter(check)
        )


@lru_cache(maxsize=8)
def check(text: str) -> CheckedPolicy:
    """Read, build and check a policy. It may still turn out not to be proved."""
    try:
        policy = parse(text, (*REQUIRED, *OPTIONAL))
        machine = build(policy, (*REQUIRED, *OPTIONAL))
        findings = prove(policy, machine, REQUIRED, OPTIONAL)
        return CheckedPolicy(text, policy, machine, findings)
    except RecursionError as error:
        raise PolicyError("The policy's conditions are nested too deeply.") from error


def read(path: Path) -> CheckedPolicy:
    try:
        return check(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError) as error:
        raise PolicyError("The policy file cannot be opened.") from error


def load(path: Path) -> CheckedPolicy:
    """The policy to decide with, or PolicyError."""
    checked = read(path)
    if not checked.proved:
        failed = ", ".join(f.property for f in checked.findings if f.status != "proved")
        raise PolicyError(f"The policy is not proved safe: {failed}.")
    return checked
