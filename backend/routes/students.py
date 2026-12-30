from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from backend.biometrics.face import Problem
from backend.database.models import FaceTemplate
from backend.errors import ApiError
from backend.routes.credentials import present
from backend.routes.dependencies import Config, Faces, Now, Register, Signer, require_issuer
from backend.schemas.common import StudentId
from backend.schemas.register import (
    CredentialCreate,
    CredentialOut,
    FaceEnrol,
    FaceStatus,
    PublicKeyCreate,
    PublicKeyOut,
    Reference,
    ReferenceChange,
    StudentCreate,
    StudentOut,
    photo_bytes,
)
from backend.services import credentials, face_templates, students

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


FACE_PROBLEMS: dict[Problem, str] = {
    "picture_unreadable": "The picture could not be read. Use a JPEG or PNG.",
    "no_face": "No face was found in the picture.",
    "several_faces": "There is more than one face in the picture.",
    "face_too_small": "The face is too small. Move closer.",
    "too_flat": "The picture is too dark or washed out. Change the lighting.",
    "too_blurred": "The picture is blurred. Hold still and try again.",
    "model_unavailable": "The face models are not installed. Run fetch-face-models.",
}


@router.get("/{student_id}/face")
def face_status(student_id: StudentId, database: Register) -> FaceStatus:
    with database.reading() as session:
        students.get(session, student_id)
        template = session.get(FaceTemplate, student_id)
        return FaceStatus(
            enrolled=template is not None,
            enrolled_at=template.enrolled_at if template else None,
        )


@router.put("/{student_id}/face")
def enrol_face(
    student_id: StudentId,
    body: FaceEnrol,
    database: Register,
    config: Config,
    faces: Faces,
    now: Now,
) -> FaceStatus:
    reading = faces.read(photo_bytes(body.photo))
    if reading.embedding is None:
        problem = reading.problem or "picture_unreadable"
        status = 503 if problem == "model_unavailable" else 422
        raise ApiError(status, problem, FACE_PROBLEMS[problem])
    key = face_templates.load_key(config.face_key_path, create=True)
    if key is None:
        raise ApiError(503, "face_key_unusable", "The key for face templates cannot be read.")
    with database.writing() as session:
        template = face_templates.enrol(session, now, key, student_id, reading.embedding)
        return FaceStatus(enrolled=True, enrolled_at=template.enrolled_at)


@router.delete("/{student_id}/face", status_code=204)
def remove_face(student_id: StudentId, database: Register, now: Now) -> None:
    with database.writing() as session:
        face_templates.remove(session, now, student_id)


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
