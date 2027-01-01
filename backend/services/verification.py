"""Verification sessions, one-time challenges, holder proofs and decisions.

This module collects the evidence. Only the policy turns it into a result.
"""

import secrets
from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Literal

from cryptography.hazmat.primitives.asymmetric.mldsa import MLDSA65PublicKey
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from backend.database.models import (
    Challenge,
    Credential,
    Decision,
    HolderKey,
    VerificationSession,
)
from backend.advice import ranking
from backend.errors import ApiError, not_found
from backend.policy.engine import OPTIONAL, CheckedPolicy
from backend.policy.language import Outcome
from backend.policy.machine import Decided
from backend.services import audit, credential_checks, holder_proof
from backend.services.credential_format import SignedDocument
from backend.services.face_templates import FaceResult
from backend.services.holder_proof import HolderProof
from backend.services.identifiers import new_id

# Any other face result means that there was nothing to compare.
FACE_OUTCOMES: dict[FaceResult, Outcome] = {"match": "passed", "different": "failed"}
CARD_OUTCOMES: dict[str, Outcome] = {"matches": "passed", "differs": "failed"}
NOT_BUILT = "This prototype cannot send codes."

SessionState = Literal["open", "decided", "expired"]
ChallengeRejection = Literal["challenge_expired", "challenge_already_used"]
CheckOutcome = Literal["passed", "failed", "missing", "not_reached"]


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


def _use_challenge(
    session: Session, now: datetime, challenge: Challenge
) -> ChallengeRejection | None:
    """Use a challenge once, or say why not."""
    if challenge.consumed_at is not None:
        return "challenge_already_used"
    # The conditions are in the statement itself, so only one of several
    # simultaneous replies can succeed.
    used = session.execute(
        update(Challenge)
        .where(
            Challenge.id == challenge.id,
            Challenge.consumed_at.is_(None),
            Challenge.expires_at > now,
        )
        .values(consumed_at=now)
    )
    return None if used.rowcount == 1 else "challenge_expired"


def decide(
    session: Session,
    now: datetime,
    session_id: str,
    trusted: MLDSA65PublicKey,
    policy: CheckedPolicy,
    document: SignedDocument,
    proof: HolderProof | None,
    compare_face: Callable[[str], FaceResult],
    staff_card: str | None = None,
) -> Decision | ChallengeRejection:
    """Check what was presented and record the one final decision for the session.

    A reply to a used or expired challenge is refused without a decision. It is
    returned rather than raised so that the caller still commits the audit entry.
    Any other reply uses up its challenge, whether or not the proof is good.
    """
    challenge: Challenge | None = None
    if proof is not None:
        challenge = session.get(Challenge, proof.challenge_id)
        if challenge is None or challenge.session_id != session_id:
            raise not_found("challenge")
        rejection = _use_challenge(session, now, challenge)
        if rejection is not None:
            audit.record(
                session, now, "challenge_refused", "rejected", rejection, subject_id=challenge.id
            )
            return rejection
    item = _require_open(session, session_id, now)
    if challenge is not None:
        audit.record(session, now, "challenge_consumed", subject_id=challenge.id)

    checked = credential_checks.check(session, now, trusted, document)
    checks: dict[str, CheckOutcome] = dict.fromkeys(credential_checks.CHECKS, "not_reached")
    checks.update(dict.fromkeys(checked.passed, "passed"))
    checks.update(dict.fromkeys(("holder_proof", *OPTIONAL), "not_reached"))

    failure: str | None = None
    face_result: FaceResult | None = None
    if not checked.valid or checked.credential_id is None:
        if len(checked.passed) < len(credential_checks.CHECKS):
            checks[credential_checks.CHECKS[len(checked.passed)]] = "failed"
        failure = checked.reason
    elif proof is None or challenge is None:
        checks["holder_proof"] = "missing"
    else:
        record = session.get_one(Credential, checked.credential_id)
        text = holder_proof.message(item, challenge, record.id, document.payload)
        key = session.get_one(HolderKey, record.key_id).public_key
        if holder_proof.is_valid(key, proof.signature, text):
            checks["holder_proof"] = "passed"
            # Only now, so that nobody can test faces with a copied credential.
            face_result = compare_face(record.student_id)
            checks.update(dict.fromkeys(OPTIONAL, "missing"))
            checks["face_match"] = FACE_OUTCOMES.get(face_result, "missing")
            if staff_card is not None:
                checks["staff_card_check"] = CARD_OUTCOMES[staff_card]
        else:
            checks["holder_proof"] = "failed"
            failure = "holder_proof_invalid"

    evidence: dict[str, Outcome] = {
        name: "missing" if outcome == "not_reached" else outcome
        for name, outcome in checks.items()
    }
    decided = policy.machine.run(evidence)
    # Name the check that failed, if one did. Otherwise name the rule that decided.
    reason = failure or decided.rule

    decision = Decision(
        id=new_id("dec"),
        session_id=item.id,
        credential_id=checked.credential_id,
        result=decided.result,
        reason=reason,
        policy_version=policy.version,
        checks=checks,
        face_result=face_result,
        decided_at=now,
    )
    session.add(decision)
    session.flush()
    audit.record(
        session, now, f"decision_{decided.result.lower()}", reason=reason, subject_id=decision.id
    )
    return decision


def advise(
    session: Session,
    now: datetime,
    session_id: str,
    trusted: MLDSA65PublicKey,
    policy: CheckedPolicy,
    estimates: ranking.Estimates | None,
    document: SignedDocument,
    strategy: ranking.Strategy,
    visit: ranking.Visit,
    photo_taken: bool,
    staff_card: str | None,
    faces_available: bool,
) -> tuple[ranking.Advice, Decided]:
    """Suggest an optional check while the holder's reply is awaited. Decides nothing.

    Also returns what the policy says about the evidence so far.
    """
    item = _require_open(session, session_id, now)
    checked = credential_checks.check(session, now, trusted, document)
    evidence: dict[str, Outcome] = dict.fromkeys(checked.passed, "passed")
    if not checked.valid and len(checked.passed) < len(credential_checks.CHECKS):
        evidence[credential_checks.CHECKS[len(checked.passed)]] = "failed"
    if staff_card is not None:
        evidence["staff_card_check"] = CARD_OUTCOMES[staff_card]

    unavailable = {"registered_phone_code": NOT_BUILT}
    if not faces_available:
        unavailable["face_match"] = "The face models are not installed."
    advice = ranking.advise(
        policy,
        evidence,
        visit,
        estimates,
        strategy,
        pending=("holder_proof",),
        # Its result is known only after the holder's proof.
        tried=("face_match",) if photo_taken else (),
        unavailable=unavailable,
    )
    audit.record(
        session, now, "check_advised", reason=advice.recommended or "no_check", subject_id=item.id
    )
    return advice, policy.machine.run(evidence)
