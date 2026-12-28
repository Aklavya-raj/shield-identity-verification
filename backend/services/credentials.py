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
from backend.services.identifiers import new_id

CredentialState = Literal["active", "expired", "revoked"]


def state_of(credential: Credential, now: datetime) -> CredentialState:
    if credential.revoked_at is not None:
        return "revoked"
    # A credential is no longer valid at the exact moment it expires.
    return "expired" if now >= credential.expires_at else "active"


def issue(
    session: Session,
    now: datetime,
    student_id: str,
    key_id: str,
    expires_at: datetime,
    *,
    issued_at: datetime | None = None,
) -> Credential:
    """Create a record. `issued_at` is only for demonstration data set in the past."""
    students.get(session, student_id)
    key = session.get(HolderKey, key_id)
    if key is None or key.student_id != student_id:
        raise ApiError(404, "public_key_not_found", "This student has no such public key.")

    existing = session.scalars(select(Credential).where(Credential.student_id == student_id))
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
        issued_at=issued_at or now,
        expires_at=expires_at,
    )
    session.add(credential)
    session.flush()
    audit.record(session, now, "credential_issued", subject_id=credential.id)
    return credential


def get(session: Session, credential_id: str) -> Credential:
    credential = session.get(Credential, credential_id)
    if credential is None:
        raise not_found("credential")
    return credential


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
