"""The demonstrations in docs/DEMO_GUIDE.md, checked from start to finish."""

import sys

import pytest

from backend import manage
from backend.config import Settings
from backend.database.engine import Database
from backend.seed import DEMO_STUDENTS, seed
from backend.services import credentials, students
from backend.services.issuer_key import IssuerSigner
from backend.tests.conftest import Clock, Desk, code, running_service, sign_in


def test_reference_correction_keeps_the_student_and_credential(desk: Desk) -> None:
    student = desk.student("DEMO-TYP0")
    issued = desk.issue(student["id"], desk.key(student["id"])["id"]).json()
    changed = desk.client.put(
        f"/students/{student['id']}/reference",
        json={"reference": "DEMO-TYPO"},
        headers=desk.headers,
    )
    assert changed.status_code == 200

    def look_up(reference: str) -> list[str]:
        reply = desk.client.get(f"/students?reference={reference}", headers=desk.headers)
        return [item["id"] for item in reply.json()]

    assert look_up("DEMO-TYP0") == []
    assert look_up("DEMO-TYPO") == [student["id"]]
    listed = desk.client.get(f"/students/{student['id']}/credentials", headers=desk.headers)
    assert listed.json() == [issued]
    assert desk.state(issued["id"]) == "active"


def test_seeding_again_after_a_reference_correction_adds_nothing(
    settings: Settings, clock: Clock, signer: IssuerSigner
) -> None:
    database = Database(settings.database_path)
    with database.writing() as session:
        seed(session, clock.now, signer)
    with database.writing() as session:
        student = students.search(session, "DEMO-0001", 1, 0)[0]
        students.change_reference(session, clock.now, student.id, "DEMO-0009")
    with database.writing() as session:
        assert seed(session, clock.now, signer) == 0
    with database.reading() as session:
        assert len(students.search(session, None, 50, 0)) == len(DEMO_STUDENTS)
        assert students.search(session, "DEMO-0001", 1, 0) == []
        assert students.search(session, "DEMO-0009", 1, 0)[0].id == student.id
        assert len(credentials.list_for_student(session, student.id)) == 1
    database.engine.dispose()


def test_replacement_and_revocation_survive_a_restart(settings: Settings, clock: Clock) -> None:
    with running_service(settings, clock) as client:
        before = Desk(client, sign_in(client), clock)
        student = before.student()
        key = before.key(student["id"])
        original = before.issue(student["id"], key["id"]).json()
        assert before.revoke(original["id"], "replaced").status_code == 200
        replacement = before.issue(student["id"], key["id"]).json()

    with running_service(settings, clock) as client:
        after = Desk(client, before.headers, clock)
        assert after.state(original["id"]) == "revoked"
        assert after.state(replacement["id"]) == "active"

        # Sign-ins are kept in memory only, so the restart ended this one.
        refused = client.get("/students", headers=before.headers)
        assert code(refused) == "issuer_sign_in_required"
        after.headers = sign_in(client)
        history = client.get(f"/students/{student['id']}/credentials", headers=after.headers)
        assert [(c["version"], c["state"], c["revocation_reason"]) for c in history.json()] == [
            (2, "active", None),
            (1, "revoked", "replaced"),
        ]
        assert client.get("/audit-events/check", headers=after.headers).json()["valid"]


def test_verifier_sees_three_fields_and_outlives_the_issuer_sign_in(desk: Desk) -> None:
    credential = desk.credential()
    url = f"/credentials/{credential['id']}/status"
    issuer_view = desk.client.get(
        f"/students/{credential['student_id']}/credentials", headers=desk.headers
    ).json()[0]
    assert set(desk.client.get(url).json()) == {"id", "state", "checked_at"}
    assert {"student_id", "key_id", "version", "issued_at"} <= set(issuer_view)

    desk.clock.advance(minutes=30)
    refused = desk.client.get("/students", headers=desk.headers)
    assert (refused.status_code, code(refused)) == (401, "issuer_sign_in_required")
    assert desk.client.get(url).json()["state"] == "active"


@pytest.mark.parametrize("minutes", ["0", "31"])
def test_sign_in_can_be_shortened_but_not_lengthened(
    monkeypatch: pytest.MonkeyPatch, minutes: str
) -> None:
    monkeypatch.setattr(sys, "argv", ["manage", "serve", "--sign-in-minutes", minutes])
    with pytest.raises(SystemExit) as stopped:
        manage.main()
    assert stopped.value.code == 2
