"""Tables and figures of the final comparison, from the saved results."""

import csv
import json
from typing import Any

from research.experiments.compare import NAMES, RESULTS

Results = dict[str, Any]
POINTS = {"usual": "Usual level: ask from an average visit", "strict": "Strict level: ask on every visit"}
ABLATIONS = {
    "no_optional_check": "No optional check",
    "every_check_for_everyone": "Every check, for everyone",
    "information_gain": "C as built (simple signs)",
    "random_order": "C, but checks in random order",
    "signs_mixed_up": "C, but signs given to the wrong visits",
    "no_signs": "C, but no signs: every visit is average",
    "logistic_regression": "C with logistic regression",
    "logistic_regression_matched": "C with logistic regression, asking as rarely on return visits",
}


def pct(value: float, digits: int = 1) -> str:
    return f"{100 * value:.{digits}f}%"


def span(values: list[float], scale: float = 1, digits: int = 1) -> str:
    return f"{scale * values[0]:.{digits}f} to {scale * values[1]:.{digits}f}"


def share(m: dict[str, Any]) -> str:
    return f"{pct(m['mean'])} ({span(m['interval'], 100)})"


def grid(head: list[str], rows: list[list[Any]]) -> str:
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    return "\n".join(lines + ["| " + " | ".join(map(str, row)) + " |" for row in rows])


def computing() -> dict[str, float]:
    found = json.loads((RESULTS.parent / "benchmarks" / "metrics.json").read_text())["operations"]
    return {name: found[name]["0"]["median_ms"] for name in ("request_advice", "check_ranking", "risk_simple_rule", "risk_logistic_regression", "session")}


