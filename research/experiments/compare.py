"""The final comparison of the four strategies (Phase 12).

    backend/.venv/bin/python -m research.experiments.compare --freeze   # thresholds and plan, from validation
    backend/.venv/bin/python -m research.experiments.compare            # runs the plan, writes the results
    backend/.venv/bin/python -m research.experiments.compare --check    # repeats and compares, without the login data

Everything is simulated except the decisions of the required checks, the service's times, the
QR scan and the face results on rendered pictures. See research/EXPERIMENT_REPORT.md.
"""

import argparse
import csv
import gzip
import hashlib
import io
import json
import platform
import sys
import zlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

import numpy as np

from backend.advice import ranking
from backend.advice.ranking import STRATEGIES, Estimates
from backend.policy.engine import REQUIRED
from research.adaptive.evaluate import visit_of
from research.experiments import play, sessions
from research.experiments.play import Played, Player, Setup

HERE = Path(__file__).parent
RESULTS = HERE.parent / "results" / "experiments"
RISK = HERE.parent / "risk_models"
PROTOCOL = sessions.PROTOCOL
WALLET_ATTACKS = ("borrowed_wallet", "relayed_request")
GRID = (0.001, 0.002, 0.005, 0.01, 0.02, 0.05, 0.06, 0.08, 0.1, 0.2, 0.5, 0.8)
STRICT_TARGET = 0.10  # at most this share of wallet attacks granted, on validation
COMPARISONS = (("gain_per_second", "information_gain"), ("information_gain", "rule_order"), ("gain_per_second", "fixed_order"))
RESAMPLES = 2000
TRIALS, TRIAL_SESSIONS = 100, 10_000
NAMES = {
    "fixed_order": "A. Fixed order",
    "rule_order": "B. Hand-written rules",
    "information_gain": "C. Information gain",
    "gain_per_second": "D. Information gain per second",
}

Row = dict[str, str]


# --- measures -------------------------------------------------------------------------------


class Groups:
    """Which sessions each rate is counted over. The same for every strategy."""

    def __init__(self, rows: list[Row]) -> None:
        genuine = np.array([r["genuine"] == "1" for r in rows])
        complete = np.array([all(play.required(r["scenario"])[c] == "passed" for c in REQUIRED) for r in rows])
        scenario = np.array([r["scenario"] for r in rows])
        self.rows = rows
        self.genuine, self.attack = genuine, ~genuine
        self.served = genuine & complete  # genuine, and every required check passed
        self.wallet = ~genuine & complete  # the attacks that only an optional check can stop
        self.borrowed, self.relayed = scenario == "borrowed_wallet", scenario == "relayed_request"
        self.people, self.person = np.unique([r["subject_id"] for r in rows], return_inverse=True)


def columns(groups: Groups, played: list[Played]) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    """Each measure as what is counted, and over which sessions."""
    result = np.array([p.result for p in played])
    asked = np.array([len(p.asked) for p in played])
    extra = np.array([sum(float(r[f"{c}_seconds"]) for c in p.asked) for r, p in zip(groups.rows, played, strict=True)])
    requests = np.array([int(r["requests_sent"]) for r in groups.rows])
    g = groups
    return {
        "false_acceptance_all": (result == "GRANT", g.attack),
        "false_acceptance_wallet": (result == "GRANT", g.wallet),
        "borrowed_wallet_granted": (result == "GRANT", g.borrowed),
        "relayed_request_granted": (result == "GRANT", g.relayed),
        "attacks_sent_to_review": (result == "REVIEW", g.attack),
        "false_rejection": (result == "DENY", g.genuine),
        "genuine_sent_to_review": (result == "REVIEW", g.genuine),
        "served_sent_to_review": (result == "REVIEW", g.served),
        "served_asked": (asked > 0, g.served),
        "optional_prompts": (asked, g.served),
        "prompts": (requests + asked, g.served),
        "repeat_requests": (requests - 1, g.served),
        "extra_seconds": (extra, g.served),
    }


