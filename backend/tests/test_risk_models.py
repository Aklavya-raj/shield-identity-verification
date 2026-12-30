"""The risk models: honest splits, correct measures, and models that load as they were saved.

Skipped if the packages in research/requirements.txt are not installed. The training tests
use small invented sessions, so they do not need the login data.
"""

import copy
import csv
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("torch")
pytest.importorskip("xgboost")
metrics = pytest.importorskip("sklearn.metrics")

from research.risk_models import data, evaluate, inference, measures, models, report, train  # noqa: E402
from research.simulation import simulate  # noqa: E402

FOLDER = Path(train.__file__).parent
PROTOCOL = json.loads((FOLDER / "protocol.json").read_text())
NAMES = data.feature_names(data.INPUT_SETS["all"])


def invented(people: int, seed: int) -> data.Sessions:
    """Attacks mostly come from a new network and are answered slowly."""
    source = np.random.default_rng(seed)
    subject = np.repeat([f"p{seed}_{n}" for n in range(people)], 6)
    attack = (source.random(len(subject)) < 0.2).astype(int)
    x = source.normal(size=(len(subject), len(NAMES)))
    x[:, NAMES.index("new_network")] = source.random(len(subject)) < 0.1 + 0.6 * attack
    x[:, NAMES.index("new_country")] = source.random(len(subject)) < 0.05 + 0.5 * attack
    x[:, NAMES.index("reply_seconds")] += attack
    return data.Sessions(x, attack, subject, np.where(attack == 1, "relayed_request", "normal"))


@pytest.fixture(scope="module")
def trained():
    # One setting for each model keeps this quick.
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(
            train, "CHOICES", {name: (f, options[:2]) for name, (f, options) in train.CHOICES.items()}
        )
        return train.train_all(NAMES, invented(150, 1), invented(80, 2)), train.train_all(
            NAMES, invented(150, 1), invented(80, 2)
        )


# --- reading the sessions -----------------------------------------------------------------


@pytest.fixture
def folder(tmp_path):
    rows = [
        # person, split, passed, scenario, genuine, first visit
        ("a", "train", 1, "normal", 1, 0),
        ("a", "train", 0, "copied_credential", 0, 0),
        ("a", "train", 1, "normal", 1, 1),
        ("b", "validation", 1, "normal", 1, 0),
        ("c", "test", 1, "borrowed_wallet", 0, 0),
    ]
    (tmp_path / "data").mkdir()
    with (tmp_path / "data" / "sessions.csv").open("w", newline="") as file:
        writer = csv.DictWriter(file, simulate.SESSION_FIELDS)
        writer.writeheader()
        for n, (person, split, passed, _, _, first) in enumerate(rows):
            writer.writerow(
                dict.fromkeys(simulate.INPUTS, 1)
                | {
                    "session_id": n, "subject_id": person, "split": split,
                    "passed_compulsory": passed, "service_ms": 1, "first_visit": first,
                }
            )
    with (tmp_path / "data" / "labels.csv").open("w", newline="") as file:
        writer = csv.DictWriter(file, simulate.LABEL_FIELDS)
        writer.writeheader()
        for n, (_, _, _, scenario, genuine, _) in enumerate(rows):
            writer.writerow({"session_id": n, "scenario": scenario, "genuine": genuine})
    names = ("sessions.csv", "labels.csv")
    digests = {n: hashlib.sha256((tmp_path / "data" / n).read_bytes()).hexdigest() for n in names}
    (tmp_path / "simulation_summary.json").write_text(json.dumps({"sha256": digests}))
    return tmp_path


def test_only_return_visits_of_the_asked_split_that_passed(folder):
    found = [data.load_rows(split, folder) for split in ("train", "validation", "test")]
    assert [[row["subject_id"] for row in rows] for rows in found] == [["a"], ["b"], ["c"]]
    assert [[row["attack"] for row in rows] for rows in found] == [["0"], ["0"], ["1"]]
    assert data.count_eligible("train", folder) == {
        "passed_compulsory": 2, "first_visits_not_scored": 1, "scored": 1,
    }


def test_changed_sessions_are_refused(folder):
    path = folder / "data" / "labels.csv"
    path.write_text(path.read_text().replace("borrowed_wallet", "normal"))
    with pytest.raises(SystemExit, match=r"labels\.csv is not the file"):
        data.load_rows("test", folder)


def test_features_are_allowed_inputs_without_the_simulators_own_rules():
    allowed = set(simulate.INPUTS) - {"hour", "weekday", "first_visit", "requests_sent"}
    assert set(NAMES) - {"hour_sin", "hour_cos", "weekday_sin", "weekday_cos"} == allowed
    assert set(data.feature_names(data.INPUT_SETS["context"])) == set(NAMES) - {"reply_seconds"}
    late, early = ({name: "0" for name in simulate.INPUTS} | {"hour": h} for h in ("23", "0"))
    x = data.to_features([late, early], simulate.INPUTS)
    assert np.abs(x[0] - x[1]).max() < 0.3  # 23:00 is close to midnight