def tables(r: Results) -> str:
    parts = [
        "# Phase 12: the four strategies on held-out simulated sessions",
        "**Everything here is simulated** except the required checks' decisions, the service's computing time, the QR scan "
        "(test camera) and the face results (rendered faces). Times that people take are assumed. Made by "
        "`research/experiments/compare.py`; the meaning is in `research/EXPERIMENT_REPORT.md`.",
        f"{r['sessions']:,} sessions of {r['people']:,} people: {r['genuine']:,} genuine and {r['attacks']:,} attacks. "
        f"{r['served']:,} genuine sessions and {r['wallet_attacks']:,} attacks passed every required check. "
        "Intervals are 95%, from drawing whole people again.",
    ]
    for at, title in POINTS.items():
        found = r["operating_points"][at]
        s = found["strategies"]
        parts.append(f"## {title}")
        parts.append("### Errors\n\n" + grid(
            ["Strategy", "Attacks granted, of all attacks", "Of attacks with the student's wallet", "Borrowed wallets granted", "Relayed requests granted", "Genuine denied", "Genuine sent to review"],
            [[NAMES[n], share(v["false_acceptance_all"]), share(v["false_acceptance_wallet"]), share(v["borrowed_wallet_granted"]),
              share(v["relayed_request_granted"]), share(v["false_rejection"]), share(v["genuine_sent_to_review"])] for n, v in s.items()],
        ))
        parts.append("### Time and prompts, over genuine sessions that passed every required check\n\n" + grid(
            ["Strategy", "Seconds, median", "Seconds, P95", "Extra seconds, mean", "Prompts per session", "Optional prompts per 100", "Repeat requests per 100", "Sent to review"],
            [[NAMES[n], f"{v['seconds']['median']} ({span(v['seconds']['median_interval'])})", f"{v['seconds']['p95']} ({span(v['seconds']['p95_interval'])})",
              f"{v['extra_seconds']['mean']:.2f} ({span(v['extra_seconds']['interval'], digits=2)})", f"{v['prompts']['mean']:.2f}",
              f"{100 * v['optional_prompts']['mean']:.1f}", f"{100 * v['repeat_requests']['mean']:.1f}", share(v["served_sent_to_review"])] for n, v in s.items()],
        ))
        parts.append("### Paired differences\n\n" + grid(
            ["Difference", "Wallet attacks granted, points", "Genuine sent to review, points", "Optional prompts per 100", "Extra seconds, mean", "Seconds, median", "Seconds, P95", "Sessions played differently"],
            [[f"{NAMES[a][0]} minus {NAMES[b][0]}", *(f"{k * d[m]['difference']:.{g}f} ({span(d[m]['interval'], k, g)})" for m, k, g in (
                ("false_acceptance_wallet", 100, 1), ("served_sent_to_review", 100, 1), ("optional_prompts", 100, 1), ("extra_seconds", 1, 2), ("median", 1, 2), ("p95", 1, 2))),
              f"{d['sessions_played_differently']:,}"] for name, d in found["differences"].items() for a, b in [name.split(" minus ")]],
        ))
    t = r["trials"]
    parts.append(f"## {t['trials']} repeated trials\n\nEach trial makes 10,000 new sessions and draws the people and the real takeovers again. "
        "The middle 95% of trials:\n\n" + grid(
        ["Level", "Strategy", "Wallet attacks granted", "Genuine sent to review", "Extra seconds, mean", "Seconds, P95"],
        [[at, NAMES[n], f"{span(v['false_acceptance_wallet'], 100)}%", f"{span(v['served_sent_to_review'], 100)}%", span(v["extra_seconds"], digits=2), span(v["p95_seconds"])]
         for at in POINTS for n, v in t["spread"][at].items()]))

    def ablation(v: dict[str, Any]) -> list[str]:
        return [pct(v["false_acceptance_wallet"]["mean"]), pct(v["borrowed_wallet_granted"]["mean"]), pct(v["relayed_request_granted"]["mean"]),
                pct(v["served_asked"]["mean"]), pct(v["served_sent_to_review"]["mean"]), f"{v['extra_seconds']['mean']:.2f}"]

    a = r["ablations"]
    head = ["Wallet attacks granted", "Borrowed", "Relayed", "Genuine asked", "Genuine sent to review", "Extra seconds, mean"]
    parts.append("## Taking parts away, at the usual level\n\n" + grid(["Version", *head], [[title, *ablation(a[name])] for name, title in ABLATIONS.items()]))
    for group, title in (("photo_known_at_once", "If the photo's result were known at once"), ("with_phone_code", "If a phone code were also available")):
        parts.append(f"## {title}\n\n" + grid(["Strategy", *head], [[title_, *ablation(a[f"{group}.{s}"])] for s, title_ in NAMES.items()]))
    parts.append("## What would have to change for D to help\n\nD against C, with the photo's result known at once, which is D's best case. "
        "*Break-even* is the length of a manual review above which D costs more time than it saves.\n\n" + grid(
        ["Photo takes", "Face check fails genuine people", "D starts with", "Seconds saved per session", "More reviews per 100", "Break-even review"],
        [[f"{w['photo_seconds']:.0f} s", pct(w["face_fails_genuine"]), "face" if w["d_starts_with"] == "face_match" else "card", f"{w['seconds_saved_per_session']:.2f}",
          f"{w['more_reviews_per_100']:.2f}", f"{w['review_break_even_seconds']:.0f} s" if w["review_break_even_seconds"] else "same as C"] for w in r["what_if"]]))
    reused = r["reused_test_people"]
    parts.append(f"## The earlier test people, for comparison only\n\n{reused['sessions']:,} sessions of people whom Phase 8 already scored.\n\n" + grid(
        ["Level", "Strategy", *head], [[at, NAMES[n], *ablation(v)] for at in POINTS for n, v in reused[at].items()]))
    c = computing()
    parts.append("## Computing time added (measured in Phase 10)\n\n" + grid(["Part", "Median"], [
        ["Ranking the checks", f"{c['check_ranking']:.3f} ms"], ["Simple rule; logistic regression", f"{c['risk_simple_rule']:.3f} ms; {c['risk_logistic_regression']:.3f} ms"],
        ["One whole request for advice", f"{c['request_advice']:.1f} ms"], ["A whole session without advice", f"{c['session']:.1f} ms"]]))
    with (RESULTS / "live.csv").open(newline="") as file:
        live = list(csv.DictReader(file))
    every = [v for at in POINTS for v in (*r["operating_points"][at]["strategies"].values(), *reused[at].values())] + list(a.values())
    parts.append("## Required checks\n\n" + grid(["Where", "Grants without every required check", "Optional checks asked too late"], [
        [f"{len(every)} runs on held-out and earlier test sessions", sum(v["grants_without_every_required_check"] for v in every), sum(v["checks_asked_after_a_required_check_did_not_pass"] for v in every)],
        [f"{t['trials']} trials, {len(POINTS) * len(NAMES)} runs each", f"{t['violations']} of either kind", ""],
    ]) + f"\n\n{sum(x['same'] == '1' for x in live)} of {len(live)} kinds of visit gave the same checks and decision in the real service as in this replay.")
    return "\n\n".join(parts) + "\n"