def times(groups: Groups, played: list[Played]) -> np.ndarray:
    return np.array([play.seconds(r, p.asked) for r, p in zip(groups.rows, played, strict=True)])


def point(groups: Groups, played: list[Played]) -> dict[str, Any]:
    found: dict[str, Any] = {}
    for name, (counted, over) in columns(groups, played).items():
        found[name] = {"count": round(float(counted[over].sum()), 2), "of": int(over.sum())}
        found[name]["mean"] = round(found[name]["count"] / found[name]["of"], 5)
    served = times(groups, played)[groups.served]
    found["seconds"] = {
        "median": round(float(np.median(served)), 2), "p95": round(float(np.percentile(served, 95)), 2),
        "mean": round(float(served.mean()), 2), "of": len(served),
    }
    found["grants_without_every_required_check"] = sum(p.violation for p in played)
    found["checks_asked_after_a_required_check_did_not_pass"] = sum(p.asked_too_late for p in played)
    return found


def interval(values: np.ndarray, digits: int = 5) -> list[float]:
    return [round(float(v), digits) for v in np.percentile(values, [2.5, 97.5])]


class Resampler:
    """Draws whole people again with replacement: the same draws for every strategy, so pairs stay paired."""

    def __init__(self, groups: Groups, seed: int) -> None:
        source, people = np.random.default_rng(seed), len(groups.people)
        self.groups = groups
        self.weights = np.array(
            [np.bincount(source.integers(people, size=people), minlength=people) for _ in range(RESAMPLES)], dtype=float
        )

    def mean(self, counted: np.ndarray, over: np.ndarray) -> np.ndarray:
        person, size = self.groups.person[over], len(self.groups.people)
        total = np.bincount(person, counted[over].astype(float), size)
        return (self.weights @ total) / (self.weights @ np.bincount(person, minlength=size))

    def percentiles(self, values: np.ndarray, over: np.ndarray, shares: tuple[float, ...]) -> np.ndarray:
        order = np.argsort(values[over])
        ordered, person = values[over][order], self.groups.person[over][order]
        found = []
        for weights in self.weights[:500]:
            running = np.cumsum(weights[person])
            found.append([ordered[np.searchsorted(running, share * running[-1])] for share in shares])
        return np.array(found)


def compare(rows: list[Row], runs: dict[str, list[Played]], seed: int) -> dict[str, Any]:
    """Every strategy at one operating point, with intervals, and the planned paired differences."""
    groups = Groups(rows)
    again = Resampler(groups, seed)
    drawn: dict[str, dict[str, np.ndarray]] = {}
    results: dict[str, Any] = {"strategies": {}, "differences": {}}
    for name, played in runs.items():
        found = point(groups, played)
        drawn[name] = {m: again.mean(*c) for m, c in columns(groups, played).items()}
        for measure, values in drawn[name].items():
            found[measure]["interval"] = interval(values)
        whole = times(groups, played)
        middle = again.percentiles(whole, groups.served, (0.5, 0.95))
        drawn[name] |= {"median": middle[:, 0], "p95": middle[:, 1]}
        found["seconds"] |= {"median_interval": interval(middle[:, 0], 2), "p95_interval": interval(middle[:, 1], 2)}
        results["strategies"][name] = found
    for one, other in COMPARISONS:
        a, b = results["strategies"][one], results["strategies"][other]
        results["differences"][f"{one} minus {other}"] = {
            **{
                m: {"difference": round(a[m]["mean"] - b[m]["mean"], 5), "interval": interval(drawn[one][m] - drawn[other][m])}
                for m in ("false_acceptance_wallet", "served_sent_to_review", "optional_prompts", "extra_seconds")
            },
            **{
                m: {"difference": round(a["seconds"][m] - b["seconds"][m], 2), "interval": interval(drawn[one][m] - drawn[other][m], 2)}
                for m in ("median", "p95")
            },
            "sessions_played_differently": sum(x != y for x, y in zip(runs[one], runs[other], strict=True)),
        }
    return results


# --- the plan -------------------------------------------------------------------------------


