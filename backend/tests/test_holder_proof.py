"""One worked example of a holder proof. test/holder-proof.test.ts checks the same file."""

import base64
import json
from datetime import UTC, datetime
from pathlib import Path

from backend.database.models import Challenge, VerificationSession
from backend.services import holder_proof

EXAMPLE = json.loads(
    (Path(__file__).parents[2] / "test/data/holder-proof-example.json").read_text()
)


def rebuilt() -> str:
    asked = EXAMPLE["challenge"]
    now = datetime(2027, 1, 4, tzinfo=UTC)
    item = VerificationSession(
        id=asked["session_id"], verifier_id=asked["verifier_id"], purpose=asked["purpose"]
    )
    challenge = Challenge(id=asked["id"], nonce=asked["nonce"], expires_at=now)
    payload = EXAMPLE["credential"]["payload"]
    return holder_proof.message(item, challenge, json.loads(payload)["credential_id"], payload)


def test_service_rebuilds_exactly_what_the_wallet_signed() -> None:
    assert rebuilt() == EXAMPLE["text"]


def test_signature_made_in_typescript_is_accepted_only_for_that_text() -> None:
    key = bytes.fromhex(EXAMPLE["public_key"])
    signature = base64.b64decode(EXAMPLE["signature"])
    assert holder_proof.is_valid(key, signature, rebuilt())
    assert not holder_proof.is_valid(key, signature, rebuilt() + " ")
