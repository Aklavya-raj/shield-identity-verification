from datetime import datetime

from fastapi import APIRouter
from sqlalchemy.orm import Session

from backend.database.models import Decision, VerificationSession
from backend.errors import ApiError
from backend.routes.dependencies import Config, Faces, Now, Policy, Register
from backend.schemas.common import SessionId
from backend.schemas.register import photo_bytes
from backend.schemas.verification import (
    ChallengeOut,
    DecisionCreate,
    DecisionOut,
    SessionCreate,
    SessionOut,
)
from backend.services import face_templates, issuer_key, verification

router = APIRouter(prefix="/verification-sessions", tags=["verification"])

REJECTIONS: dict[verification.ChallengeRejection, str] = {
    "challenge_expired": "This request has expired. Ask the holder again.",
    "challenge_already_used": "This reply was already used. A repeated reply is refused.",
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
        item = verification.get_session(session, session_id)
        return ChallengeOut(
            id=challenge.id,
            session_id=item.id,
            nonce=challenge.nonce,
            verifier_id=item.verifier_id,
            purpose=item.purpose,
            expires_at=challenge.expires_at,
        )


@router.post("/{session_id}/decision", status_code=201)
def decide(
    session_id: SessionId,
    body: DecisionCreate,
    database: Register,
    config: Config,
    policy: Policy,
    faces: Faces,
    now: Now,
) -> DecisionOut:
    trusted = issuer_key.trusted_key(config.trusted_issuer_path)
    # Read before the transaction, so that a slow picture does not hold up the register.
    reading = faces.read(photo_bytes(body.face_photo)) if body.face_photo else None
    face_key = face_templates.load_key(config.face_key_path)
    with database.writing() as session:
        outcome = verification.decide(
            session,
            now,
            session_id,
            trusted,
            policy,
            body.credential.document(),
            body.holder_proof.proof() if body.holder_proof else None,
            lambda student_id: face_templates.compare(session, face_key, student_id, reading),
        )
        if isinstance(outcome, Decision):
            return DecisionOut.model_validate(outcome)
    raise ApiError(409, outcome, REJECTIONS[outcome])
