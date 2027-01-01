"""Play the four strategies on the same simulated validation sessions.

    backend/.venv/bin/python -m research.adaptive.evaluate           # writes the results
    backend/.venv/bin/python -m research.adaptive.evaluate --check   # repeats and compares

A development run, not the final comparison: it uses validation people, and every time is
provisional. The test people are kept for Phase 12. Uses the service's own policy and
ranking code. Training and the login data are not needed.
"""

import argparse
import csv
import hashlib
import json
import statistics
import sys
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from backend.advice import ranking
from backend.advice.ranking import STRATEGIES, Estimates, Strategy, Visit
from backend.config import Settings
from backend.policy import engine
from backend.policy.engine import OPTIONAL, REQUIRED, CheckedPolicy
from backend.policy.language import Outcome

HERE = Path(__file__).parent
FROZEN = HERE / "frozen" / "validation.csv"
RESULTS = HERE.parent / "results" / "adaptive"
RISK = HERE.parent / "risk_models"
SERVICE = HERE.parent / "simulation" / "service_results.json"
FIELDS = (
    "session_id", "subject_id", "scenario", "genuine", "first_visit", "new_network", "new_country",
    *(name for check in OPTIONAL for name in (check, f"{check}_seconds")),
)

Row = dict[str, str]
Starting = Callable[[Row], float | None]  # None: use the service's own estimate


@dataclass(frozen=True)
class Played:
    result: str
    asked: tuple[str, ...]
    seconds: float
    checks: dict[str, Outcome]


def visit_of(row: Row) -> Visit:
    """On a first visit there is nothing to compare with, so the signs are not known."""
    if row["first_visit"] == "1":
        return Visit()
    return Visit(row["new_network"] == "1", row["new_country"] == "1")


def required_evidence(scenario: str) -> dict[str, Outcome]:
    """What the real service found in this scenario (measured in Phase 7)."""
    found = json.loads(SERVICE.read_text())["outcomes"][scenario]["checks"]
    return {c: found[c] if found[c] in ("passed", "failed") else "missing" for c in REQUIRED}


def play(
    row: Row,
    evidence: dict[str, Outcome],
    policy: CheckedPolicy,
    choose: Callable[[dict[str, Outcome], tuple[str, ...]], str | None],
) -> Played:
    """Ask for checks one at a time until none is suggested. Then the policy decides."""
    evidence = dict(evidence)
    asked: list[str] = []
    while (check := choose(evidence, tuple(asked))) is not None:
        if check not in policy.permitted(evidence, tried=asked):
            raise RuntimeError(f"{check} was suggested although the policy does not permit it.")
        asked.append(check)
        evidence[check] = row[check]  # type: ignore[assignment]
    seconds = sum(float(row[f"{check}_seconds"]) for check in asked) + 0.0
    return Played(policy.machine.run(evidence).result, tuple(asked), seconds, evidence)


def chooser(
    row: Row, policy: CheckedPolicy, estimates: Estimates, strategy: Strategy, attack: float | None
) -> Callable[[dict[str, Outcome], tuple[str, ...]], str | None]:
    return lambda evidence, asked: ranking.advise(
        policy, evidence, visit_of(row), estimates, strategy, tried=asked, attack=attack
    ).recommended


def summarise(rows: list[Row], played: list[Played]) -> dict:
    pairs = list(zip(rows, played, strict=True))
    passed = [(r, p) for r, p in pairs if all(p.checks[c] == "passed" for c in REQUIRED)]
    stopped = [(r, p) for r, p in pairs if (r, p) not in passed]
    genuine = [p for r, p in passed if r["genuine"] == "1"]

    def caught(scenario: str) -> list[int]:
        group = [p for r, p in passed if r["scenario"] == scenario]
        return [sum(p.result != "GRANT" for p in group), len(group)]

    waits = sorted(p.seconds for p in genuine)
    return {
        "genuine_sessions": len(genuine),
        "genuine_asked": sum(bool(p.asked) for p in genuine),
        "prompts_per_100_genuine": round(100 * sum(len(p.asked) for p in genuine) / len(genuine), 1),
        "provisional_extra_seconds_mean": round(statistics.fmean(waits), 2),
        "provisional_extra_seconds_p95": round(waits[int(0.95 * (len(waits) - 1))], 2),
        "genuine_sent_to_review": sum(p.result == "REVIEW" for p in genuine),
        "borrowed_wallet_caught": caught("borrowed_wallet"),
        "relayed_request_caught": caught("relayed_request"),
        "first_check_asked": dict(sorted(Counter(p.asked[0] for _, p in passed if p.asked).items())),
        "stopped_sessions": len(stopped),
        "stopped_results": dict(sorted(Counter(p.result for _, p in stopped).items())),
        # Both must be zero.
        "checks_asked_after_a_required_check_did_not_pass": sum(len(p.asked) for _, p in stopped),
        "grants_without_every_required_check": sum(p.result == "GRANT" for _, p in stopped),
    }


