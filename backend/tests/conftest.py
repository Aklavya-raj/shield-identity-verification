import base64
import hashlib
import shutil
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from backend.config import Settings
from backend.database.engine import Database
from backend.database.migrate import migrate
from backend.main import create_app
from backend.routes.dependencies import current_time
from backend.services import issuer_auth, issuer_key

PASSWORD = "correct horse battery"


class Clock:
    def __init__(self) -> None:
        self.now = datetime(2027, 1, 4, 9, 0, tzinfo=UTC)

    def advance(self, **parts: float) -> None:
        self.now += timedelta(**parts)


@pytest.fixture(scope="session")
def prepared_database(tmp_path_factory: pytest.TempPathFactory) -> Path:
    path = tmp_path_factory.mktemp("template") / "register.db"
    settings = Settings(database_path=path)
    signer = issuer_key.create()
    issuer_key.save(settings.issuer_key_path, signer, PASSWORD)
    issuer_key.install_trusted_key(settings.trusted_issuer_path, signer.key.public_key())
    migrate(path)
    database = Database(path)
    with database.writing() as session:
        issuer_auth.set_password(session, PASSWORD)
    database.engine.dispose()
    return path


@pytest.fixture
def settings(prepared_database: Path, tmp_path: Path) -> Settings:
    shutil.copytree(prepared_database.parent, tmp_path, dirs_exist_ok=True)
    return Settings(database_path=tmp_path / "register.db")


@pytest.fixture
def signer(settings: Settings) -> issuer_key.IssuerSigner:
    unlocked = issuer_key.unlock(settings.issuer_key_path, PASSWORD)
    assert unlocked is not None
    return unlocked


@pytest.fixture
def clock() -> Clock:
    return Clock()


@contextmanager
def running_service(settings: Settings, clock: Clock) -> Iterator[TestClient]:
    """Start the service on a register file. Leaving the block stops it."""
    app = create_app(settings)
    app.dependency_overrides[current_time] = lambda: clock.now
    with TestClient(app, base_url="http://127.0.0.1:8000", raise_server_exceptions=False) as c:
        yield c


@pytest.fixture
def client(settings: Settings, clock: Clock) -> Iterator[TestClient]:
    with running_service(settings, clock) as c:
        yield c


def sign_in(client: TestClient) -> dict[str, str]:
    reply = client.post("/issuer/session", json={"password": PASSWORD})
    assert reply.status_code == 201
    return {"Authorization": f"Bearer {reply.json()['token']}"}


@pytest.fixture
def issuer(client: TestClient) -> dict[str, str]:
    return sign_in(client)


def public_key(label: str) -> str:
    return base64.b64encode(hashlib.shake_256(label.encode()).digest(1952)).decode()


class Desk:
    """Shortcuts for the steps most tests need."""

    def __init__(self, client: TestClient, headers: dict[str, str], clock: Clock) -> None:
        self.client, self.headers, self.clock = client, headers, clock

    def student(self, reference: str = "DEMO-T001") -> dict[str, Any]:
        reply = self.client.post(
            "/students",
            json={"reference": reference, "display_name": "Test Person"},
            headers=self.headers,
        )
        assert reply.status_code == 201, reply.text
        return reply.json()

    def key(self, student_id: str, label: str = "one") -> dict[str, Any]:
        reply = self.client.post(
            f"/students/{student_id}/keys",
            json={"algorithm": "ML-DSA-65", "public_key": public_key(label)},
            headers=self.headers,
        )
        assert reply.status_code == 201, reply.text
        return reply.json()

    def issue(self, student_id: str, key_id: str, **lifetime: float) -> Any:
        expires_at = self.clock.now + timedelta(**(lifetime or {"days": 30}))
        return self.client.post(
            f"/students/{student_id}/credentials",
            json={"key_id": key_id, "expires_at": expires_at.isoformat()},
            headers=self.headers,
        )

    def credential(self, **lifetime: float) -> dict[str, Any]:
        student = self.student()
        reply = self.issue(student["id"], self.key(student["id"])["id"], **lifetime)
        assert reply.status_code == 201, reply.text
        return reply.json()

    def revoke(self, credential_id: str, reason: str = "key_compromised") -> Any:
        return self.client.post(
            f"/credentials/{credential_id}/revocation",
            json={"reason": reason},
            headers=self.headers,
        )

    def state(self, credential_id: str) -> str:
        reply = self.client.get(f"/credentials/{credential_id}/status")
        assert reply.status_code == 200
        return reply.json()["state"]

    def document(self, credential_id: str) -> dict[str, str]:
        reply = self.client.get(f"/credentials/{credential_id}/document", headers=self.headers)
        assert reply.status_code == 200, reply.text
        return reply.json()

    def check(self, document: dict[str, str]) -> dict[str, Any]:
        reply = self.client.post("/credentials/check", json=document)
        assert reply.status_code == 200, reply.text
        return reply.json()

    def session(self) -> str:
        reply = self.client.post("/verification-sessions", json={"verifier_id": "records-desk-1"})
        assert reply.status_code == 201
        return reply.json()["id"]

    def challenge(self, session_id: str) -> dict[str, Any]:
        reply = self.client.post(f"/verification-sessions/{session_id}/challenges")
        assert reply.status_code == 201
        return reply.json()

    def consume(self, challenge: dict[str, Any], nonce: str | None = None) -> Any:
        return self.client.post(
            f"/verification-sessions/{challenge['session_id']}"
            f"/challenges/{challenge['id']}/consumption",
            json={"nonce": nonce or challenge["nonce"]},
        )

    def decide(self, session_id: str, document: dict[str, str]) -> Any:
        return self.client.post(
            f"/verification-sessions/{session_id}/decision",
            json={"credential": document},
        )

    def audit(self) -> list[dict[str, Any]]:
        return self.client.get("/audit-events?limit=200", headers=self.headers).json()


@pytest.fixture
def desk(client: TestClient, issuer: dict[str, str], clock: Clock) -> Desk:
    return Desk(client, issuer, clock)


def code(reply: Any) -> str:
    return reply.json()["error"]["code"]
