"""The ML-KEM-768 experiment in research/key_establishment, and the published ML-KEM-768 vectors."""

import json
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.asymmetric.mlkem import MLKEM768PrivateKey, MLKEM768PublicKey

from research.key_establishment.channel import SealedMessage, open_sealed, seal
from research.key_establishment.experiment import run

VECTORS = json.loads(
    (Path(__file__).parents[2] / "test/data/ml-kem-768-vectors.json").read_text()
)


def test_key_generation_matches_nist() -> None:
    assert len(VECTORS["keyGen"]) == 25
    for case in VECTORS["keyGen"]:
        key = MLKEM768PrivateKey.from_seed_bytes(bytes.fromhex(case["d"] + case["z"]))
        assert key.public_key().public_bytes_raw().hex().upper() == case["ek"], case["tcId"]


@pytest.mark.parametrize(
    "case", VECTORS["publicKeyCheck"], ids=lambda c: f"{c['tcId']}-{c['reason']}"
)
def test_malformed_public_keys_are_refused(case: dict[str, str]) -> None:
    key = bytes.fromhex(case["ek"])
    if case["testPassed"]:
        MLKEM768PublicKey.from_public_bytes(key).encapsulate()
    else:
        with pytest.raises(ValueError):
            MLKEM768PublicKey.from_public_bytes(key).encapsulate()


@pytest.mark.parametrize("case", VECTORS["wycheproof"], ids=lambda c: str(c["tcId"]))
def test_decapsulation_matches_wycheproof(case: dict[str, str]) -> None:
    def decapsulate() -> bytes:
        key = MLKEM768PrivateKey.from_seed_bytes(bytes.fromhex(case["seed"]))
        return key.decapsulate(bytes.fromhex(case["c"]))

    if case["valid"]:
        assert decapsulate().hex() == case["K"]
    else:
        with pytest.raises(ValueError):
            decapsulate()


def test_a_sealed_message_opens_only_unchanged_and_for_its_recipient() -> None:
    recipient, other = MLKEM768PrivateKey.generate(), MLKEM768PrivateKey.generate()
    sealed = seal(recipient.public_key().public_bytes_raw(), b"DEMO-0001")

    assert open_sealed(recipient, sealed) == b"DEMO-0001"
    assert open_sealed(other, sealed) is None
    for part in SealedMessage._fields:
        original = getattr(sealed, part)
        for changed in (original[:-1], original + b"\0", bytes([original[0] ^ 1]) + original[1:], b""):
            assert open_sealed(recipient, sealed._replace(**{part: changed})) is None, part


def test_python_and_typescript_open_each_others_messages() -> None:
    rounds = 5
    results = run(rounds)
    assert len(results) == 4
    for pair, counts in results.items():
        assert set(counts.values()) == {rounds}, (pair, counts)
