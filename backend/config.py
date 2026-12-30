"""Local settings. The service is only ever meant to run on this computer."""

from dataclasses import dataclass, field
from datetime import timedelta
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
DEFAULT_DATABASE = BACKEND_DIR / ".data" / "shield.db"

HOST = "127.0.0.1"
PORT = 8000


@dataclass(frozen=True)
class Settings:
    database_path: Path = DEFAULT_DATABASE
    policy_path: Path = BACKEND_DIR / "policy" / "records_desk.policy"
    allowed_origins: tuple[str, ...] = ("http://localhost:3000", "http://127.0.0.1:3000")
    allowed_hosts: tuple[str, ...] = ("127.0.0.1", "localhost")
    issuer_session_lifetime: timedelta = timedelta(minutes=30)
    login_attempts: int = 5
    login_lockout: timedelta = timedelta(minutes=1)
    verification_session_lifetime: timedelta = timedelta(minutes=10)
    challenge_lifetime: timedelta = timedelta(seconds=60)
    max_credential_lifetime: timedelta = field(default=timedelta(days=5 * 366))
    max_body_bytes: int = 512 * 1024  # room for one photo

    # Two folders, because the issuer and the verifier are separate roles.
    @property
    def issuer_key_path(self) -> Path:
        return self.database_path.parent / "issuer" / "signing-key.json"

    @property
    def face_key_path(self) -> Path:
        return self.database_path.parent / "verifier" / "face-template.key"

    @property
    def face_models_path(self) -> Path:
        return self.database_path.parent / "models"

    @property
    def trusted_issuer_path(self) -> Path:
        return self.database_path.parent / "verifier" / "trusted-issuer.pem"
