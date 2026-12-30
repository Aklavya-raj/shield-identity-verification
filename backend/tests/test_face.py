"""Phase 6: the optional face check, its stored templates and its failure cases.

Most tests use made-up embeddings. The last few use the real models and rendered
faces, and are skipped where those are not installed.
"""

import base64
import io
import json
import sqlite3
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import pytest

from backend.biometrics import face, models
from backend.biometrics.face import FaceReader, Reading, decode, similarity
from backend.biometrics.threshold import MATCH_THRESHOLD
from backend.config import BACKEND_DIR, Settings
from backend.routes.dependencies import get_face_reader
from backend.tests.conftest import Desk, code

RESEARCH = BACKEND_DIR.parent / "research" / "face_comparison"
REAL_MODELS = BACKEND_DIR / ".data" / "models"


def vector(angle: float) -> face.Embedding:
    """Unit vectors: the similarity of two is the cosine of the angle between them."""
    result = np.zeros(face.EMBEDDING_SIZE, np.float32)
    result[0], result[1] = np.cos(angle), np.sin(angle)
    return result


EDGE = float(np.arccos(MATCH_THRESHOLD))
READINGS = {
    b"person": Reading(vector(0)),
    b"same person": Reading(vector(EDGE - 0.01)),
    b"someone else": Reading(vector(EDGE + 0.01)),
}


class FakeReader:
    def __init__(self) -> None:
        self.seen: list[bytes] = []

    def read(self, picture: bytes) -> Reading:
        self.seen.append(picture)
        return READINGS.get(picture) or Reading(problem=picture.decode())  # type: ignore[arg-type]


@pytest.fixture
def reader(desk: Desk) -> FakeReader:
    fake = FakeReader()
    desk.client.app.dependency_overrides[get_face_reader] = lambda: fake  # type: ignore[attr-defined]
    return fake


def b64(picture: bytes) -> str:
    return base64.b64encode(picture).decode()


def enrol(desk: Desk, student_id: str, picture: bytes = b"person", **changes: Any) -> Any:
    return desk.client.put(
        f"/students/{student_id}/face",
        json={"consent": True, "photo": b64(picture), **changes},
        headers=desk.headers,
    )


def decide(desk: Desk, document: dict[str, str], picture: bytes | None, label: str = "one") -> Any:
    session = desk.session()
    reply = desk.client.post(
        f"/verification-sessions/{session}/decision",
        json={
            "credential": document,
            "holder_proof": desk.prove(desk.challenge(session), document, label),
            "face_photo": b64(picture) if picture else None,
        },
    )
    assert reply.status_code == 201, reply.text
    return reply.json()


@pytest.fixture
def enrolled(desk: Desk, reader: FakeReader) -> tuple[str, dict[str, str]]:
    credential = desk.credential()
    assert enrol(desk, credential["student_id"]).status_code == 200
    return credential["student_id"], desk.document(credential["id"])


@pytest.mark.parametrize(
    ("picture", "result", "reason", "outcome", "detail"),
    [
        (b"same person", "GRANT", "all_checks_passed", "passed", "match"),
        (b"someone else", "REVIEW", "face_differs", "failed", "different"),
        (None, "GRANT", "all_checks_passed", "missing", "no_photo"),
        (b"no_face", "GRANT", "all_checks_passed", "missing", "no_face"),
        (b"several_faces", "GRANT", "all_checks_passed", "missing", "several_faces"),
        (b"model_unavailable", "GRANT", "all_checks_passed", "missing", "model_unavailable"),
    ],
)
def test_face_result_in_the_decision(
    desk: Desk,
    enrolled: tuple[str, dict[str, str]],
    picture: bytes | None,
    result: str,
    reason: str,
    outcome: str,
    detail: str,
) -> None:
    decision = decide(desk, enrolled[1], picture)
    assert (decision["result"], decision["reason"]) == (result, reason)
    assert (decision["checks"]["face_match"], decision["face_result"]) == (outcome, detail)