def run(rows: list[Row], setup: Setup, estimates: Estimates, attack: list[float | None] | None = None) -> list[Played]:
    player = Player(setup, estimates)
    return [player.play(row, a) for row, a in zip(rows, attack or [None] * len(rows), strict=True)]


def granted(rows: list[Row], played: list[Played]) -> float:
    kept = [p.result == "GRANT" for r, p in zip(rows, played, strict=True) if r["scenario"] in WALLET_ATTACKS]
    return sum(kept) / len(kept)


def model_estimates(rows: list[Row]) -> list[float | None]:
    """The frozen Phase 8 logistic regression without reply time. First visits have no score."""
    from research.risk_models import data, inference

    model = inference.load(inference.verify(), "logistic_regression", "context")
    scored = [r for r in rows if r["first_visit"] == "0"]
    chance = iter(model.probability(model.score(data.to_features(scored, data.INPUT_SETS["context"]))))
    return [float(next(chance)) if r["first_visit"] == "0" else None for r in rows]


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def freeze() -> dict[str, Any]:
    """Choose every threshold on the validation sessions, and write down the plan."""
    rows, estimates = sessions.read("validation"), ranking.load()
    assert estimates is not None
    groups = Groups(rows)
    curve, strict = {}, {}
    for strategy in STRATEGIES:
        curve[strategy] = {}
        for level in GRID:
            played = run(rows, Setup(strategy, level), estimates)
            found = point(groups, played)
            curve[strategy][str(level)] = {
                "false_acceptance_wallet": found["false_acceptance_wallet"]["mean"],
                "served_sent_to_review": found["served_sent_to_review"]["mean"],
                "extra_seconds": found["extra_seconds"]["mean"],
            }
        strict[strategy] = max(l for l in GRID if curve[strategy][str(l)]["false_acceptance_wallet"] <= STRICT_TARGET)
    usual = estimates.ask_from

    # Return visits only: a first visit has no score, and stays with the average as before.
    returning = [r["first_visit"] == "0" and bool(s) for r, s in zip(rows, groups.served, strict=True)]
    signs = play.starting_estimates(rows, estimates)
    asked = sum(bool(k and s >= usual) for k, s in zip(returning, signs, strict=True))
    chances = sorted((a for k, a in zip(returning, model_estimates(rows), strict=True) if k and a is not None), reverse=True)
    level = chances[asked - 1]
    return {
        "note": "Written before any held-out session was made. Thresholds come from validation sessions only.",
        "operating_points": {
            "usual": {
                "rule": "The level built into the service: an average visit. Chosen in Phase 9 before any strategy was run.",
                "levels": dict.fromkeys(STRATEGIES, usual),
            },
            "strict": {
                "rule": f"The highest level of the grid at which at most {STRICT_TARGET:.0%} of wallet attacks were granted on validation.",
                "levels": strict,
            },
        },
        "logistic_regression_level": {
            "rule": "On genuine return visits of validation, it asks as many as the simple signs do. Its odds are then shifted so that this level becomes the usual one.",
            "level": level, "genuine_return_visits_asked": asked, "of": sum(returning),
        },
        "grid": GRID,
        "validation_curve": curve,
        "comparisons": [f"{a} minus {b}" for a, b in COMPARISONS],
        "main_measures": ["extra_seconds", "served_sent_to_review", "false_acceptance_wallet"],
        "similar_error_rate": "False acceptance within 2 percentage points. Otherwise the comparison is qualified.",
        "intervals": f"95%, {RESAMPLES} draws of whole people. Each strategy gets the same draws. No correction for several comparisons.",
        "heldout": {"group": "B", "seed": 101, "sessions": "every visit of every suitable person"},
        "trials": {"count": TRIALS, "sessions": TRIAL_SESSIONS, "first_seed": 1001, "drawn_again": "people and real takeovers"},
        "resampling_seed": 12,
        "violations": "Counted in every run: grants without every required check, and optional checks asked too late.",
        "inputs_sha256": {
            "validation": digest(sessions.FROZEN / "validation.csv.gz"),
            "estimates": digest(ranking.ESTIMATES),
            "risk_protocol": digest(RISK / "protocol.json"),
            "service_results": digest(sessions.simulator.HERE / "service_results.json"),
            "face_results": digest(sessions.simulator.FACE_RESULTS),
        },
        "policy_version": play.policy.version,
    }


