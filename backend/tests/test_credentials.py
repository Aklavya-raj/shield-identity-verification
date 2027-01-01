import sqlite3
from datetime import timedelta

import pytest

from backend.config import Settings
from backend.tests.conftest import Desk, code


def test_revocation_appears_in_the_next_query(desk: Desk) -> None:
    credential = desk.credential()
    assert desk.state(credential["id"]) == "active"
    revoked = desk.revoke(credential["id"])
    assert revoked.json()["revocation_reason"] == "key_compromised"
    assert desk.state(credential["id"]) == "revoked"


def test_revocation_is_permanent(desk: Desk, settings: Settings) -> None:
    credential = desk.credential()
    desk.revoke(credential["id"])
    again = desk.revoke(credential["id"])
    assert (again.status_code, code(again)) == (409, "already_revoked")

    connection = sqlite3.connect(settings.database_path)
    with pytest.raises(sqlite3.IntegrityError, match="cannot be changed"):
        connection.execute("UPDATE credentials SET revoked_at = NULL, revocation_reason = NULL")
    connection.close()


def test_credential_expires_at_the_exact_moment(desk: Desk) -> None:
    credential = desk.credential(hours=1)
    desk.clock.advance(minutes=59, seconds=59)
    assert desk.state(credential["id"]) == "active"
    desk.clock.advance(seconds=1)
    assert desk.state(credential["id"]) == "expired"


def test_revoked_takes_priority_over_expired(desk: Desk) -> None:
    credential = desk.credential(minutes=5)
    desk.revoke(credential["id"])
    desk.clock.advance(minutes=10)
    assert desk.state(credential["id"]) == "revoked"


@pytest.mark.parametrize("days", [-1, 0, 365 * 6])
def test_refuses_an_expiry_that_is_past_or_too_far(desk: Desk, days: int) -> None:
    student = desk.student()
    reply = desk.issue(student["id"], desk.key(student["id"])["id"], days=days)
    assert (reply.status_code, code(reply)) == (422, "invalid_expiry")


def test_refuses_an_expiry_without_a_time_zone(desk: Desk) -> None:
    student = desk.student()
    naive = (desk.clock.now + timedelta(days=1)).replace(tzinfo=None).isoformat()
    reply = desk.client.post(
        f"/students/{student['id']}/credentials",
        json={"key_id": desk.key(student["id"])["id"], "expires_at": naive},
        headers=desk.headers,
    )
    assert (reply.status_code, code(reply)) == (422, "invalid_request")


def test_one_active_credential_at_a_time(desk: Desk) -> None:
    first = desk.credential()
    second = desk.issue(first["student_id"], first["key_id"])
    assert (second.status_code, code(second)) == (409, "active_credential_exists")
    desk.revoke(first["id"], "replaced")
    replacement = desk.issue(first["student_id"], first["key_id"]).json()
    assert (first["version"], replacement["version"]) == (1, 2)
    listed = desk.client.get(
        f"/students/{first['student_id']}/credentials", headers=desk.headers
    ).json()
    assert [(c["version"], c["state"]) for c in listed] == [(2, "active"), (1, "revoked")]


def test_a_compromised_key_gets_no_new_credential(desk: Desk) -> None:
    first = desk.credential()
    desk.revoke(first["id"], "key_compromised")
    again = desk.issue(first["student_id"], first["key_id"])
    assert (again.status_code, code(again)) == (409, "key_compromised")
    other = desk.key(first["student_id"], "two")
    replacement = desk.issue(first["student_id"], other["id"])
    assert replacement.status_code == 201
    # Nor later, when another credential has come in between.
    desk.revoke(replacement.json()["id"], "replaced")
    assert code(desk.issue(first["student_id"], first["key_id"])) == "key_compromised"
    assert desk.issue(first["student_id"], other["id"]).status_code == 201


def test_refuses_another_students_key(desk: Desk) -> None:
    first, second = desk.student("DEMO-T001"), desk.student("DEMO-T002")
    reply = desk.issue(second["id"], desk.key(first["id"])["id"])
    assert (reply.status_code, code(reply)) == (404, "public_key_not_found")


def test_status_reveals_no_student_details(desk: Desk) -> None:
    credential = desk.credential()
    reply = desk.client.get(f"/credentials/{credential['id']}/status")
    assert set(reply.json()) == {"id", "state", "checked_at"}
    assert reply.headers["cache-control"] == "no-store"


def test_unknown_credential_is_reported(desk: Desk) -> None:
    reply = desk.client.get(f"/credentials/crd_{'0' * 32}/status")
    assert (reply.status_code, code(reply)) == (404, "credential_not_found")
    assert desk.client.get("/credentials/DEMO-T001/status").status_code == 422