def test_matching_face_does_not_replace_the_holder_proof(
    desk: Desk, enrolled: tuple[str, dict[str, str]]
) -> None:
    """A copied credential is not even compared, so it cannot be used to test faces."""
    decision = decide(desk, enrolled[1], b"same person", label="thief")
    assert decision["result"] == "DENY"
    assert (decision["checks"]["face_match"], decision["face_result"]) == ("not_reached", None)


def test_matching_face_does_not_rescue_a_revoked_credential(
    desk: Desk, enrolled: tuple[str, dict[str, str]]
) -> None:
    desk.revoke(json.loads(enrolled[1]["payload"])["credential_id"])
    decision = decide(desk, enrolled[1], b"same person")
    assert (decision["result"], decision["reason"]) == ("DENY", "credential_revoked")


def test_student_without_a_template_is_not_enrolled(desk: Desk, reader: FakeReader) -> None:
    document = desk.document(desk.credential()["id"])
    assert decide(desk, document, b"person")["face_result"] == "not_enrolled"


def test_template_can_be_replaced_and_removed(
    desk: Desk, enrolled: tuple[str, dict[str, str]]
) -> None:
    student, document = enrolled
    path = f"/students/{student}/face"
    assert desk.client.get(path, headers=desk.headers).json()["enrolled"] is True
    assert enrol(desk, student, b"someone else").status_code == 200
    assert decide(desk, document, b"person")["face_result"] == "different"
    assert desk.client.delete(path, headers=desk.headers).status_code == 204
    assert desk.client.get(path, headers=desk.headers).json() == {
        "enrolled": False,
        "enrolled_at": None,
    }
    assert decide(desk, document, b"person")["face_result"] == "not_enrolled"
    assert code(desk.client.delete(path, headers=desk.headers)) == "face_template_not_found"
    actions = [event["action"] for event in desk.audit()]
    assert (actions.count("face_enrolled"), actions.count("face_removed")) == (2, 1)


@pytest.mark.parametrize("method", ["get", "put", "delete"])
def test_only_the_issuer_handles_templates(desk: Desk, method: str) -> None:
    student = desk.student()["id"]
    body = {"json": {"consent": True, "photo": b64(b"person")}} if method == "put" else {}
    reply = getattr(desk.client, method)(f"/students/{student}/face", **body)
    assert reply.status_code == 401


def test_enrolment_needs_consent_and_a_usable_photo(desk: Desk, reader: FakeReader) -> None:
    student = desk.student()["id"]
    for consent in (False, None, "yes"):
        assert enrol(desk, student, consent=consent).status_code == 422
    assert reader.seen == []  # the photo is not even read without consent
    assert code(enrol(desk, student, b"no_face")) == "no_face"
    unavailable = enrol(desk, student, b"model_unavailable")
    assert (unavailable.status_code, code(unavailable)) == (503, "model_unavailable")
    assert enrol(desk, student, photo="A" * 400_001).status_code == 422
    assert code(enrol(desk, f"stu_{'0' * 32}")) == "student_not_found"


def test_register_holds_no_readable_template(
    desk: Desk, enrolled: tuple[str, dict[str, str]], settings: Settings
) -> None:
    decide(desk, enrolled[1], b"same person")
    plain = vector(0).astype("<f4").tobytes()
    for path in settings.database_path.parent.glob("register.db*"):
        content = path.read_bytes()
        assert plain[:16] not in content and b"person" not in content
    assert settings.face_key_path.stat().st_mode & 0o777 == 0o600
    log = json.dumps(desk.audit())
    assert "different" not in log and "match" not in log


def test_template_moved_to_another_student_is_unreadable(
    desk: Desk, enrolled: tuple[str, dict[str, str]], settings: Settings
) -> None:
    other = desk.student("DEMO-T002")
    issued = desk.issue(other["id"], desk.key(other["id"], "two")["id"]).json()
    with sqlite3.connect(settings.database_path) as database:
        database.execute("UPDATE face_templates SET student_id = ?", (other["id"],))
    decision = decide(desk, desk.document(issued["id"]), b"same person", label="two")
    assert decision["face_result"] == "template_unreadable"
    assert decision["checks"]["face_match"] == "missing"