# --- training -----------------------------------------------------------------------------


def test_training_again_gives_the_same_models(trained):
    (first, records, _), (second, again, _) = trained
    assert records == again
    assert {n: m.saved for n, m in first.items()} == {n: m.saved for n, m in second.items()}


def test_saved_models_give_the_librarys_own_scores(trained):
    """Saved models are scored by our own few lines, so compare them with the library that fitted them."""
    (made, _, _), _ = trained
    x = invented(60, 3).x
    for name, model in made.items():
        again = inference.scorer(inference.decode(inference.encode(model.saved, name), name))
        np.testing.assert_allclose(again(x), model.original(x), atol=1e-5, err_msg=name)


def test_every_model_finds_something(trained):
    (made, _, _), _ = trained
    fresh = invented(100, 4)
    for name, model in made.items():
        assert metrics.roc_auc_score(fresh.attack, model.score(fresh.x)) > 0.65, name


def test_cross_validation_never_scores_people_it_trained_on():
    sessions, seen = invented(40, 5), []

    def spy(x, attack):
        fitted = {row.tobytes() for row in x}

        def score(rows):
            people = {p for p, row in zip(sessions.subject, sessions.x, strict=True) if row.tobytes() in fitted}
            held = {
                p
                for p, row in zip(sessions.subject, sessions.x, strict=True)
                if row.tobytes() in {r.tobytes() for r in rows}
            }
            seen.append((people, held))
            return rows[:, 0]

        return type("Spy", (), {"score": staticmethod(score)})

    train.cross_validate(spy, {}, sessions)
    assert len(seen) == train.FOLDS
    assert all(people and held and not people & held for people, held in seen)


def test_training_opens_no_test_people(monkeypatch, tmp_path):
    monkeypatch.setattr(data, "load_real_logins", lambda: pytest.fail("the real logins were opened"))
    asked = []
    frozen = data.read_frozen("validation")
    people = {"train": "a", "validation": "b"}  # any other split fails
    monkeypatch.setattr(
        data, "load_rows",
        lambda split: asked.append(split) or [row | {"subject_id": people[split]} for row in frozen],
    )
    monkeypatch.setattr(data, "count_eligible", lambda split: asked.append(split) or {})
    monkeypatch.setattr(train, "train_all", lambda *_: ({}, {}, {}))
    monkeypatch.setattr(train, "learning_curves", lambda *_: {})
    monkeypatch.setattr(train, "importance", lambda *_: {})
    monkeypatch.setattr(train, "timing_comparison", lambda *_: {})
    monkeypatch.setattr(train, "CHOICES", {})
    monkeypatch.setattr(train, "HERE", tmp_path)
    monkeypatch.setattr(train, "sha256", lambda path: "0")
    monkeypatch.setattr(inference, "verify", lambda: {})
    train.main()
    assert set(asked) == {"train", "validation"}


def test_the_network_must_stay_small():
    few = invented(5, 6)
    with pytest.raises(ValueError, match="fewer than"):
        models.neural_network(few.x, few.attack, hidden=[400, 400], epochs=1)
    for record in PROTOCOL["artifacts"].values():
        assert 0 < record["neural_network"]["size"]["parameters"] < 100_000
    network = models.train_network(few.x, few.attack, [16], 1)
    count = models.size(models.neural_network(few.x, few.attack, [16], 1).saved)["parameters"]
    assert count == models.parameters(network)


# --- calibration and the alarm level ------------------------------------------------------


def test_calibration_recovers_known_chances():
    source = np.random.default_rng(0)
    scores = source.normal(size=20_000)
    attack = (source.random(20_000) < 1 / (1 + np.exp(-(1.5 * scores - 2)))).astype(int)
    curve = models.calibrate(scores, attack)
    assert (curve.slope, curve.constant) == pytest.approx((1.5, -2), abs=0.1)
    assert measures.calibration_error(measures.groups(curve(scores), attack)) < 0.01
    assert measures.calibration_error(measures.groups(np.full(20_000, 0.9), attack)) > 0.5


def test_the_alarm_level_keeps_false_alarms_within_the_limit():
    attack = np.repeat([0, 1], [100, 50])
    scores = np.concatenate([np.arange(100), np.arange(50, 100)]).astype(float)
    assert models.alarm_level(scores, attack, 0.05) == 95
    ties = np.concatenate([np.repeat([0.0, 1.0], [80, 20]), np.ones(50)])
    level = models.alarm_level(ties, attack, 0.05)
    assert (ties[attack == 0] >= level).mean() == 0


