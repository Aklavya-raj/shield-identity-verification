import sqlite3

import pytest

from backend.config import Settings
from backend.database.engine import Database
from backend.services import audit
from backend.tests.conftest import Clock, Desk


def test_log_holds_codes_and_random_identifiers_only(desk: Desk) -> None:
    credential = desk.credential()
    desk.revoke(credential["id"])
    events = desk.audit()
    assert [e["action"] for e in reversed(events)] == [
        "issuer_sign_in",
        "student_registered",
        "public_key_registered",
        "credential_issued",
        "credential_revoked",
    ]
    assert "Test Person" not in str(events) and "DEMO-T001" not in str(events)


@pytest.mark.parametrize(
    "values",
    [
        {"action": "photo_captured", "reason": "data:image/jpeg;base64,/9j/4AAQ"},
        {"action": "Asha Example"},
        {"action": "student_registered", "subject_id": "999941057058"},
    ],
)
def test_log_refuses_images_names_and_numbers(
    settings: Settings, clock: Clock, values: dict[str, str]
) -> None:
    database = Database(settings.database_path)
    with pytest.raises(ValueError), database.writing() as session:
        audit.record(session, clock.now, **values)
    database.engine.dispose()


def test_log_cannot_be_edited_through_sqlite(desk: Desk, settings: Settings) -> None:
    connection = sqlite3.connect(settings.database_path)
    for statement in ("UPDATE audit_events SET action = 'x'", "DELETE FROM audit_events"):
        with pytest.raises(sqlite3.IntegrityError, match="audit events cannot be"):
            connection.execute(statement)
    connection.close()


@pytest.mark.parametrize(
    ("change", "first_invalid"),
    [
        ("UPDATE audit_events SET reason = 'edited' WHERE sequence = 2", 2),
        ("DELETE FROM audit_events WHERE sequence = 2", 3),
    ],
)
def test_check_detects_changes_made_after_removing_the_guard(
    desk: Desk, settings: Settings, change: str, first_invalid: int
) -> None:
    desk.credential()
    url = "/audit-events/check"
    assert desk.client.get(url, headers=desk.headers).json() == {
        "valid": True,
        "events": 4,
        "first_invalid_sequence": None,
    }
    connection = sqlite3.connect(settings.database_path)
    connection.execute("DROP TRIGGER audit_events_no_update")
    connection.execute("DROP TRIGGER audit_events_no_delete")
    connection.execute(change)
    connection.commit()
    connection.close()
    result = desk.client.get(url, headers=desk.headers).json()
    assert (result["valid"], result["first_invalid_sequence"]) == (False, first_invalid)
