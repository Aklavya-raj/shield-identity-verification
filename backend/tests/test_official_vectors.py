"""NIST's published ML-DSA-65 vectors. test/pqc.test.ts runs the same file."""

import json
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.asymmetric.mldsa import MLDSA65PrivateKey, MLDSA65PublicKey

from backend.services import signatures

VECTORS = json.loads(
    (Path(__file__).parents[2] / "test/data/ml-dsa-65-nist-vectors.json").read_text()
)


def test_key_generation_matches_nist() -> None:
    assert len(VECTORS["keyGen"]) == 25
    for case in VECTORS["keyGen"]:
        key = MLDSA65PrivateKey.from_seed_bytes(bytes.fromhex(case["seed"]))
        assert key.public_key().public_bytes_raw().hex().upper() == case["pk"], case["tcId"]


@pytest.mark.parametrize("case", VECTORS["sigVer"], ids=lambda c: f"{c['tcId']}-{c['reason']}")
def test_signature_checking_matches_nist(case: dict[str, str]) -> None:
    result = signatures.is_valid(
        MLDSA65PublicKey.from_public_bytes(bytes.fromhex(case["pk"])),
        bytes.fromhex(case["signature"]),
        bytes.fromhex(case["message"]),
        bytes.fromhex(case["context"]),
    )
    assert result is case["valid"]
