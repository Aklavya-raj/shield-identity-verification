"""Fictional demonstration records. Every name here is invented."""

import hashlib
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.database.models import HolderKey, Student
from backend.services import credentials, students
from backend.services.issuer_key import IssuerSigner

# reference, name, issued days ago, valid for days, revoked
DEMO_STUDENTS = (
    ("DEMO-0001", "Asha Example", 0, 365, False),
    ("DEMO-0002", "Bharat Sample", 360, 367, False),
    ("DEMO-0003", "Chitra Placeholder", 400, 365, False),
    ("DEMO-0004", "Dev Fictional", 30, 365, True),
)


def placeholder_public_key(reference: str) -> bytes:
    """Bytes of the right length with no private key behind them. Cannot sign anything."""
    return hashlib.shake_256(f"SHIELD demo placeholder key: {reference}".encode()).digest(1952)


def _already_added(session: Session, reference: str) -> bool:
    """Check the key too, because a demo student's reference may have been corrected."""
    key = placeholder_public_key(reference)
    return (
        session.scalar(select(Student.id).where(Student.reference == reference)) is not None
        or session.scalar(select(HolderKey.id).where(HolderKey.public_key == key)) is not None
    )


def seed(session: Session, now: datetime, signer: IssuerSigner) -> int:
    """Add any missing demonstration students and return how many were added."""
    added = 0
    for reference, name, issued_days_ago, valid_days, revoked in DEMO_STUDENTS:
        if _already_added(session, reference):
            continue
        student = students.register(session, now, reference, name)
        key = students.register_key(
            session, now, student.id, "ML-DSA-65", placeholder_public_key(reference)
        )
        issued_at = now - timedelta(days=issued_days_ago)
        credential = credentials.issue(
            session,
            now,
            signer,
            student.id,
            key.id,
            issued_at + timedelta(days=valid_days),
            issued_at=issued_at,
        )
        if revoked:
            credentials.revoke(session, now, credential.id, "left_university")
        added += 1
    return added
