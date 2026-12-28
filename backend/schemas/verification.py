"""Shapes for sessions, challenges, decisions, audit events and health."""

from typing import Literal

from pydantic import AwareDatetime, Field

from backend.schemas.register import SignedCredential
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
    expires_at: AwareDatetime


class ChallengeConsume(RequestModel):
    nonce: str = Field(min_length=1, max_length=64)


class ChallengeConsumed(ResponseModel):
    """Shows the challenge was fresh and unused. It does not prove who used it."""

    id: ChallengeId
    consumed: Literal[True] = True


class DecisionCreate(RequestModel):
    """What was presented, never a result."""

    credential: SignedCredential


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
