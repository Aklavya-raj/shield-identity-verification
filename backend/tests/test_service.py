"""Access, errors, health, migrations and demonstration data."""

import sqlite3
from pathlib import Path

import pytest
from alembic.autogenerate import compare_metadata
from alembic.runtime.migration import MigrationContext
from fastapi.testclient import TestClient

from backend.config import Settings
from backend.database.engine import Database
from backend.database.migrate import migrate
from backend.database.models import Base
from backend.main import create_app
from backend.seed import DEMO_STUDENTS, seed
from backend.services import credentials, students
from backend.services.issuer_key import IssuerSigner
from backend.tests.conftest import PASSWORD, Clock, Desk, code


def test_health_reports_ready(client: TestClient) -> None:
    reply = client.get("/health")
    assert reply.status_code == 200
    assert (reply.json()["status"], reply.json()["issuer_configured"]) == ("ok", True)


def test_health_reports_a_register_that_needs_migration(tmp_path: Path) -> None:
    app = create_app(Settings(database_path=tmp_path / "empty.db"))
    with TestClient(app, base_url="http://127.0.0.1", raise_server_exceptions=False) as client:
        reply = client.get("/health")
        assert (reply.status_code, reply.json()["database"]) == (503, "needs_migration")
        broken = client.get(f"/credentials/crd_{'0' * 32}/status")
        assert (broken.status_code, code(broken)) == (503, "database_unavailable")


ISSUER_ONLY = [
    ("POST", "/students"),
    ("GET", "/students"),
    ("GET", f"/students/stu_{'0' * 32}"),
    ("PUT", f"/students/stu_{'0' * 32}/reference"),
    ("POST", f"/students/stu_{'0' * 32}/keys"),
    ("GET", f"/students/stu_{'0' * 32}/keys"),
    ("POST", f"/students/stu_{'0' * 32}/credentials"),
    ("GET", f"/students/stu_{'0' * 32}/credentials"),
    ("POST", f"/credentials/crd_{'0' * 32}/revocation"),
    ("GET", f"/credentials/crd_{'0' * 32}/document"),
    ("GET", "/audit-events"),
    ("GET", "/audit-events/check"),
    ("DELETE", "/issuer/session"),
]


@pytest.mark.parametrize(("method", "path"), ISSUER_ONLY)
def test_issuer_actions_need_sign_in(client: TestClient, method: str, path: str) -> None:
    for headers in ({}, {"Authorization": "Bearer made-up"}):
        reply = client.request(method, path, headers=headers)
        assert (reply.status_code, code(reply)) == (401, "issuer_sign_in_required")


def test_sign_in_ends_on_sign_out_and_after_thirty_minutes(desk: Desk) -> None:
    desk.clock.advance(minutes=29)
    assert desk.client.get("/students", headers=desk.headers).status_code == 200
    desk.clock.advance(minutes=1)
    assert desk.client.get("/students", headers=desk.headers).status_code == 401
    token = desk.client.post("/issuer/session", json={"password": PASSWORD}).json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert desk.client.delete("/issuer/session", headers=headers).status_code == 204
    assert desk.client.get("/students", headers=headers).status_code == 401


def test_wrong_passwords_are_refused_logged_and_limited(client: TestClient, clock: Clock) -> None:
    for _ in range(5):
        reply = client.post("/issuer/session", json={"password": "wrong-guess-value"})
        assert (reply.status_code, code(reply)) == (401, "wrong_password")
        assert "wrong-guess-value" not in reply.text
    blocked = client.post("/issuer/session", json={"password": PASSWORD})
    assert (blocked.status_code, code(blocked)) == (429, "too_many_attempts")
    clock.advance(minutes=1)
    accepted = client.post("/issuer/session", json={"password": PASSWORD})
    assert accepted.status_code == 201
    headers = {"Authorization": f"Bearer {accepted.json()['token']}"}
    events = client.get("/audit-events", headers=headers).json()
    assert [e["result"] for e in events] == ["success"] + ["rejected"] * 5


def test_only_the_local_frontend_may_call(client: TestClient) -> None:
    allowed = client.get("/health", headers={"Origin": "http://localhost:3000"})
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:3000"
    refused = client.post(
        "/verification-sessions",
        json={"verifier_id": "records-desk-1"},
        headers={"Origin": "https://example.com"},
    )
    assert (refused.status_code, code(refused)) == (403, "origin_not_allowed")
    assert "access-control-allow-origin" not in refused.headers
    assert client.get("/health", headers={"Host": "example.com"}).status_code == 400


def test_preflight_allows_the_frontend(client: TestClient) -> None:
    reply = client.options(
        "/students",
        headers={
            "Origin": "http://127.0.0.1:3000",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization,content-type",
        },
    )
    assert reply.status_code == 200


def test_errors_share_one_shape(client: TestClient) -> None:
    replies = [
        client.get("/nothing-here"),
        client.delete("/health"),
        client.post("/verification-sessions", content="{broken", headers={"Content-Type": "application/json"}),
        client.post("/verification-sessions", json={"verifier_id": "x" * 600_000}),
    ]
    assert [r.status_code for r in replies] == [404, 405, 422, 413]
    for reply in replies:
        assert set(reply.json()["error"]) == {"code", "message", "fields"}


def test_migration_matches_the_models(settings: Settings) -> None:
    database = Database(settings.database_path)
    with database.engine.connect() as connection:
        context = MigrationContext.configure(connection)
        assert compare_metadata(context, Base.metadata) == []
    database.engine.dispose()


def test_demonstration_records_cover_each_state_and_load_once(
    settings: Settings, clock: Clock, signer: IssuerSigner
) -> None:
    database = Database(settings.database_path)
    with database.writing() as session:
        assert seed(session, clock.now, signer) == len(DEMO_STUDENTS)
        assert seed(session, clock.now, signer) == 0
    with database.reading() as session:
        states = [
            credentials.state_of(credentials.list_for_student(session, s.id)[0], clock.now)
            for s in students.search(session, None, 50, 0)
        ]
    database.engine.dispose()
    assert states == ["active", "active", "expired", "revoked"]


def test_database_stores_no_password_text(settings: Settings) -> None:
    connection = sqlite3.connect(settings.database_path)
    dump = "\n".join(connection.iterdump())
    connection.close()
    assert PASSWORD not in dump


def test_upgrading_a_phase_2_register_keeps_its_records_and_rules(tmp_path: Path) -> None:
    path = tmp_path / "old.db"
    migrate(path, "0001")

    def contents() -> tuple[list[tuple[str, int]], list[tuple[str]]]:
        connection = sqlite3.connect(path)
        credentials = connection.execute("SELECT id, version FROM credentials").fetchall()
        triggers = connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'trigger' ORDER BY name"
        ).fetchall()
        connection.close()
        return credentials, triggers

    connection = sqlite3.connect(path)
    connection.execute("INSERT INTO students VALUES ('stu_1', 'DEMO-0001', 'A', '2027', '2027')")
    connection.execute(
        "INSERT INTO holder_keys VALUES ('key_1', 'stu_1', 'ML-DSA-65', zeroblob(1952), 'f', '2027')"
    )
    connection.execute(
        "INSERT INTO credentials VALUES ('crd_1', 'stu_1', 'key_1', 1, '2027', '2028', NULL, NULL)"
    )
    connection.commit()
    connection.close()
    before = contents()
    migrate(path)
    assert contents() == before
    assert before[0] == [("crd_1", 1)] and len(before[1]) == 5