INK, QUIET, GRID, BLUE, ORANGE = "#191919", "#666666", "#ececec", "#257de0", "#f47230"


def plots(r: Results) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({"font.size": 9})

    def clean(axis: "plt.Axes", names: list[str], title: str) -> None:
        axis.set_yticks(range(len(names)), names, color=INK)
        axis.set_ylim(len(names) - 0.5, -0.5)
        axis.set_xlim(left=0)
        axis.tick_params(colors=QUIET, length=0)
        axis.tick_params(axis="y", labelcolor=INK)
        axis.grid(axis="x", color=GRID, linewidth=0.8)
        axis.set_axisbelow(True)
        axis.set_title(title, color=INK, loc="left", fontsize=9.5)
        for side in axis.spines.values():
            side.set_visible(False)

    measures = (("false_acceptance_wallet", "Wallet attacks granted, %", 100), ("served_sent_to_review", "Genuine sent to review, %", 100), ("extra_seconds", "Extra seconds, mean (assumed)", 1))
    figure, axes = plt.subplots(1, 3, figsize=(11, 3.2), layout="constrained", sharey=True)
    for axis, (measure, title, scale) in zip(axes, measures, strict=True):
        for at, color, move in (("usual", BLUE, -0.14), ("strict", ORANGE, 0.14)):
            for place, v in enumerate(r["operating_points"][at]["strategies"].values()):
                m = v[measure]
                axis.plot([scale * x for x in m["interval"]], [place + move] * 2, color=color, linewidth=2, alpha=0.5)
                axis.scatter(scale * m["mean"], place + move, color=color, s=45, edgecolor="white", zorder=3, label=f"{at.capitalize()} level" if place == 0 else None)
                axis.annotate(f"{scale * m['mean']:.1f}", (scale * m["interval"][1], place + move), xytext=(7, 0), textcoords="offset points", va="center", color=QUIET, fontsize=8)
        clean(axis, list(NAMES.values()), title)
        axis.margins(x=0.15)
        axis.set_xlim(left=0)
    figure.legend(*axes[0].get_legend_handles_labels(), frameon=False, loc="outside lower right", ncols=2, labelcolor=QUIET)
    figure.suptitle("Simulated held-out sessions: lower is better in every panel", color=INK, x=0.01, ha="left", fontsize=11)
    figure.savefig(RESULTS / "strategies.png", dpi=150, facecolor="white", metadata={"Software": None})
    plt.close(figure)

    figure, axes = plt.subplots(1, 3, figsize=(11, 3.6), layout="constrained", sharey=True)
    for axis, (measure, title, scale) in zip(axes, measures, strict=True):
        values = [scale * r["ablations"][name][measure]["mean"] for name in ABLATIONS]
        axis.barh(range(len(values)), values, color=BLUE, height=0.6)
        for place, value in enumerate(values):
            axis.annotate(f"{value:.1f}", (value, place), xytext=(4, 0), textcoords="offset points", va="center", color=QUIET, fontsize=8)
        clean(axis, list(ABLATIONS.values()), title)
        axis.margins(x=0.15)
    figure.suptitle("Taking parts away, usual level, simulated held-out sessions", color=INK, x=0.01, ha="left", fontsize=11)
    figure.savefig(RESULTS / "ablations.png", dpi=150, facecolor="white", metadata={"Software": None})
    plt.close(figure)
