"""Missing values and class sizes of the simulated sessions. Changes nothing in them.

    backend/.venv/bin/python -m research.simulation.describe   # needs research/simulation/data/
"""

import sys
from collections import Counter
from pathlib import Path

from research.adaptive.prepare import load_split
from research.simulation.scenarios import SCENARIOS
from research.simulation.simulate import ASSUMED_CHECKS, INPUTS, SPLITS

RESULTS = Path(__file__).parents[1] / "results" / "simulation"
CHECKS = ("face_match", *ASSUMED_CHECKS)
NAMES = [name for name, _ in SPLITS]
INK, QUIET, GRID, BLUE, ORANGE = "#191919", "#666666", "#ececec", "#257de0", "#f47230"


def main() -> int:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    splits = {name: load_split(name) for name in NAMES}
    head = "| | " + " | ".join(n.capitalize() for n in NAMES) + " |\n|---|---|---|---|\n"

    def line(title: str, count) -> str:
        return f"| {title} | " + " | ".join(f"{count(rows):,} ({100 * count(rows) / len(rows):.1f}%)" for rows in splits.values()) + " |"

    def empty(name: str):
        return lambda rows: sum(row[name] == "" for row in rows)

    def nothing(name: str):
        return lambda rows: sum(row[name] == "missing" for row in rows)

    blank = [line(f"`{name}`", empty(name)) for name in (*INPUTS, "service_ms") if any(empty(name)(r) for r in splits.values())]
    never = [name for name in (*INPUTS, "service_ms") if not any(empty(name)(r) for r in splits.values())]
    unexplained = sum(row["reply_seconds"] == "" and row["scenario"] != "no_reply" for rows in splits.values() for row in rows)
    counts = {name: Counter(row["scenario"] for row in rows) for name, rows in splits.items()}
    (RESULTS / "TABLES.md").write_text(
        "# The simulated sessions: missing values and class sizes\n\n"
        "**Simulated.** Made by `research/simulation/describe.py`. The sessions themselves were not changed.\n\n"
        "## Missing values\n\n" + head + "\n".join(blank) + "\n" + "\n".join(line(f"`{c}` gave no result", nothing(c)) for c in CHECKS)
        + f"\n\nNever empty: {', '.join(f'`{n}`' for n in never)}. A reply time is empty only when nobody replied; exceptions: {unexplained}. "
        "Those sessions are never given to a risk model, so nothing was filled in. A check without a result is kept as its own outcome.\n\n"
        "## Sessions by class\n\n" + head + line("All sessions", len) + "\n" + line("Attacks", lambda rows: sum(r["genuine"] == "0" for r in rows)) + "\n"
        + line("Attacks that pass every required check", lambda rows: sum(r["genuine"] == "0" and r["passed_compulsory"] == "1" for r in rows)) + "\n\n"
        "## Sessions by scenario\n\n" + head
        + "\n".join(line(s.name.replace("_", " ").capitalize() + ("" if s.genuine else " (attack)"), lambda rows, n=s.name: sum(r["scenario"] == n for r in rows)) for s in SCENARIOS)
        + "\n\n![Sessions by scenario](classes.png)\n"
    )

    order = sorted(SCENARIOS, key=lambda s: -counts["train"][s.name])
    figure, axes = plt.subplots(1, 3, figsize=(11, 4), layout="constrained", sharey=True)
    for axis, name in zip(axes, NAMES, strict=True):
        shares = [100 * counts[name][s.name] / len(splits[name]) for s in order]
        axis.barh(range(len(order)), shares, color=[BLUE if s.genuine else ORANGE for s in order], height=0.65)
        for place, (share, s) in enumerate(zip(shares, order, strict=True)):
            axis.annotate(f"{counts[name][s.name]:,}", (share, place), xytext=(4, 0), textcoords="offset points", va="center", color=QUIET, fontsize=8)
        axis.set_yticks(range(len(order)), [s.name.replace("_", " ").capitalize() for s in order], color=INK)
        axis.set_ylim(len(order) - 0.5, -0.5)
        axis.set_xlim(0, 100)
        axis.set_title(f"{name.capitalize()}, {len(splits[name]):,} sessions", color=INK, loc="left", fontsize=9.5)
        axis.set_xlabel("Share of sessions, %", color=QUIET)
        axis.grid(axis="x", color=GRID, linewidth=0.8)
        axis.set_axisbelow(True)
        axis.tick_params(length=0, colors=QUIET)
        axis.tick_params(axis="y", labelcolor=INK)
        for side in axis.spines.values():
            side.set_visible(False)
    axes[2].legend([plt.Rectangle((0, 0), 1, 1, color=c) for c in (BLUE, ORANGE)], ["Genuine", "Attack"], frameon=False, loc="lower right", labelcolor=QUIET)
    figure.suptitle("Simulated sessions by scenario. Numbers are counts.", color=INK, x=0.01, ha="left", fontsize=11)
    figure.savefig(RESULTS / "classes.png", dpi=150, facecolor="white", metadata={"Software": None})
    return 0


if __name__ == "__main__":
    sys.exit(main())
