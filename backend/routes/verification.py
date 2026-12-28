from datetime import datetime

from fastapi import APIRouter
from sqlalchemy.orm import Session

from backend.database.models import VerificationSession
from backend.errors import ApiError
from backend.routes.dependencies import Config, Now, Register
from backend.schemas.common import ChallengeId, SessionId
from backend.schemas.verification import (
    ChallengeConsume,
    ChallengeConsumed,
    ChallengeOut,
    DecisionCreate,
    DecisionOut,
    SessionCreate,
    SessionOut,
)
from backend.services import credential_checks, issuer_key, verification

router = APIRouter(prefix="/verification-sessions", tags=["verification"])

REJECTIONS: dict[verification.ChallengeRejection, str] = {
    "challenge_expired": "This challenge has expired. Request a new one.",
    "challenge_already_used": "This challenge was already used.",
    "challenge_mismatch": "The reply does not match this challenge.",
}


def present(session: Session, item: VerificationSession, now: datetime) -> SessionOut:
    decision = verification.decision_for(session, item.id)
    return SessionOut(
        id=item.id,
        verifier_id=item.verifier_id,
        purpose=item.purpose,
        state=verification.session_state(session, item, now),
        created_at=item.created_at,
        expires_at=item.expires_at,
        decision=DecisionOut.model_validate(decision) if decision else None,
    )


@router.post("", status_code=201)
def start_session(
    body: SessionCreate, database: Register, config: Config, now: Now
) -> SessionOut:
    with database.writing() as session:
        item = verification.start_session(
            session, now, config.verification_session_lifetime, body.verifier_id, body.purpose
        )
        return present(session, item, now)


@router.get("/{session_id}")
def get_session(session_id: SessionId, database: Register, now: Now) -> SessionOut:
    with database.reading() as session:
        return present(session, verification.get_session(session, session_id), now)


@router.post("/{session_id}/challenges", status_code=201)
def issue_challenge(
    session_id: SessionId, database: Register, config: Config, now: Now
) -> ChallengeOut:
    with database.writing() as session:
        challenge = verification.issue_challenge(
            session, now, config.challenge_lifetime, session_id
        )
        return ChallengeOut.model_validate(challenge)


@router.post("/{session_id}/challenges/{challenge_id}/consumption")
def consume_challenge(
    session_id: SessionId,
    challenge_id: ChallengeId,
    body: ChallengeConsume,
    database: Register,
    now: Now,
) -> ChallengeConsumed:
    with database.writing() as session:
        rejection = verification.consume_challenge(
            session, now, session_id, challenge_id, body.nonce
        )
    if rejection is not None:
        raise ApiError(409, rejection, REJECTIONS[rejection])
    return ChallengeConsumed(id=challenge_id)


@router.post("/{session_id}/decision", status_code=201)
def decide(
    session_id: SessionId, body: DecisionCreate, database: Register, config: Config, now: Now
) -> DecisionOut:
    trusted = issuer_key.trusted_key(config.trusted_issuer_path)
    with database.writing() as session:
        checked = credential_checks.check(session, now, trusted, body.credential.document())
        decision = verification.decide(session, now, session_id, checked)
        return DecisionOut.model_validate(decision)