@pytest.mark.parametrize("key", [None, b"", b"k" * 32])
def test_missing_or_wrong_key_never_matches(
    desk: Desk, enrolled: tuple[str, dict[str, str]], settings: Settings, key: bytes | None
) -> None:
    if key is None:
        settings.face_key_path.unlink()
    else:
        settings.face_key_path.write_bytes(key)
    assert decide(desk, enrolled[1], b"same person")["face_result"] == "template_unreadable"


def test_threshold_is_the_recorded_one() -> None:
    results = json.loads((RESEARCH / "results.json").read_text())
    assert results["threshold"] == MATCH_THRESHOLD
    assert results["calibration"]["false_match_rate"] <= results["target_false_match_rate"]
    assert results["models"] == {m.name: m.sha256 for m in (models.DETECTOR, models.EMBEDDER)}


def picture(kind: str, height: int = 80, width: int = 60) -> bytes:
    noise = np.random.default_rng(1).integers(0, 255, (height, width, 3), np.uint8)
    return cv2.imencode(kind, noise)[1].tobytes()


@pytest.mark.parametrize("kind", [".png", ".jpg"])
def test_pictures_are_read(kind: str) -> None:
    image = decode(picture(kind))
    assert image is not None and image.shape == (80, 60, 3)


def test_unreadable_pictures_are_refused(tmp_path: Path) -> None:
    png, jpeg = picture(".png"), picture(".jpg")
    # Claims to be 60,000 pixels wide. Refused before any memory is set aside.
    huge = png[:16] + (60_000).to_bytes(4) + png[20:]
    # An undamaged picture that is simply too wide.
    assert decode(picture(".png", 8, face.MAX_SIDE + 1)) is None
    assert decode(picture(".jpg", 8, face.MAX_SIDE + 1)) is None
    bad = [b"", b"text", png[:20], jpeg[:30], huge, b"\xff\xd8" + b"\xff" * 40, b"GIF89a" + png]
    reader = FaceReader(tmp_path)
    for content in bad:
        assert reader.read(content).problem == "picture_unreadable", content[:12]


def test_missing_or_altered_model_is_not_used(tmp_path: Path) -> None:
    reader = FaceReader(tmp_path)
    assert reader.read(picture(".png")).problem == "model_unavailable"
    (tmp_path / models.DETECTOR.name).write_bytes(b"not the model")
    assert reader.read(picture(".png")).problem == "model_unavailable"


def test_wrong_download_is_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(models, "urlopen", lambda *_, **__: io.BytesIO(b"something else"))
    with pytest.raises(models.ModelUnavailable, match="not the expected file"):
        models.fetch(tmp_path)
    assert list(tmp_path.iterdir()) == []


needs_models = pytest.mark.skipif(
    not (REAL_MODELS / models.EMBEDDER.name).exists(), reason="run fetch-face-models first"
)
needs_faces = pytest.mark.skipif(
    not (RESEARCH / "data" / "1").exists(), reason="run research/face_comparison/fetch_data.py"
)


@needs_models
def test_picture_without_a_face() -> None:
    blank = cv2.imencode(".png", np.full((200, 200, 3), 128, np.uint8))[1].tobytes()
    assert FaceReader(REAL_MODELS).read(blank).problem == "no_face"


@needs_models
@needs_faces
def test_real_models_on_rendered_faces() -> None:
    """Agrees with OpenCV's own SFace code, and refuses bad pictures of a good face."""
    reader = FaceReader(REAL_MODELS)
    path = RESEARCH / "data" / "1" / "0.png"
    image = cv2.imread(str(path))
    assert image is not None
    reading = reader.read(path.read_bytes())
    assert reading.embedding is not None

    reader._detector.setInputSize((image.shape[1], image.shape[0]))
    found = reader._detector.detect(image)[1][0]
    theirs = cv2.FaceRecognizerSF.create(str(REAL_MODELS / models.EMBEDDER.name), "")
    expected = theirs.feature(theirs.alignCrop(image, found)).ravel()
    assert similarity(reading.embedding, expected) > 0.9999

    def problem(changed: face.Image) -> str | None:
        return reader.read(cv2.imencode(".png", changed)[1].tobytes()).problem

    assert problem(np.hstack([image, image])) == "several_faces"
    assert problem(cv2.resize(image, (40, 40))) in {"face_too_small", "no_face"}