def logistic_regression() -> Starting:
    """The frozen Phase 8 model without reply time, for comparison with the simple rule."""
    record = json.loads((RISK / "protocol.json").read_text())["artifacts"]["context"]["logistic_regression"]
    with (RISK / "frozen" / "validation_scores.csv").open(newline="") as file:
        scores = {r["session_id"]: float(r["logistic_regression.context"]) for r in csv.DictReader(file)}
    from research.risk_models.inference import Calibration

    curve = Calibration(**record["calibration"])
    return lambda row: float(curve(scores[row["session_id"]])) if row["session_id"] in scores else None


def evaluate() -> dict:
    policy = engine.load(Settings().policy_path)
    estimates = ranking.load()
    if estimates is None:
        raise SystemExit("backend/advice/estimates.json cannot be used.")
    with FROZEN.open(newline="") as file:
        rows = list(csv.DictReader(file))
    required = {scenario: required_evidence(scenario) for scenario in {r["scenario"] for r in rows}}

    def run(choose_for: Callable[[Row], Callable]) -> dict:
        return summarise(rows, [play(r, required[r["scenario"]], policy, choose_for(r)) for r in rows])

    sources: dict[str, Starting] = {
        "simple_rule": lambda row: None, "logistic_regression": logistic_regression()
    }
    return {
        "note": "Development run on SIMULATED validation sessions. Times are provisional. "
        "Not evidence that any strategy is better.",
        "policy_version": policy.version,
        "estimates_sha256": hashlib.sha256(ranking.ESTIMATES.read_bytes()).hexdigest(),
        "sessions_sha256": hashlib.sha256(FROZEN.read_bytes()).hexdigest(),
        "ask_from": estimates.ask_from,
        "sessions": len(rows),
        "people": len({r["subject_id"] for r in rows}),
        "for_reference": {
            "no_optional_check": run(lambda row: lambda evidence, asked: None),
            "every_permitted_check": run(
                lambda row: lambda evidence, asked: next(iter(policy.permitted(evidence, tried=asked)), None)
            ),
        },
        "strategies": {
            name: {s: run(lambda row, s=s, f=f: chooser(row, policy, estimates, s, f(row))) for s in STRATEGIES}
            for name, f in sources.items()
        },
    }


TITLES = {
    "no_optional_check": "No optional check",
    "every_permitted_check": "Every permitted check, for everyone",
    "fixed_order": "Fixed order",
    "rule_order": "Hand-written rules",
    "information_gain": "Information gain",
    "gain_per_second": "Information gain per second",
}


def table(results: dict) -> str:
    def line(name: str, r: dict) -> str:
        borrowed, relayed = r["borrowed_wallet_caught"], r["relayed_request_caught"]
        return (
            f"| {TITLES[name]} | {r['genuine_asked']} | {r['prompts_per_100_genuine']} | "
            f"{r['provisional_extra_seconds_mean']} / {r['provisional_extra_seconds_p95']} | "
            f"{r['genuine_sent_to_review']} | {borrowed[0]} of {borrowed[1]} | {relayed[0]} of {relayed[1]} |"
        )

    any_row = results["for_reference"]["no_optional_check"]
    parts = [
        "# Phase 9: the four strategies on simulated validation sessions",
        "**A development run, not the final comparison.** The sessions are simulated, the times are "
        "provisional and no strategy is claimed to be better. Made by `research/adaptive/evaluate.py`.",
        f"{results['sessions']:,} sessions of {results['people']} people. "
        f"{any_row['genuine_sessions']:,} genuine sessions passed every required check. "
        f"Extra checks are suggested from an estimated {100 * results['ask_from']:.1f}% chance of an attack. "
        f"Policy `{results['policy_version']}`.",
    ]
    header = (
        "| Strategy | Genuine sessions asked | Prompts per 100 genuine | Extra seconds, mean / P95 (provisional) "
        "| Genuine sent to review | Borrowed wallets caught | Relayed requests caught |\n|---|---|---|---|---|---|---|"
    )
    groups = [
        ("For reference", results["for_reference"]),
        ("Starting estimate from the simple rule", results["strategies"]["simple_rule"]),
        ("Starting estimate from logistic regression, without reply time", results["strategies"]["logistic_regression"]),
    ]
    for title, rows in groups:
        parts.append(f"## {title}\n\n{header}\n" + "\n".join(line(n, r) for n, r in rows.items()))
    every = [r for _, rows in groups for r in rows.values()]
    parts.append(
        "## Required checks\n\n"
        f"{any_row['stopped_sessions']} sessions had a failed or missing required check. In all {len(every)} runs: "
        f"grants without every required check: **{sum(r['grants_without_every_required_check'] for r in every)}**; "
        "optional checks asked after a required one did not pass: "
        f"**{sum(r['checks_asked_after_a_required_check_did_not_pass'] for r in every)}**."
    )
    return "\n\n".join(parts) + "\n"


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Play the four strategies on validation sessions.")
    parser.add_argument("--check", action="store_true", help="compare with the saved results, write nothing")
    options = parser.parse_args(arguments)
    results = evaluate()
    files = {"metrics.json": json.dumps(results, indent=1) + "\n", "TABLES.md": table(results)}
    if options.check:
        changed = [name for name, text in files.items() if (RESULTS / name).read_text() != text]
        print(f"Different from the saved results: {', '.join(changed)}" if changed else "Same as the saved results.")
        return int(bool(changed))
    for name, text in files.items():
        (RESULTS / name).write_text(text)
    print(files["TABLES.md"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
