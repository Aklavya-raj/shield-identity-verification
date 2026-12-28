from datetime import datetime

from fastapi import APIRouter, Depends

from backend.database.models import Credential
from backend.routes.dependencies import Now, Register, require_issuer
from backend.schemas.common import CredentialId
from backend.schemas.register import CredentialOut, CredentialRevoke, CredentialStatus
from backend.services import credentials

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


@router.post("/{credential_id}/revocation", dependencies=[Depends(require_issuer)])
def revoke_credential(
    credential_id: CredentialId, body: CredentialRevoke, database: Register, now: Now
) -> CredentialOut:
    with database.writing() as session:
        return present(credentials.revoke(session, now, credential_id, body.reason), now)
