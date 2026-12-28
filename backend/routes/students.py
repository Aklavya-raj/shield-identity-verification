from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from backend.errors import ApiError
from backend.routes.credentials import present
from backend.routes.dependencies import Config, Now, Register, Signer, require_issuer
from backend.schemas.common import StudentId
from backend.schemas.register import (
    CredentialCreate,
    CredentialOut,
    PublicKeyCreate,
    PublicKeyOut,
    Reference,
    ReferenceChange,
    StudentCreate,
    StudentOut,
)
from backend.services import credentials, students

router = APIRouter(
    prefix="/students", tags=["students"], dependencies=[Depends(require_issuer)]
)


@router.post("", status_code=201)
def register_student(body: StudentCreate, database: Register, now: Now) -> StudentOut:
    with database.writing() as session:
        student = students.register(session, now, body.reference, body.display_name)
        return StudentOut.model_validate(student)


@router.get("")
def list_students(
    database: Register,
    reference: Annotated[Reference | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0, le=1_000_000)] = 0,
) -> list[StudentOut]:
    with database.reading() as session:
        found = students.search(session, reference, limit, offset)
        return [StudentOut.model_validate(item) for item in found]


@router.get("/{student_id}")
def get_student(student_id: StudentId, database: Register) -> StudentOut:
    with database.reading() as session:
        return StudentOut.model_validate(students.get(session, student_id))


@router.put("/{student_id}/reference")
def change_reference(
    student_id: StudentId, body: ReferenceChange, database: Register, now: Now
) -> StudentOut:
    with database.writing() as session:
        student = students.change_reference(session, now, student_id, body.reference)
        return StudentOut.model_validate(student)


@router.post("/{student_id}/keys", status_code=201)
def register_key(
    student_id: StudentId, body: PublicKeyCreate, database: Register, now: Now
) -> PublicKeyOut:
    with database.writing() as session:
        key = students.register_key(session, now, student_id, body.algorithm, body.key_bytes())
        return PublicKeyOut.model_validate(key)


@router.get("/{student_id}/keys")
def list_keys(student_id: StudentId, database: Register) -> list[PublicKeyOut]:
    with database.reading() as session:
        found = students.list_keys(session, student_id)
        return [PublicKeyOut.model_validate(item) for item in found]


@router.post("/{student_id}/credentials", status_code=201)
def issue_credential(
    student_id: StudentId,
    body: CredentialCreate,
    database: Register,
    config: Config,
    signer: Signer,
    now: Now,
) -> CredentialOut:
    # At least a second ahead, because times are signed in whole seconds.
    if not now + timedelta(seconds=1) <= body.expires_at <= now + config.max_credential_lifetime:
        raise ApiError(
            422, "invalid_expiry", "The expiry must be in the future and within five years."
        )
    with database.writing() as session:
        credential = credentials.issue(
            session, now, signer, student_id, body.key_id, body.expires_at
        )
        return present(credential, now)


@router.get("/{student_id}/credentials")
def list_credentials(student_id: StudentId, database: Register, now: Now) -> list[CredentialOut]:
    with database.reading() as session:
        found = credentials.list_for_student(session, student_id)
        return [present(item, now) for item in found]