def read_protocol() -> dict[str, Any]:
    plan = json.loads(PROTOCOL.read_text())
    now = {
        "validation": digest(sessions.FROZEN / "validation.csv.gz"), "estimates": digest(ranking.ESTIMATES),
        "risk_protocol": digest(RISK / "protocol.json"),
        "service_results": digest(sessions.simulator.HERE / "service_results.json"),
        "face_results": digest(sessions.simulator.FACE_RESULTS),
    }
    changed = [name for name, value in plan["inputs_sha256"].items() if now[name] != value]
    if changed or plan["policy_version"] != play.policy.version:
        raise SystemExit(f"Changed since the plan was frozen: {changed or 'the policy'}")
    return plan


# --- ablations and what-ifs -----------------------------------------------------------------


def ablations(rows: list[Row], estimates: Estimates, plan: dict[str, Any]) -> dict[str, Any]:
    """Take one optional part away at a time. The required checks stay in every run."""
    usual = estimates.ask_from
    signs = play.starting_estimates(rows, estimates)
    groups = Groups(rows)
    mixed = signs.copy()
    may = groups.served | groups.wallet
    mixed[may] = np.random.default_rng(plan["resampling_seed"]).permutation(signs[may])
    model = model_estimates(rows)
    gain = Setup("information_gain", usual)
    runs: dict[str, tuple[Setup, list[float | None] | None]] = {
        "no_optional_check": (Setup(None, usual), None),
        "every_check_for_everyone": (Setup("fixed_order", 0.0), None),
        "information_gain": (gain, None),
        "random_order": (Setup("information_gain", usual, random_order=True), None),
        "signs_mixed_up": (gain, mixed.tolist()),
        "no_signs": (gain, [estimates.base_rate] * len(rows)),
        "logistic_regression": (gain, model),
        "logistic_regression_matched": (gain, shifted(model, plan["logistic_regression_level"]["level"], usual)),
        **{f"photo_known_at_once.{s}": (Setup(s, usual, photo_known_at_once=True), None) for s in STRATEGIES},
        **{f"with_phone_code.{s}": (Setup(s, usual, with_phone_code=True), None) for s in STRATEGIES},
    }
    return {name: point(groups, run(rows, setup, estimates, attack)) for name, (setup, attack) in runs.items()}


def shifted(chances: list[float | None], level: float, to: float) -> list[float | None]:
    """Move all odds by one factor, so that `level` becomes `to`."""
    factor = (to / (1 - to)) / (level / (1 - level))
    return [None if c is None else (to if c == level else (o := factor * c / (1 - c)) / (1 + o)) for c in chances]


FACE_SECONDS, FACE_FAILS = (2.0, 5.0, 8.0, 12.0), (0.02, 0.10, 0.20, 0.408)


