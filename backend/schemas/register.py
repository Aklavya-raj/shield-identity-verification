"""Shapes for students, keys, credentials and the issuer."""

import base64
import binascii
from typing import Annotated, Literal

from pydantic import AwareDatetime, ConfigDict, Field, SecretStr, field_validator

from backend.schemas.common import CredentialId, KeyId, RequestModel, ResponseModel, StudentId
from backend.services.credential_checks import CheckName, Refusal
from backend.services.credential_format import SignedDocument

ML_DSA_65_PUBLIC_KEY_BYTES = 1952
ML_DSA_65_PRIVATE_KEY_BYTES = 4032

# The required prefix keeps real enrolment and identity numbers out.
Reference = Annotated[str, Field(pattern=r"^DEMO-[A-Z0-9]{3,16}$")]


def photo_bytes(value: str) -> bytes:
    try:
        return base64.b64decode(value, validate=True)
    except binascii.Error:
        return b""  # read as an unreadable picture


Photo = Annotated[str, Field(min_length=1, max_length=400_000, description="JPEG or PNG, base64")]


class IssuerLogin(RequestModel):
    password: SecretStr = Field(max_length=256)


class IssuerToken(ResponseModel):
    token: str
    expires_at: AwareDatetime


class StudentCreate(RequestModel):
    reference: Reference
    display_name: str = Field(min_length=1, max_length=80)

    @field_validator("display_name")
    @classmethod
    def no_numbers(cls, value: str) -> str:
        if any(character.isdigit() for character in value) or not value.isprintable():
            raise ValueError("Use a made-up name without digits")
        return value


class ReferenceChange(RequestModel):
    reference: Reference


class FaceEnrol(RequestModel):
    """The student must have agreed. The photo is read once and not stored."""

    consent: Literal[True]
    photo: Photo


class FaceStatus(ResponseModel):
    enrolled: bool
    enrolled_at: AwareDatetime | None


class StudentOut(ResponseModel):
    id: StudentId
    reference: str
    display_name: str
    created_at: AwareDatetime
    updated_at: AwareDatetime


class PublicKeyCreate(RequestModel):
    algorithm: Literal["ML-DSA-65"]
    public_key: str = Field(max_length=8192, description="Standard base64")

    @field_validator("public_key")
    @classmethod
    def right_kind_of_key(cls, value: str) -> str:
        try:
            size = len(base64.b64decode(value, validate=True))
        except (binascii.Error, ValueError):
            raise ValueError("Must be standard base64") from None
        if size == ML_DSA_65_PRIVATE_KEY_BYTES:
            raise ValueError("This has the size of a private key. Never send a private key")
        if size != ML_DSA_65_PUBLIC_KEY_BYTES:
            raise ValueError(f"Must decode to {ML_DSA_65_PUBLIC_KEY_BYTES} bytes")
        return value

    def key_bytes(self) -> bytes:
        return base64.b64decode(self.public_key, validate=True)


class PublicKeyOut(ResponseModel):
    id: KeyId
    student_id: StudentId
    algorithm: Literal["ML-DSA-65"]
    fingerprint: str
    created_at: AwareDatetime


class CredentialCreate(RequestModel):
    key_id: KeyId
    expires_at: AwareDatetime


RevocationReason = Literal["key_compromised", "left_university", "issued_in_error", "replaced"]


class CredentialRevoke(RequestModel):
    reason: RevocationReason


class CredentialStatus(ResponseModel):
    """What a verifier may see: no student details."""

    id: CredentialId
    state: Literal["active", "expired", "revoked"]
    checked_at: AwareDatetime


class CredentialOut(ResponseModel):
    id: CredentialId
    student_id: StudentId
    key_id: KeyId
    version: int
    state: Literal["active", "expired", "revoked"]
    issued_at: AwareDatetime
    expires_at: AwareDatetime
    revoked_at: AwareDatetime | None
    revocation_reason: RevocationReason | None
    signed: bool


def signature_bytes(text: str) -> bytes:
    """Decode base64. Unreadable text becomes an empty signature, which is never valid."""
    try:
        return base64.b64decode(text, validate=True)
    except (binascii.Error, ValueError):
        return b""


class SignedCredential(RequestModel):
    """What the wallet holds and presents: the exact signed text and its signature."""

    # The signature covers every character, so nothing may be trimmed.
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=False)

    payload: str = Field(max_length=8192)
    signature: str = Field(max_length=8192, description="Standard base64")

    @classmethod
    def of(cls, document: SignedDocument) -> "SignedCredential":
        signature = base64.b64encode(document.signature).decode()
        return cls(payload=document.payload, signature=signature)

    def document(self) -> SignedDocument:
        return SignedDocument(self.payload, signature_bytes(self.signature))


class CheckOut(ResponseModel):
    name: CheckName
    passed: bool


class CredentialCheckOut(ResponseModel):
    """`valid` covers the credential only, not who is presenting it."""

    valid: bool
    reason: Refusal | None
    checks: list[CheckOut]
    credential_id: CredentialId | None
    checked_at: AwareDatetime
