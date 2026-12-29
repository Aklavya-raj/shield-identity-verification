"""The exact text a wallet signs to show it holds a credential's private key.

The service builds this text from its own records and never accepts the text from
the wallet, so a signature made for any other session, challenge, verifier, purpose
or credential does not match. lib/shield/holder-proof.ts builds the same text.
"""

import hashlib
import json
from dataclasses import dataclass

from cryptography.hazmat.primitives.asymmetric.mldsa import MLDSA65PublicKey

from backend.database.models import Challenge, VerificationSession
from backend.services import signatures

FORMAT = "SHIELD-holder-proof-1"


@dataclass(frozen=True)
class HolderProof:
    challenge_id: str
    signature: bytes


def message(
    item: VerificationSession, challenge: Challenge, credential_id: str, payload: str
) -> str:
    fields = {
        "format": FORMAT,
        "session_id": item.id,
        "challenge_id": challenge.id,
        "nonce": challenge.nonce,
        "verifier_id": item.verifier_id,
        "purpose": item.purpose,
        "credential_id": credential_id,
        "credential_sha256": hashlib.sha256(payload.encode()).hexdigest(),
    }
    return json.dumps(fields, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def is_valid(public_key: bytes, signature: bytes, text: str) -> bool:
    return signatures.is_valid(
        MLDSA65PublicKey.from_public_bytes(public_key),
        signature,
        text.encode(),
        signatures.HOLDER_CONTEXT,
    )
