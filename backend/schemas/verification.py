"""Shapes for sessions, challenges, decisions, audit events and health."""

from typing import Literal

from pydantic import AwareDatetime, Field

from backend.advice.ranking import Strategy
from backend.schemas.register import Photo, SignedCredential, signature_bytes
from backend.services.holder_proof import HolderProof
from backend.schemas.common import (
    ChallengeId,
    CredentialId,
    RequestModel,
    ResponseModel,
    SessionId,
)


StaffCard = Literal["matches", "differs"]


class SessionCreate(RequestModel):
    verifier_id: str = Field(pattern=r"^[a-z][a-z0-9-]{2,39}$")
    purpose: Literal["records_desk"] = "records_desk"


class DecisionOut(ResponseModel):
    id: str
    session_id: SessionId
    credential_id: CredentialId | None
    result: Literal["GRANT", "DENY", "REVIEW"]
    reason: str
    policy_version: str
    checks: dict[str, Literal["passed", "failed", "missing", "not_reached"]] | None
    face_result: str | None
    decided_at: AwareDatetime


class SessionOut(ResponseModel):
    id: SessionId
    verifier_id: str
    purpose: str
    state: Literal["open", "decided", "expired"]
    created_at: AwareDatetime
    expires_at: AwareDatetime
    decision: DecisionOut | None


class ChallengeOut(ResponseModel):
    id: ChallengeId
    session_id: SessionId
    nonce: str
    verifier_id: str
    purpose: str
    expires_at: AwareDatetime


class HolderProofIn(RequestModel):
    """The wallet's reply. The text it signed is rebuilt here, not accepted."""

    challenge_id: ChallengeId
    signature: str = Field(max_length=8192, description="Standard base64")

    def proof(self) -> HolderProof:
        return HolderProof(self.challenge_id, signature_bytes(self.signature))


class DecisionCreate(RequestModel):
    """What was presented, never a result."""

    credential: SignedCredential
    # Left out when the holder did not reply.
    holder_proof: HolderProofIn | None = None
    # Optional photo of the person at the desk. Read once and not stored.
    face_photo: Photo | None = None
    # Optional: what staff saw when they compared the person with their university card.
    staff_card: StaffCard | None = None


class VisitDetails(RequestModel):
    """Signs about this visit. Leave out what is not known. Used for advice only."""

    new_network: bool | None = None
    new_country: bool | None = None


class AdviceRequest(RequestModel):
    """Asks which optional check to do next. The answer cannot change a decision."""

    credential: SignedCredential
    strategy: Strategy = "information_gain"
    visit: VisitDetails = VisitDetails()
    photo_taken: bool = False
    staff_card: StaffCard | None = None


class RankedCheckOut(ResponseModel):
    check: str
    gain_bits: float | None
    seconds: float | None
    seconds_basis: str | None
    reason: str


class UnavailableCheckOut(ResponseModel):
    check: str
    reason: str


class AdviceOut(ResponseModel):
    session_id: SessionId
    strategy: Strategy
    permitted: list[str]
    unavailable: list[UnavailableCheckOut]
    ranking: list[RankedCheckOut]
    recommended: str | None
    reason: str
    attack_estimate: float | None
    ask_from: float | None
    low_confidence: bool
    # What the policy says about the evidence so far. Only a decision is final.
    policy_result_now: Literal["GRANT", "DENY", "REVIEW"]
    policy_reason_now: str
    policy_version: str


class FindingOut(ResponseModel):
    statement: str
    status: Literal["proved", "violated", "inconclusive"]


class PolicyOut(ResponseModel):
    version: str
    text: str
    required: list[str]
    optional: list[str]
    states: int
    findings: list[FindingOut]


class AuditEventOut(ResponseModel):
    sequence: int
    occurred_at: AwareDatetime
    action: str
    result: Literal["success", "rejected"]
    reason: str | None
    subject_id: str | None
    previous_hash: str
    hash: str


class AuditCheck(ResponseModel):
    valid: bool
    events: int
    first_invalid_sequence: int | None


class Health(ResponseModel):
    status: Literal["ok", "not_ready"]
    database: Literal["ok", "needs_migration", "unavailable"]
    issuer_configured: bool
    version: str
