"""Verification sessions, one-time challenges and decisions.

This phase checks only the register. Issuer and holder signatures are not
verified yet, so `decide` can return DENY or REVIEW but never GRANT.
"""

import hmac
import secrets
from datetime import datetime, timedelta
from typing import Literal

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from backend.database.models import Challenge, Credential, Decision, VerificationSession
from backend.errors import ApiError, not_found
from backend.services import audit
from backend.services.credentials import state_of
from backend.services.identifiers import new_id

POLICY_VERSION = "register-checks-1"

SessionState = Literal["open", "decided", "expired"]
ChallengeRejection = Literal[
    "challenge_expired", "challenge_already_used", "challenge_mismatch"
]


def start_session(
    session: Session, now: datetime, lifetime: timedelta, verifier_id: str, purpose: str
) -> VerificationSession:
    item = VerificationSession(
        id=new_id("ses"),
        verifier_id=verifier_id,
        purpose=purpose,
        created_at=now,
        expires_at=now + lifetime,
    )
    session.add(item)
    session.flush()
    audit.record(session, now, "verification_started", subject_id=item.id)
    return item


def get_session(session: Session, session_id: str) -> VerificationSession:
    item = session.get(VerificationSession, session_id)
    if item is None:
        raise not_found("verification_session")
    return item


def decision_for(session: Session, session_id: str) -> Decision | None:
    return session.scalar(select(Decision).where(Decision.session_id == session_id))


def session_state(session: Session, item: VerificationSession, now: datetime) -> SessionState:
    if decision_for(session, item.id) is not None:
        return "decided"
    return "expired" if now >= item.expires_at else "open"


def _require_open(session: Session, session_id: str, now: datetime) -> VerificationSession:
    item = get_session(session, session_id)
    state = session_state(session, item, now)
    if state == "decided":
        raise ApiError(409, "session_decided", "This session already has a decision.")
    if state == "expired":
        raise ApiError(409, "session_expired", "This session has expired. Start a new one.")
    return item


def issue_challenge(
    session: Session, now: datetime, lifetime: timedelta, session_id: str
) -> Challenge:
    """Create a fresh challenge. Any earlier unused one for the session stops working."""
    item = _require_open(session, session_id, now)
    session.execute(
        update(Challenge)
        .where(
            Challenge.session_id == item.id,
            Challenge.consumed_at.is_(None),
            Challenge.expires_at > now,
        )
        .values(expires_at=now)
    )
    challenge = Challenge(
        id=new_id("chl"),
        session_id=item.id,
        nonce=secrets.token_urlsafe(32),
        created_at=now,
        expires_at=min(now + lifetime, item.expires_at),
    )
    session.add(challenge)
    session.flush()
    audit.record(session, now, "challenge_issued", subject_id=challenge.id)
    return challenge


def consume_challenge(
    session: Session, now: datetime, session_id: str, challenge_id: str, nonce: str
) -> ChallengeRejection | None:
    """Use a challenge once. Returns the reason if it was refused.

    A refusal is returned rather than raised so that the caller's transaction
    still commits the audit entry.
    """
    _require_open(session, session_id, now)
    challenge = session.get(Challenge, challenge_id)
    if challenge is None or challenge.session_id != session_id:
        raise not_found("challenge")

    rejection: ChallengeRejection | None = None
    if not hmac.compare_digest(challenge.nonce.encode(), nonce.encode()):
        rejection = "challenge_mismatch"
    elif challenge.consumed_at is not None:
        rejection = "challenge_already_used"
    elif now >= challenge.expires_at:
        rejection = "challenge_expired"
    else:
        # The conditions are repeated in the statement itself, so only one of
        # several simultaneous requests can succeed.
        used = session.execute(
            update(Challenge)
            .where(
                Challenge.id == challenge_id,
                Challenge.consumed_at.is_(None),
                Challenge.expires_at > now,
            )
            .values(consumed_at=now)
        )
        if used.rowcount != 1:
            rejection = "challenge_already_used"

    audit.record(
        session,
        now,
        "challenge_consumed" if rejection is None else "challenge_refused",
        result="success" if rejection is None else "rejected",
        reason=rejection,
        subject_id=challenge_id,
    )
    return rejection


def decide(session: Session, now: datetime, session_id: str, credential_id: str) -> Decision:
    """Record the one final decision for a session.

    The caller supplies only which credential was presented, never a result.
    """
    item = _require_open(session, session_id, now)
    credential = session.get(Credential, credential_id)

    result: Literal["DENY", "REVIEW"] = "DENY"
    if credential is None:
        reason = "credential_unknown"
    else:
        state = state_of(credential, now)
        if state == "active":
            result, reason = "REVIEW", "signature_checks_not_available"
        else:
            reason = f"credential_{state}"

    decision = Decision(
        id=new_id("dec"),
        session_id=item.id,
        credential_id=credential.id if credential else None,
        result=result,
        reason=reason,
        policy_version=POLICY_VERSION,
        decided_at=now,
    )
    session.add(decision)
    session.flush()
    audit.record(
        session, now, f"decision_{result.lower()}", reason=reason, subject_id=decision.id
    )
    return decision
