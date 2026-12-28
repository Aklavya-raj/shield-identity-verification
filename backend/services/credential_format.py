"""The exact text that the issuer signs. See docs/CREDENTIAL_FORMAT.md.

One set of claims has exactly one valid text: JSON with sorted keys, no spaces,
ASCII only and times in whole UTC seconds. `decode` refuses every other spelling.
"""

import base64
import json
from dataclasses import dataclass
from datetime import UTC, datetime

FORMAT = "SHIELD-credential-1"
TIME = "%Y-%m-%dT%H:%M:%SZ"


@dataclass(frozen=True)
class Claims:
    credential_id: str
    version: int
    reference: str
    holder_public_key: bytes
    issuer_id: str
    issued_at: datetime
    expires_at: datetime


@dataclass(frozen=True)
class SignedDocument:
    payload: str
    signature: bytes


def encode(claims: Claims) -> str:
    fields = {
        "format": FORMAT,
        "credential_id": claims.credential_id,
        "version": claims.version,
        "reference": claims.reference,
        "holder_public_key": base64.b64encode(claims.holder_public_key).decode(),
        "issuer_id": claims.issuer_id,
        "issued_at": claims.issued_at.astimezone(UTC).strftime(TIME),
        "expires_at": claims.expires_at.astimezone(UTC).strftime(TIME),
    }
    return json.dumps(fields, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def _time(value: str) -> datetime:
    return datetime.strptime(value, TIME).replace(tzinfo=UTC)


def decode(payload: str) -> Claims:
    """Read a payload, or raise ValueError if it is not exactly what `encode` writes."""
    try:
        fields = json.loads(payload)
        for name in ("credential_id", "reference", "issuer_id"):
            if type(fields[name]) is not str:
                raise ValueError(f"{name} must be text")
        if type(fields["version"]) is not int:
            raise ValueError("version must be a whole number")
        claims = Claims(
            credential_id=fields["credential_id"],
            version=fields["version"],
            reference=fields["reference"],
            holder_public_key=base64.b64decode(fields["holder_public_key"], validate=True),
            issuer_id=fields["issuer_id"],
            issued_at=_time(fields["issued_at"]),
            expires_at=_time(fields["expires_at"]),
        )
    except (KeyError, TypeError, RecursionError) as error:
        raise ValueError("Not a SHIELD credential") from error
    # Catches repeated or extra fields, other spacing or order, and other formats.
    if encode(claims) != payload:
        raise ValueError("Not in the one accepted form")
    return claims
