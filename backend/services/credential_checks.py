"""The verifier's checks on a presented credential.

Checks run in a fixed order and stop at the first failure. Passing them all shows
that the issuer made this credential and has not withdrawn it. It does not show
that the person presenting it is its holder; holder_proof.py does.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from cryptography.hazmat.primitives.asymmetric.mldsa import MLDSA65PublicKey
from sqlalchemy.orm import Session

from backend.database.models import Credential, HolderKey, Student
from backend.services import signatures
from backend.services.credential_format import SignedDocument, decode
from backend.services.credentials import state_of
from backend.services.issuer_key import issuer_id_of

CheckName = Literal[
    "format",
    "trusted_issuer",
    "issuer_signature",
    "in_register",
    "not_revoked",
    "not_expired",
    "details_current",
]
CHECKS: tuple[CheckName, ...] = CheckName.__args__  # type: ignore[attr-defined]

Refusal = Literal[
    "credential_malformed",
    "issuer_not_trusted",
    "signature_invalid",
    "credential_unknown",
    "register_mismatch",
    "credential_revoked",
    "credential_expired",
    "reference_out_of_date",
]


@dataclass(frozen=True)
class CredentialCheck:
    reason: Refusal | None
    passed: tuple[CheckName, ...]
    # Set only once the signature is valid, so a forgery is never tied to a real record.
    credential_id: str | None = None

    @property
    def valid(self) -> bool:
        return self.reason is None and self.passed == CHECKS


def check(
    session: Session, now: datetime, trusted: MLDSA65PublicKey, document: SignedDocument
) -> CredentialCheck:
    def refuse(reason: Refusal, passed: int, credential_id: str | None = None) -> CredentialCheck:
        return CredentialCheck(reason, CHECKS[:passed], credential_id)

    try:
        claims = decode(document.payload)
    except ValueError:
        return refuse("credential_malformed", 0)
    # Only gives a clearer reason. The signature check below is what establishes trust.
    if claims.issuer_id != issuer_id_of(trusted):
        return refuse("issuer_not_trusted", 1)
    if not signatures.is_valid(
        trusted, document.signature, document.payload.encode(), signatures.CREDENTIAL_CONTEXT
    ):
        return refuse("signature_invalid", 2)

    record = session.get(Credential, claims.credential_id)
    if record is None:
        return refuse("credential_unknown", 3)
    key = session.get_one(HolderKey, record.key_id)
    if (record.version, record.issued_at, record.expires_at, key.public_key) != (
        claims.version,
        claims.issued_at,
        claims.expires_at,
        claims.holder_public_key,
    ):
        return refuse("register_mismatch", 3, record.id)

    state = state_of(record, now)
    if state == "revoked":
        return refuse("credential_revoked", 4, record.id)
    if state == "expired":
        return refuse("credential_expired", 5, record.id)
    if session.get_one(Student, record.student_id).reference != claims.reference:
        return refuse("reference_out_of_date", 6, record.id)
    return CredentialCheck(None, CHECKS, record.id)