def what_if(rows: list[Row], estimates: Estimates) -> list[dict[str, Any]]:
    """Strategy D against C if a photo took another time, or failed genuine people less often.

    Gives D its best case: the photo's result is known at once. The estimates are told the truth.
    """
    usual = estimates.ask_from
    face = estimates.checks["face_match"]
    found = []
    for fails in FACE_FAILS:
        genuine = dict(face.genuine) | {"failed": fails, "passed": 1 - fails - face.genuine["missing"]}
        for photo in FACE_SECONDS:
            changed = []
            for row in rows:
                result = row["face_match"]
                chance = zlib.crc32(f"what-if {row['session_id']}".encode()) / 2**32
                if row["genuine"] == "1" and result == "failed" and chance >= fails / face.genuine["failed"]:
                    result = "passed"
                changed.append(row | {"face_match": result, "face_match_seconds": str(float(row["face_match_seconds"]) * photo / 5.0)})
            told = play.changed(estimates, "face_match", genuine=genuine, seconds=photo)
            d, c = (
                point(Groups(changed), run(changed, Setup(s, usual, photo_known_at_once=True), told))
                for s in ("gain_per_second", "information_gain")
            )
            first = ranking._order("gain_per_second", ("face_match", "staff_card_check"), visit_of({"first_visit": "1"}), usual, told)[0][0]
            saved = c["extra_seconds"]["mean"] - d["extra_seconds"]["mean"]
            more = d["served_sent_to_review"]["mean"] - c["served_sent_to_review"]["mean"]
            found.append({
                "photo_seconds": photo, "face_fails_genuine": fails, "d_starts_with": first,
                "seconds_saved_per_session": round(saved, 3), "more_reviews_per_100": round(100 * more, 2),
                # If a review takes longer than this, D costs more time than it saves.
                "review_break_even_seconds": round(saved / more, 1) if first == "face_match" and more > 0 and saved > 0 else None,
            })
    return found


def one_trial(seed: int) -> list[dict[str, Any]]:
    """New made-up sessions, from people and takeovers drawn again."""
    plan, estimates = read_protocol(), ranking.load()
    assert estimates is not None
    source = sessions.simulator.read_features(sessions.simulator.DATA / "login_features.csv", plan["heldout"]["group"])
    rows = sessions.make(*sessions.resampled(*source, seed), plan["trials"]["sessions"], seed)
    groups, found = Groups(rows), []
    for at, chosen in plan["operating_points"].items():
        for strategy, level in chosen["levels"].items():
            r = point(groups, run(rows, Setup(strategy, level), estimates))
            found.append({
                "trial": seed - plan["trials"]["first_seed"] + 1, "seed": seed, "operating_point": at, "strategy": strategy,
                "sessions": len(rows), "wallet_attacks": r["false_acceptance_wallet"]["of"], "served": r["served_asked"]["of"],
                **{m: r[m]["mean"] for m in ("false_acceptance_all", "false_acceptance_wallet", "served_sent_to_review", "optional_prompts", "extra_seconds")},
                "median_seconds": r["seconds"]["median"], "p95_seconds": r["seconds"]["p95"],
                "violations": r["grants_without_every_required_check"] + r["checks_asked_after_a_required_check_did_not_pass"],
            })
    return found


def repeat_trials() -> list[dict[str, Any]]:
    plan = read_protocol()["trials"]
    with ProcessPoolExecutor(4) as pool:  # about 90 seconds on an M1
        done = pool.map(one_trial, range(plan["first_seed"], plan["first_seed"] + plan["count"]))
        return [row for trial in done for row in trial]


def summarise_trials(trials: list[dict[str, Any]]) -> dict[str, Any]:
    def series(at: str, strategy: str, measure: str) -> np.ndarray:
        return np.array([float(t[measure]) for t in trials if t["operating_point"] == at and t["strategy"] == strategy])

    measures = ("false_acceptance_all", "false_acceptance_wallet", "served_sent_to_review", "optional_prompts", "extra_seconds", "median_seconds", "p95_seconds")
    points = sorted({t["operating_point"] for t in trials}, reverse=True)
    return {
        "trials": len({t["trial"] for t in trials}),
        "violations": sum(int(t["violations"]) for t in trials),
        "spread": {at: {s: {m: interval(series(at, s, m)) for m in measures} for s in STRATEGIES} for at in points},
        "differences": {
            at: {f"{a} minus {b}": {m: interval(series(at, a, m) - series(at, b, m)) for m in measures} for a, b in COMPARISONS}
            for at in points
        },
    }


# --- everything together --------------------------------------------------------------------


