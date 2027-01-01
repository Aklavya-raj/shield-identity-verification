from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from backend.advice.ranking import Estimates
from backend.biometrics.face import FaceReader
from backend.config import Settings
from backend.database.engine import Database
from backend.errors import ApiError
from backend.policy.engine import CheckedPolicy
from backend.services.issuer_auth import IssuerSessions
from backend.services.issuer_key import IssuerSigner

bearer = HTTPBearer(auto_error=False)


def current_time() -> datetime:
    return datetime.now(UTC)


def get_database(request: Request) -> Database:
    return request.app.state.database


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_policy(request: Request) -> CheckedPolicy:
    return request.app.state.policy


def get_face_reader(request: Request) -> FaceReader:
    return request.app.state.face_reader


def get_estimates(request: Request) -> Estimates | None:
    return request.app.state.estimates


def get_issuer_sessions(request: Request) -> IssuerSessions:
    return request.app.state.issuer_sessions


Now = Annotated[datetime, Depends(current_time)]
Register = Annotated[Database, Depends(get_database)]
Config = Annotated[Settings, Depends(get_settings)]
Policy = Annotated[CheckedPolicy, Depends(get_policy)]
Advisor = Annotated[Estimates | None, Depends(get_estimates)]
Faces = Annotated[FaceReader, Depends(get_face_reader)]
Sessions = Annotated[IssuerSessions, Depends(get_issuer_sessions)]


def require_issuer(
    now: Now,
    sessions: Sessions,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> str:
    if credentials is None or not sessions.is_valid(credentials.credentials, now):
        raise ApiError(401, "issuer_sign_in_required", "Sign in as the issuer to do this.")
    return credentials.credentials


IssuerAccess = Annotated[str, Depends(require_issuer)]


def require_signer(token: IssuerAccess, sessions: Sessions) -> IssuerSigner:
    signer = sessions.signer(token)
    if signer is None:
        raise ApiError(
            503, "issuer_key_missing", "There is no signing key for this password. See the README."
        )
    return signer


Signer = Annotated[IssuerSigner, Depends(require_signer)]
