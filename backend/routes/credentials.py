from datetime import datetime

from fastapi import APIRouter, Depends

from backend.database.models import Credential
from backend.routes.dependencies import Config, Now, Register, require_issuer
from backend.schemas.common import CredentialId
from backend.schemas.register import (
    CredentialCheckOut,
    CredentialOut,
    CredentialRevoke,
    CredentialStatus,
    SignedCredential,
)
from backend.services import credential_checks, credentials, issuer_key

router = APIRouter(prefix="/credentials", tags=["credentials"])


def present(credential: Credential, now: datetime) -> CredentialOut:
    return CredentialOut(
        id=credential.id,
        student_id=credential.student_id,
        key_id=credential.key_id,
        version=credential.version,
        state=credentials.state_of(credential, now),
        issued_at=credential.issued_at,
        expires_at=credential.expires_at,
        revoked_at=credential.revoked_at,
        revocation_reason=credential.revocation_reason,
        signed=credential.signature is not None,
    )


@router.get("/{credential_id}/status")
def credential_status(
    credential_id: CredentialId, database: Register, now: Now
) -> CredentialStatus:
    """Open to verifiers. Always read from the register, never cached."""
    with database.reading() as session:
        credential = credentials.get(session, credential_id)
        return CredentialStatus(
            id=credential.id, state=credentials.state_of(credential, now), checked_at=now
        )


@router.post("/check")
def check_credential(
    body: SignedCredential, database: Register, config: Config, now: Now
) -> CredentialCheckOut:
    """Open to verifiers. Checks the issuer's signature and the current register."""
    trusted = issuer_key.trusted_key(config.trusted_issuer_path)
    with database.reading() as session:
        result = credential_checks.check(session, now, trusted, body.document())
    return CredentialCheckOut(
        valid=result.valid,
        reason=result.reason,
        checks=[
            {"name": name, "passed": name in result.passed} for name in credential_checks.CHECKS
        ],
        credential_id=result.credential_id,
        checked_at=now,
    )


@router.get("/{credential_id}/document", dependencies=[Depends(require_issuer)])
def credential_document(credential_id: CredentialId, database: Register) -> SignedCredential:
    """The signed credential, for the issuer to hand to the student's wallet."""
    with database.reading() as session:
        return SignedCredential.of(credentials.document_of(session, credential_id))


@router.post("/{credential_id}/revocation", dependencies=[Depends(require_issuer)])
def revoke_credential(
    credential_id: CredentialId, body: CredentialRevoke, database: Register, now: Now
) -> CredentialOut:
    with database.writing() as session:
        return present(credentials.revoke(session, now, credential_id, body.reason), now)
