"""Play one strategy on simulated sessions, with the service's own policy and ranking code."""

import json
import zlib
from collections.abc import Mapping
from dataclasses import dataclass, replace
from functools import lru_cache
from pathlib import Path

import numpy as np

from backend.advice import ranking
from backend.advice.ranking import CheckEstimate, Estimates, Strategy, Visit
from backend.config import Settings
from backend.policy import engine
from backend.policy.engine import OPTIONAL, REQUIRED
from backend.policy.language import Outcome
from research.adaptive.evaluate import required_evidence, visit_of

NOT_BUILT = {"registered_phone_code": "not built"}
# Measured in Phase 11 with a test camera. The same for every strategy.
SCAN_SECONDS = json.loads(
    (Path(__file__).parents[1] / "results" / "benchmarks" / "metrics.json").read_text()
)["qr_scans"]["scan_ms"]["median"] / 1000
REQUEST_SECONDS = 60  # a request that ran out was waited for this long


@dataclass(frozen=True)
class Limit(Estimates):
    """The service's estimates, with another level from which a check is suggested."""

    level: float = 0.0

    @property
    def ask_from(self) -> float:
        return self.level


@dataclass(frozen=True)
class Setup:
    strategy: Strategy | None  # None: no optional check
    ask_from: float
    # The service learns what a photo shows only when it decides. Phase 9 assumed "at once".
    photo_known_at_once: bool = False
    with_phone_code: bool = False
    random_order: bool = False


@dataclass(frozen=True)
class Played:
    result: str
    asked: tuple[str, ...]
    violation: bool  # granted without every required check
    asked_too_late: int  # optional checks asked for after a required one did not pass


policy = engine.load(Settings().policy_path)
required = lru_cache(maxsize=None)(required_evidence)


def with_level(estimates: Estimates, level: float) -> Limit:
    return Limit(estimates.base_rate, estimates.by_signs, estimates.checks, level)


def changed(estimates: Estimates, check: str, **changes: object) -> Estimates:
    checks: dict[str, CheckEstimate] = dict(estimates.checks)
    checks[check] = replace(checks[check], **changes)
    return replace(estimates, checks=checks)


class Player:
    def __init__(self, setup: Setup, estimates: Estimates) -> None:
        self.setup = setup
        self.estimates = with_level(estimates, setup.ask_from)
        self.known: dict[tuple, Played] = {}

    def _next(
        self, evidence: Mapping[str, Outcome], visit: Visit, asked: list[str], attack: float | None, order: int
    ) -> str | None:
        setup = self.setup
        if setup.strategy is None:
            return None
        seen = {c: o for c, o in evidence.items() if c != "face_match" or setup.photo_known_at_once}
        advice = ranking.advise(
            policy, seen, visit, self.estimates, setup.strategy, tried=asked,
            unavailable={} if setup.with_phone_code else NOT_BUILT, attack=attack,
        )
        if advice.recommended and setup.random_order:
            names = sorted(item.check for item in advice.ranking)
            return names[order // 7 ** len(asked) % len(names)]
        return advice.recommended

    def play(self, row: Mapping[str, str], attack: float | None = None) -> Played:
        """`attack` replaces the starting estimate. The policy decides on all the evidence."""
        visit = visit_of(row)
        shown = tuple(row[check] for check in OPTIONAL)
        order = zlib.crc32(row["session_id"].encode()) if self.setup.random_order else 0
        key = (row["scenario"], visit, shown, attack, order)
        if key not in self.known:
            evidence = dict(required(row["scenario"]))
            complete = all(evidence[check] == "passed" for check in REQUIRED)
            asked: list[str] = []
            while (check := self._next(evidence, visit, asked, attack, order)) is not None:
                if check in asked:
                    raise RuntimeError(f"{check} was asked for twice.")
                asked.append(check)
                evidence[check] = row[check]  # type: ignore[assignment]
            result = policy.machine.run(evidence).result
            self.known[key] = Played(
                result, tuple(asked), result == "GRANT" and not complete, 0 if complete else len(asked)
            )
        return self.known[key]


def seconds(row: Mapping[str, str], asked: tuple[str, ...]) -> float:
    """Scan, waiting for the reply, computing, and the checks that were asked for."""
    reply = float(row["reply_seconds"]) if row["reply_seconds"] else REQUEST_SECONDS
    return (
        SCAN_SECONDS
        + REQUEST_SECONDS * (int(row["requests_sent"]) - 1)
        + reply
        + float(row["service_ms"]) / 1000
        + sum(float(row[f"{check}_seconds"]) for check in asked)
    )


def starting_estimates(rows: list[Mapping[str, str]], estimates: Estimates) -> np.ndarray:
    return np.array([ranking.starting_estimate(visit_of(row), estimates)[0] for row in rows])
