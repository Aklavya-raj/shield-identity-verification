"""Stored face templates: encrypted, one per student, kept only with their agreement.

The picture itself is never stored. The key is in a file apart from the register,
so a copy of the register alone does not reveal a template.
"""

import os
import secrets
from datetime import datetime
from pathlib import Path
from typing import Literal

import numpy as np
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from sqlalchemy.orm import Session

from backend.biometrics.face import EMBEDDING_SIZE, Embedding, Problem, Reading, similarity
from backend.biometrics.models import EMBEDDER
from backend.biometrics.threshold import MATCH_THRESHOLD
from backend.database.models import FaceTemplate
from backend.errors import not_found
from backend.services import audit, students

FaceResult = (
    Literal["match", "different", "no_photo", "not_enrolled", "template_unreadable"] | Problem
)


def load_key(path: Path, create: bool = False) -> bytes | None:
    if create and not path.exists():
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        try:
            descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            pass
        else:
            with os.fdopen(descriptor, "wb") as file:
                file.write(secrets.token_bytes(32))
    try:
        key = path.read_bytes()
    except OSError:
        return None
    return key if len(key) == 32 else None


def _label(student_id: str) -> bytes:
    """Ties a template to its student and model, so that it cannot be moved to another."""
    return f"SHIELD face template 1|{student_id}|{EMBEDDER.sha256}".encode()


def enrol(
    session: Session, now: datetime, key: bytes, student_id: str, embedding: Embedding
) -> FaceTemplate:
    """Store the template, replacing any earlier one."""
    students.get(session, student_id)
    nonce = secrets.token_bytes(12)
    sealed = AESGCM(key).encrypt(
        nonce, embedding.astype("<f4").tobytes(), _label(student_id)
    )
    template = session.merge(
        FaceTemplate(student_id=student_id, nonce=nonce, sealed=sealed, enrolled_at=now)
    )
    session.flush()
    audit.record(session, now, "face_enrolled", subject_id=student_id)
    return template


def remove(session: Session, now: datetime, student_id: str) -> None:
    template = session.get(FaceTemplate, student_id)
    if template is None:
        raise not_found("face_template")
    session.delete(template)
    session.flush()
    audit.record(session, now, "face_removed", subject_id=student_id)


def compare(
    session: Session, key: bytes | None, student_id: str, reading: Reading | None
) -> FaceResult:
    """Only `match` means that the faces agree. The score itself is not kept."""
    if reading is None:
        return "no_photo"
    if reading.embedding is None:
        return reading.problem or "picture_unreadable"
    template = session.get(FaceTemplate, student_id)
    if template is None:
        return "not_enrolled"
    if key is None:
        return "template_unreadable"
    try:
        stored = np.frombuffer(
            AESGCM(key).decrypt(template.nonce, template.sealed, _label(student_id)), "<f4"
        )
    except InvalidTag:
        return "template_unreadable"
    if stored.shape != (EMBEDDING_SIZE,):
        return "template_unreadable"
    score = similarity(stored, reading.embedding)
    return "match" if score >= MATCH_THRESHOLD else "different"
