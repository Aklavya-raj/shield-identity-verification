import base64
import re

import pytest

from backend.tests.conftest import Desk, code, public_key


def test_registers_a_student_with_a_random_identifier(desk: Desk) -> None:
    first, second = desk.student("DEMO-T001"), desk.student("DEMO-T002")
    assert re.fullmatch(r"stu_[0-9a-f]{32}", first["id"])
    assert first["id"] != second["id"]
    found = desk.client.get(f"/students/{first['id']}", headers=desk.headers)
    assert found.json() == first


def test_refuses_a_duplicate_reference(desk: Desk) -> None:
    desk.student()
    again = desk.client.post(
        "/students",
        json={"reference": "DEMO-T001", "display_name": "Someone Else"},
        headers=desk.headers,
    )
    assert (again.status_code, code(again)) == (409, "duplicate_reference")
    assert len(desk.client.get("/students", headers=desk.headers).json()) == 1


def test_finds_and_corrects_a_reference_without_changing_the_identifier(desk: Desk) -> None:
    student, other = desk.student("DEMO-OLD1"), desk.student("DEMO-T002")
    url = f"/students/{student['id']}/reference"
    changed = desk.client.put(url, json={"reference": "DEMO-NEW1"}, headers=desk.headers)
    assert changed.json()["id"] == student["id"]

    def search(reference: str) -> list[str]:
        reply = desk.client.get(f"/students?reference={reference}", headers=desk.headers)
        return [item["id"] for item in reply.json()]

    assert search("DEMO-NEW1") == [student["id"]]
    assert search("DEMO-OLD1") == []
    clash = desk.client.put(url, json={"reference": other["reference"]}, headers=desk.headers)
    assert code(clash) == "duplicate_reference"


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"reference": "DEMO-T001"},
        {"reference": "2023CSE0042", "display_name": "Real Format"},
        {"reference": "999941057058", "display_name": "Twelve Digits"},
        {"reference": "DEMO-T001", "display_name": ""},
        {"reference": "DEMO-T001", "display_name": "9999 4105 7058"},
        {"reference": "DEMO-T001", "display_name": "Test Person", "aadhaar": "999941057058"},
        {"reference": "DEMO-T001", "display_name": "Test Person", "photo": "data:image/jpeg"},
    ],
)
def test_refuses_invalid_or_real_looking_details(desk: Desk, body: dict[str, str]) -> None:
    reply = desk.client.post("/students", json=body, headers=desk.headers)
    assert (reply.status_code, code(reply)) == (422, "invalid_request")
    assert reply.json()["error"]["fields"]
    assert desk.client.get("/students", headers=desk.headers).json() == []


def test_public_key_is_registered_once_across_all_students(desk: Desk) -> None:
    first, second = desk.student("DEMO-T001"), desk.student("DEMO-T002")
    key = desk.key(first["id"])
    assert len(key["fingerprint"]) == 64
    for student in (first, second):
        again = desk.client.post(
            f"/students/{student['id']}/keys",
            json={"algorithm": "ML-DSA-65", "public_key": public_key("one")},
            headers=desk.headers,
        )
        assert (again.status_code, code(again)) == (409, "duplicate_public_key")
    listed = desk.client.get(f"/students/{first['id']}/keys", headers=desk.headers)
    assert listed.json() == [key]


@pytest.mark.parametrize(
    ("algorithm", "key", "hint"),
    [
        ("RSA", public_key("x"), "ML-DSA-65"),
        ("ML-DSA-65", "not base64!", "base64"),
        ("ML-DSA-65", base64.b64encode(b"x" * 1951).decode(), "1952"),
        ("ML-DSA-65", base64.b64encode(b"x" * 4032).decode(), "private key"),
    ],
)
def test_refuses_a_wrong_key_without_repeating_it(
    desk: Desk, algorithm: str, key: str, hint: str
) -> None:
    student = desk.student()
    reply = desk.client.post(
        f"/students/{student['id']}/keys",
        json={"algorithm": algorithm, "public_key": key},
        headers=desk.headers,
    )
    assert reply.status_code == 422
    assert hint in reply.text
    assert key not in reply.text


def test_unknown_student_is_reported(desk: Desk) -> None:
    reply = desk.client.get(f"/students/stu_{'0' * 32}", headers=desk.headers)
    assert (reply.status_code, code(reply)) == (404, "student_not_found")
