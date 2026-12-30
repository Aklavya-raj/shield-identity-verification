"""Shapes for sessions, challenges, decisions, audit events and health."""

from typing import Literal

from pydantic import AwareDatetime, Field

from backend.schemas.register import Photo, SignedCredential, signature_bytes
from backend.services.holder_proof import HolderProof
from backend.schemas.common import (
    ChallengeId,
    CredentialId,
    RequestModel,
    ResponseModel,
    SessionId,
)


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