# --- measuring ----------------------------------------------------------------------------


def test_measures_agree_with_scikit_learn():
    source = np.random.default_rng(1)
    attack = (source.random(3000) < 0.1).astype(int)
    for scores in (source.normal(size=3000) + attack, np.round(source.normal(size=3000) + attack)):
        weights = source.integers(0, 4, 3000).astype(float)
        ours = measures.Ranking(scores, attack)(weights)
        theirs = (
            metrics.roc_auc_score(attack, scores, sample_weight=weights),
            metrics.average_precision_score(attack, scores, sample_weight=weights),
        )
        assert ours == pytest.approx(theirs, abs=1e-9)


def test_resampling_keeps_each_persons_sessions_together():
    sessions = invented(50, 7)
    for weights in measures.resamples(sessions)[:20]:
        for person in set(sessions.subject.tolist()):
            assert len(set(weights[sessions.subject == person])) == 1


def test_counts_and_rates_at_an_alarm_level():
    #          caught, missed, false alarm, passed
    attack = np.repeat([1, 1, 0, 0], [6, 4, 3, 87])
    scores = np.repeat([1.0, 0.0, 1.0, 0.0], [6, 4, 3, 87])
    sessions = data.Sessions(
        np.empty((100, 0)), attack, np.array([f"p{n}" for n in range(100)]),
        np.where(attack == 1, "borrowed_wallet", "normal"),
    )
    at = measures.at_level(1.0, measures.Scored(scores, None, 1.0, 1.0), sessions, measures.resamples(sessions))
    assert list(at["confusion"].values()) == [6, 4, 3, 87]
    flat = metrics.precision_recall_fscore_support(attack, scores, average="binary")
    assert (at["precision"], at["recall"], at["f1"]) == pytest.approx(flat[:3], abs=1e-4)
    assert at["accuracy"] == pytest.approx(0.93)
    assert (at["false_alarms"]["flagged"], at["false_alarms"]["of"]) == (3, 90)
    assert at["caught_by_scenario"]["borrowed_wallet"]["sparse"]
    assert not at["false_alarms"]["sparse"]


# --- opening the test people --------------------------------------------------------------


def test_every_opening_is_written_down_before_it_is_used(tmp_path):
    path = tmp_path / "openings.json"
    evaluate.open_test(path, "one", None)  # interrupted: nothing more is written
    evaluate.open_test(path, "one", None)
    with pytest.raises(SystemExit, match="already opened"):
        evaluate.open_test(path, "two", None)
    evaluate.open_test(path, "two", "fixed a bug")
    history = json.loads(path.read_text())
    assert [o["reason"] for o in history] == ["first use", "same protocol again", "fixed a bug"]
    assert {o["status"] for o in history} == {"opened"}


def test_the_opening_comes_before_any_test_label(monkeypatch, tmp_path):
    path = tmp_path / "openings.json"

    def load_rows(split):
        assert split == "test"
        assert json.loads(path.read_text())[-1]["status"] == "opened"
        raise InterruptedError

    monkeypatch.setattr(evaluate, "OPENINGS", path)
    monkeypatch.setattr(data, "load_rows", load_rows)
    monkeypatch.setattr(sys, "argv", ["evaluate"])
    with pytest.raises(InterruptedError):
        evaluate.main()
    assert len(json.loads(path.read_text())) == 1


# --- the frozen files ---------------------------------------------------------------------


def test_the_frozen_protocol_is_complete():
    protocol = inference.verify()
    assert {(s, m) for s, found in protocol["artifacts"].items() for m in found} == {
        (s, m) for s in ("all", "context") for m in inference.MODELS
    }
    assert set(protocol["splits"]) == {"train", "validation"}
    assert protocol["splits"]["train"]["people_sha256"] != protocol["splits"]["validation"]["people_sha256"]


def without(path: str):
    def change(folder: Path, protocol: dict) -> None:
        *parents, last = path.split("/")
        for name in parents:
            protocol = protocol[name]
        del protocol[last]

    return change


def edit_model(name: str):
    def change(folder: Path, protocol: dict) -> None:
        path = folder / "models" / name
        content = inference.decode(path.read_bytes(), name)
        content["edited"] = True
        path.write_bytes(inference.encode(content, name))

    return change


