"""Fictional students, their references and their public keys."""

import hashlib
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.database.models import HolderKey, Student
from backend.errors import ApiError, not_found
from backend.services import audit
from backend.services.identifiers import new_id


def _require_free_reference(session: Session, reference: str) -> None:
    if session.scalar(select(Student.id).where(Student.reference == reference)) is not None:
        raise ApiError(409, "duplicate_reference", "This reference is already registered.")


def register(session: Session, now: datetime, reference: str, display_name: str) -> Student:
    _require_free_reference(session, reference)
    student = Student(
        id=new_id("stu"),
        reference=reference,
        display_name=display_name,
        created_at=now,
        updated_at=now,
    )
    session.add(student)
    session.flush()
    audit.record(session, now, "student_registered", subject_id=student.id)
    return student


def get(session: Session, student_id: str) -> Student:
    student = session.get(Student, student_id)
    if student is None:
        raise not_found("student")
    return student


def search(session: Session, reference: str | None, limit: int, offset: int) -> list[Student]:
    query = select(Student).order_by(Student.reference).limit(limit).offset(offset)
    if reference is not None:
        query = query.where(Student.reference == reference)
    return list(session.scalars(query))


def change_reference(
    session: Session, now: datetime, student_id: str, reference: str
) -> Student:
    """Correct a reference. The student's identifier and credentials do not change."""
    student = get(session, student_id)
    if student.reference != reference:
        _require_free_reference(session, reference)
        student.reference = reference
        student.updated_at = now
        session.flush()
        audit.record(session, now, "student_reference_changed", subject_id=student.id)
    return student


def register_key(
    session: Session, now: datetime, student_id: str, algorithm: str, public_key: bytes
) -> HolderKey:
    student = get(session, student_id)
    fingerprint = hashlib.sha256(public_key).hexdigest()
    if session.scalar(select(HolderKey.id).where(HolderKey.fingerprint == fingerprint)):
        raise ApiError(409, "duplicate_public_key", "This public key is already registered.")
    key = HolderKey(
        id=new_id("key"),
        student_id=student.id,
        algorithm=algorithm,
        public_key=public_key,
        fingerprint=fingerprint,
        created_at=now,
    )
    session.add(key)
    session.flush()
    audit.record(session, now, "public_key_registered", subject_id=key.id)
    return key


def list_keys(session: Session, student_id: str) -> list[HolderKey]:
    get(session, student_id)
    return list(
        session.scalars(
            select(HolderKey)
            .where(HolderKey.student_id == student_id)
            .order_by(HolderKey.created_at, HolderKey.id)
        )
    )
