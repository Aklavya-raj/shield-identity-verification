from fastapi import APIRouter

from backend.errors import ApiError
from backend.routes.dependencies import Config, IssuerAccess, Now, Register, Sessions
from backend.schemas.register import IssuerLogin, IssuerToken
from backend.services import audit, issuer_auth, issuer_key

router = APIRouter(prefix="/issuer", tags=["issuer"])


@router.post("/session", status_code=201)
def sign_in(
    body: IssuerLogin, database: Register, config: Config, sessions: Sessions, now: Now
) -> IssuerToken:
    sessions.begin_attempt(now)
    password = body.password.get_secret_value()
    with database.reading() as session:
        accepted = issuer_auth.password_matches(session, password)
    with database.writing() as session:
        audit.record(
            session,
            now,
            "issuer_sign_in",
            result="success" if accepted else "rejected",
            reason=None if accepted else "wrong_password",
        )
    if not accepted:
        raise ApiError(401, "wrong_password", "The issuer password is not correct.")
    token, expires_at = sessions.create(now, issuer_key.unlock(config.issuer_key_path, password))
    return IssuerToken(token=token, expires_at=expires_at)


@router.delete("/session", status_code=204)
def sign_out(token: IssuerAccess, sessions: Sessions) -> None:
    sessions.end(token)