def evaluate(trials: list[dict[str, Any]]) -> tuple[dict[str, Any], dict[str, dict[str, list[Played]]]]:
    plan, estimates = read_protocol(), ranking.load()
    assert estimates is not None
    rows = sessions.read("heldout")
    groups = Groups(rows)

    def main_runs(of: list[Row]) -> dict[str, dict[str, list[Played]]]:
        return {
            at: {s: run(of, Setup(s, level), estimates) for s, level in chosen["levels"].items()}
            for at, chosen in plan["operating_points"].items()
        }

    runs = main_runs(rows)
    reused = sessions.read("reused_test")
    reused_groups = Groups(reused)
    results = {
        "note": "SIMULATED sessions. They do not show how SHIELD performs with real people.",
        "protocol_sha256": digest(PROTOCOL),
        "sessions_sha256": digest(sessions.FROZEN / "heldout.csv.gz"),
        "sessions": len(rows), "people": len(groups.people),
        "genuine": int(groups.genuine.sum()), "attacks": int(groups.attack.sum()),
        "served": int(groups.served.sum()), "wallet_attacks": int(groups.wallet.sum()),
        "scan_seconds_added_to_every_session": play.SCAN_SECONDS,
        "operating_points": {at: compare(rows, r, plan["resampling_seed"]) for at, r in runs.items()},
        "ablations": ablations(rows, estimates, plan),
        "what_if": what_if(rows, estimates),
        "trials": summarise_trials(trials),
        "reused_test_people": {
            "note": "The Phase 8 test people, who were scored before. Shown for comparison only.",
            "sessions": len(reused),
            **{at: {s: point(reused_groups, p) for s, p in r.items()} for at, r in main_runs(reused).items()},
        },
    }
    return results, runs


def each_session(rows: list[Row], runs: dict[str, dict[str, list[Played]]]) -> bytes:
    """What every strategy did in every held-out session: the result, and the checks asked for."""
    short = {"face_match": "f", "staff_card_check": "c", "registered_phone_code": "p"}
    names = [(at, s) for at, r in runs.items() for s in r]
    text = io.StringIO()
    writer = csv.writer(text, lineterminator="\n")
    writer.writerow(["session_id", *(f"{at}.{s}" for at, s in names)])
    for i, row in enumerate(rows):
        writer.writerow([row["session_id"], *(f"{(p := runs[at][s][i]).result}:{''.join(short[c] for c in p.asked)}" for at, s in names)])
    return gzip.compress(text.getvalue().encode(), mtime=0)


def read_trials() -> list[dict[str, Any]]:
    with (RESULTS / "trials.csv").open(newline="") as file:
        return list(csv.DictReader(file))


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compare the four strategies on held-out sessions.")
    parser.add_argument("--freeze", action="store_true")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--keep-trials", action="store_true", help="use the saved trials, which take most of the time")
    options = parser.parse_args(arguments)
    if options.freeze:
        if PROTOCOL.exists():
            raise SystemExit("The plan is already frozen.")
        PROTOCOL.write_text(json.dumps(freeze(), indent=1) + "\n")
        print(PROTOCOL.read_text())
        return 0

    from research.experiments import report

    if not options.check and not options.keep_trials:
        trials = repeat_trials()
        with (RESULTS / "trials.csv").open("w", newline="") as file:
            writer = csv.DictWriter(file, trials[0], lineterminator="\n")
            writer.writeheader()
            writer.writerows(trials)
    results, runs = evaluate(read_trials())
    made: dict[str, bytes] = {
        "metrics.json": (json.dumps(results, indent=1) + "\n").encode(),
        "TABLES.md": report.tables(results).encode(),
        "each_session.csv.gz": each_session(sessions.read("heldout"), runs),
    }
    if options.check:
        different = [n for n, content in made.items() if (RESULTS / n).read_bytes() != content]
        print(f"Different from the saved results: {', '.join(different)}" if different else "Same as the saved results.")
        return int(bool(different))
    for name, content in made.items():
        (RESULTS / name).write_bytes(content)
    (RESULTS / "environment.json").write_text(json.dumps({
        "python": platform.python_version(), "numpy": np.__version__, "machine": platform.machine(), "system": platform.system(),
    }, indent=1) + "\n")
    report.plots(results)
    print(made["TABLES.md"].decode())
    return 0


if __name__ == "__main__":
    sys.exit(main())
