"""Credential records, expiry and revocation.

A credential's state is worked out from its times on every query and never
stored, so an old "active" value cannot be served by mistake.
"""

from datetime import datetime
from typing import Literal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.database.models import Credential, HolderKey
from backend.errors import ApiError, not_found
from backend.services import audit, students
from backend.services.credential_format import Claims, SignedDocument
from backend.services.identifiers import new_id
from backend.services.issuer_key import IssuerSigner

CredentialState = Literal["active", "expired", "revoked"]


def state_of(credential: Credential, now: datetime) -> CredentialState:
    if credential.revoked_at is not None:
        return "revoked"
    # A credential is no longer valid at the exact moment it expires.
    return "expired" if now >= credential.expires_at else "active"


def issue(
    session: Session,
    now: datetime,
    signer: IssuerSigner,
    student_id: str,
    key_id: str,
    expires_at: datetime,
    *,
    issued_at: datetime | None = None,
) -> Credential:
    """Create and sign a credential.

    `issued_at` is only for demonstration data set in the past. Times are cut to
    whole seconds, because that is what gets signed.
    """
    student = students.get(session, student_id)
    key = session.get(HolderKey, key_id)
    if key is None or key.student_id != student_id:
        raise ApiError(404, "public_key_not_found", "This student has no such public key.")

    existing = list(session.scalars(select(Credential).where(Credential.student_id == student_id)))
    if any(i.key_id == key_id and i.revocation_reason == "key_compromised" for i in existing):
        raise ApiError(
            409,
            "key_compromised",
            "This key was reported as compromised. Make a new key in the wallet first.",
        )
    if any(state_of(item, now) == "active" for item in existing):
        raise ApiError(
            409,
            "active_credential_exists",
            "This student already has an active credential. Revoke it before issuing another.",
        )

    latest = session.scalar(
        select(func.max(Credential.version)).where(Credential.student_id == student_id)
    )
    credential = Credential(
        id=new_id("crd"),
        student_id=student_id,
        key_id=key_id,
        version=(latest or 0) + 1,
        issued_at=(issued_at or now).replace(microsecond=0),
        expires_at=expires_at.replace(microsecond=0),
    )
    document = signer.sign(
        Claims(
            credential_id=credential.id,
            version=credential.version,
            reference=student.reference,
            holder_public_key=key.public_key,
            issuer_id=signer.issuer_id,
            issued_at=credential.issued_at,
            expires_at=credential.expires_at,
        )
    )
    credential.signed_payload = document.payload
    credential.signature = document.signature
    session.add(credential)
    session.flush()
    audit.record(session, now, "credential_issued", subject_id=credential.id)
    return credential


def get(session: Session, credential_id: str) -> Credential:
    credential = session.get(Credential, credential_id)
    if credential is None:
        raise not_found("credential")
    return credential


def any_signed(session: Session) -> bool:
    """Whether a new issuer key would make any credential invalid."""
    found = session.scalar(select(Credential.id).where(Credential.signature.is_not(None)).limit(1))
    return found is not None


def document_of(session: Session, credential_id: str) -> SignedDocument:
    """The signed credential, for handing to its holder."""
    credential = get(session, credential_id)
    if credential.signed_payload is None or credential.signature is None:
        raise ApiError(
            409, "credential_not_signed", "This credential was never signed. Issue a replacement."
        )
    return SignedDocument(credential.signed_payload, credential.signature)


def list_for_student(session: Session, student_id: str) -> list[Credential]:
    students.get(session, student_id)
    return list(
        session.scalars(
            select(Credential)
            .where(Credential.student_id == student_id)
            .order_by(Credential.version.desc())
        )
    )


def revoke(session: Session, now: datetime, credential_id: str, reason: str) -> Credential:
    credential = get(session, credential_id)
    if credential.revoked_at is not None:
        raise ApiError(409, "already_revoked", "This credential was already revoked.")
    credential.revoked_at = now
    credential.revocation_reason = reason
    session.flush()
    audit.record(session, now, "credential_revoked", reason=reason, subject_id=credential.id)
    return credential
