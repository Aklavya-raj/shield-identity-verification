"""Local issuer sign-in. Only the issuer may enrol students or change credentials."""

import hashlib
import hmac
import secrets
from datetime import datetime
from threading import Lock

from sqlalchemy.orm import Session

from backend.config import Settings
from backend.database.models import IssuerAccount
from backend.errors import ApiError
from backend.services.issuer_key import IssuerSigner

MIN_PASSWORD_LENGTH = 12


def _derive(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(
        password.encode(), salt=salt, n=2**15, r=8, p=1, maxmem=64 * 1024 * 1024, dklen=32
    )


def set_password(session: Session, password: str) -> None:
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"Use at least {MIN_PASSWORD_LENGTH} characters")
    salt = secrets.token_bytes(16)
    session.merge(IssuerAccount(id=1, password_salt=salt, password_hash=_derive(password, salt)))


def is_configured(session: Session) -> bool:
    return session.get(IssuerAccount, 1) is not None


def password_matches(session: Session, password: str) -> bool:
    account = session.get(IssuerAccount, 1)
    if account is None:
        raise ApiError(
            503, "issuer_not_configured", "Set an issuer password first. See the README."
        )
    return hmac.compare_digest(_derive(password, account.password_salt), account.password_hash)


class IssuerSessions:
    """Sign-in tokens and unlocked signing keys, kept in memory only.

    Restarting the service signs everyone out.
    """

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._tokens: dict[str, tuple[datetime, IssuerSigner | None]] = {}
        self._failures = 0
        self._locked_until: datetime | None = None
        self._lock = Lock()

    @staticmethod
    def _key(token: str) -> str:
        return hashlib.sha256(token.encode()).hexdigest()

    def begin_attempt(self, now: datetime) -> None:
        """Count the attempt before checking it, so parallel guesses are limited too."""
        with self._lock:
            if self._locked_until is not None:
                if now < self._locked_until:
                    raise ApiError(
                        429, "too_many_attempts", "Too many sign-in attempts. Wait one minute."
                    )
                self._locked_until = None
                self._failures = 0
            self._failures += 1
            if self._failures >= self._settings.login_attempts:
                self._locked_until = now + self._settings.login_lockout

    def create(self, now: datetime, signer: IssuerSigner | None) -> tuple[str, datetime]:
        token = secrets.token_urlsafe(32)
        expires_at = now + self._settings.issuer_session_lifetime
        with self._lock:
            self._failures = 0
            self._locked_until = None
            self._tokens = {k: item for k, item in self._tokens.items() if item[0] > now}
            self._tokens[self._key(token)] = (expires_at, signer)
        return token, expires_at

    def is_valid(self, token: str, now: datetime) -> bool:
        with self._lock:
            # Dropping expired entries also forgets their unlocked signing keys.
            self._tokens = {k: item for k, item in self._tokens.items() if item[0] > now}
            return self._key(token) in self._tokens

    def signer(self, token: str) -> IssuerSigner | None:
        with self._lock:
            item = self._tokens.get(self._key(token))
        return item[1] if item else None

    def end(self, token: str) -> None:
        with self._lock:
            self._tokens.pop(self._key(token), None)