@pytest.mark.parametrize(
    ("change", "message"),
    [
        *[
            (without(f"artifacts/{label}/{model}/{field}"), f"has no {field}")
            for label, model, field in [
                ("all", "logistic_regression", "sha256"),
                ("context", "isolation_forest", "sha256"),
                ("all", "xgboost", "alarm_level"),
                ("context", "neural_network", "size"),
                ("all", "simple_rule", "calibration"),
            ]
        ],
        (without("artifacts/context/xgboost"), "xgboost (context) is not described"),
        (without("positive_class"), "has no positive_class"),
        (without("frozen_files"), "has no frozen_files"),
        *[(edit_model(PROTOCOL["artifacts"][s][m]["file"]), "was changed") for s in data.INPUT_SETS for m in inference.MODELS],
        (lambda folder, protocol: (folder / "models" / "xgboost.all.json").unlink(), "has no model file"),
        (lambda folder, protocol: (folder / "frozen" / "validation.csv").write_text("x"), "validation.csv is missing or"),
        (
            lambda folder, protocol: protocol["artifacts"]["all"]["xgboost"]["features"].reverse(),
            "made for other features",
        ),
    ],
)
def test_missing_metadata_or_a_changed_file_is_refused(tmp_path, change, message):
    folder = tmp_path / "risk_models"
    shutil.copytree(FOLDER, folder, ignore=shutil.ignore_patterns("__pycache__", "*.py"))
    inference.verify(folder)
    protocol = copy.deepcopy(PROTOCOL)
    change(folder, protocol)
    (folder / "protocol.json").write_text(json.dumps(protocol))
    with pytest.raises(SystemExit) as refused:
        inference.verify(folder)
    assert message in str(refused.value)


FRESH = """
import csv, sys
import numpy as np, sklearn.base, sklearn.ensemble, sklearn.linear_model, torch, xgboost

def refuse(*_, **__): raise AssertionError("training was started")
xgboost.train = xgboost.Booster.update = torch.Tensor.backward = refuse
sklearn.linear_model.LogisticRegression.fit = sklearn.ensemble.IsolationForest.fit = refuse

from research.risk_models import data, inference
protocol = inference.verify()
rows = data.read_frozen("validation")
with (data.FROZEN / "validation_scores.csv").open(newline="") as file:
    saved = list(csv.DictReader(file))
assert [r["session_id"] for r in rows] == [s["session_id"] for s in saved]
for label, inputs in data.INPUT_SETS.items():
    x = data.to_sessions(rows, inputs).x
    for name in inference.MODELS:
        pipeline = inference.load(protocol, name, label)
        original = np.array([float(s[f"{name}.{label}"]) for s in saved])
        ours = pipeline.score(x)
        assert np.abs(ours - original).max() < 1e-5, (name, label)
        print(name, label, int((ours >= pipeline.alarm_level).sum()), int((original >= pipeline.alarm_level).sum()))
assert "research.risk_models.models" not in sys.modules and "research.risk_models.train" not in sys.modules
"""


def test_a_fresh_process_that_cannot_train_repeats_the_original_scores():
    done = subprocess.run(
        [sys.executable, "-c", FRESH], cwd=FOLDER.parents[1], capture_output=True, text=True, timeout=120
    )
    assert done.returncode == 0, done.stderr[-800:]
    lines = done.stdout.split("\n")[:-1]
    assert len(lines) == 10
    for line in lines:
        _, _, ours, original = line.split()
        assert abs(int(ours) - int(original)) <= 1, line  # a tie at the level may round either way


# --- the published report -----------------------------------------------------------------


def test_the_report_can_be_repeated_from_the_frozen_files(capsys):
    assert report.main(["--check"]) == 0
    assert "Every number matches" in capsys.readouterr().out


def test_the_report_names_another_protocol_or_other_sessions(monkeypatch):
    openings = json.loads((report.OUTPUT / "openings.json").read_text())
    report.check_test_sessions(openings)
    for name in ("sessions_sha256", "protocol_sha256"):
        with pytest.raises(SystemExit):
            report.check_test_sessions([*openings[:-1], openings[-1] | {name: "0"}])
    with pytest.raises(SystemExit):
        report.check_test_sessions([openings[-1] | {"status": "opened"}])


def test_a_changed_number_is_noticed():
    saved = json.loads((report.OUTPUT / "metrics.json").read_text())
    changed = copy.deepcopy(saved)
    changed["test"]["all"]["xgboost"]["roc_auc"]["value"] += 0.001
    assert report.differences(saved, saved) == []
    assert len(report.differences(saved, changed)) == 1


def test_no_test_person_was_trained_on():
    test = {row["subject_id"] for row in data.read_frozen("test")}
    known = {}
    for split in ("train", "validation"):
        known[split] = {row["subject_id"] for row in data.read_frozen("people") if row["split"] == split}
        assert data.digest(known[split]) == PROTOCOL["splits"][split]["people_sha256"]
    assert test and not test & known["train"] and not test & known["validation"]
    assert not known["train"] & known["validation"]
