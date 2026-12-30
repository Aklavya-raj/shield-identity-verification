"""The review command: it finds changed numbers, and cannot open held-out labels or train.

Each case runs in a new process, on a copy without the test sessions.
"""

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

pytest.importorskip("xgboost")

RESEARCH = Path(__file__).parents[2] / "research"
TRACE = ("HEADLINE_TRACE.md", "headline_trace.csv")


@pytest.fixture
def copy(tmp_path):
    shutil.copytree(
        RESEARCH, tmp_path / "research", ignore=shutil.ignore_patterns("data", "__pycache__", "test.csv", "*.png")
    )
    return tmp_path


def run(folder: Path, *arguments: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, *(arguments or ("-m", "research.risk_models.review"))],
        cwd=folder, capture_output=True, text=True, timeout=120,
    )


def change(folder: Path, name: str, edit) -> None:
    path = folder / "research" / name
    content = json.loads(path.read_text())
    edit(content)
    path.write_text(json.dumps(content, indent=1) + "\n")


def test_the_review_passes_without_the_test_sessions_and_writes_the_same_trace(copy):
    for name in TRACE:
        (copy / "research/results/risk_models" / name).unlink()
    done = run(copy, "-m", "research.risk_models.review", "--write")
    assert done.returncode == 0, done.stdout + done.stderr
    assert "FAIL" not in done.stdout and done.stdout.count("ok  ") == 13
    for name in TRACE:
        folder = Path("research/results/risk_models")
        assert (copy / folder / name).read_bytes() == (RESEARCH.parent / folder / name).read_bytes()


@pytest.mark.parametrize(
    ("name", "edit", "failed"),
    [
        (
            "results/risk_models/metrics.json",
            lambda m: m["test"]["all"]["xgboost"]["at_5_percent"]["confusion"].update(attack_flagged=60),
            "Saved test counts agree",
        ),
        (
            "results/risk_models/metrics.json",
            lambda m: m["test"]["all"]["xgboost"]["at_the_rules_rate"].update(level=0.0),
            "Saved test counts agree",
        ),
        (
            "results/risk_models/metrics.json",
            lambda m: m["validation"]["context"]["neural_network"]["roc_auc"].update(value=0.7),
            "Validation metrics repeat",
        ),
        ("results/risk_models/latency.json", lambda x: x["batch_sizes"].update(one_session=2), "Latency record"),
        (
            "risk_models/protocol.json",
            lambda p: p["artifacts"]["all"]["logistic_regression"].update(matched_level=0.05),
            "Thresholds follow from validation labels",
        ),
        (
            "risk_models/protocol.json",
            lambda p: p["artifacts"]["all"]["neural_network"]["size"].update(parameters=194),
            "Neural network parameters",
        ),
        (
            "results/risk_models/openings.json",
            lambda o: o[-1].update(protocol_sha256="0"),
            "Last opening used this protocol",
        ),
    ],
)
def test_a_changed_number_fails_the_right_check(copy, name, edit, failed):
    change(copy, name, edit)
    done = run(copy)
    assert done.returncode == 1, done.stderr
    assert any(line.startswith("FAIL") and failed in line for line in done.stdout.splitlines()), done.stdout


def test_held_out_labels_cannot_be_opened(copy):
    (copy / "research/risk_models/frozen/test.csv").write_text("session_id,attack\n")
    done = run(
        copy, "-c",
        "from research.risk_models import data, review; review.close_held_out_files(); data.read_frozen('test')",
    )
    assert "PermissionError: The review may not open test.csv" in done.stderr


def test_training_code_is_not_loaded(copy):
    done = run(
        copy, "-c",
        "import sys\nfrom research.risk_models import review\nassert review.main([]) == 0\n"
        "assert not {'torch', 'research.risk_models.models', 'research.risk_models.train'} & set(sys.modules)",
    )
    assert done.returncode == 0, done.stderr
