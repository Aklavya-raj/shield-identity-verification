"""ML-KEM-768, then HKDF-SHA-256, then AES-256-GCM, through the `cryptography` library.

lib/shield/key-establishment.ts does the same in TypeScript. This hides a message from
everyone but the recipient. It does not show who sent it.
"""

import hashlib
import os
from typing import NamedTuple

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.asymmetric.mlkem import MLKEM768PrivateKey, MLKEM768PublicKey
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.hashes import SHA256
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

LABEL = b"SHIELD key establishment 1"


class SealedMessage(NamedTuple):
    kem_ciphertext: bytes
    nonce: bytes
    ciphertext: bytes


def _message_key(shared_secret: bytes, kem_ciphertext: bytes, public_key: bytes) -> AESGCM:
    info = LABEL + hashlib.sha256(kem_ciphertext + public_key).digest()
    return AESGCM(HKDF(algorithm=SHA256(), length=32, salt=b"", info=info).derive(shared_secret))


def seal(public_key: bytes, message: bytes) -> SealedMessage:
    """Encrypt for the holder of `public_key`. Every message gets its own secret and key."""
    shared_secret, kem_ciphertext = MLKEM768PublicKey.from_public_bytes(public_key).encapsulate()
    nonce = os.urandom(12)
    key = _message_key(shared_secret, kem_ciphertext, public_key)
    return SealedMessage(kem_ciphertext, nonce, key.encrypt(nonce, message, None))


def open_sealed(private_key: MLKEM768PrivateKey, sealed: SealedMessage) -> bytes | None:
    """The message, or None if anything was changed or it was meant for another key."""
    if len(sealed.nonce) != 12:
        return None
    try:
        shared_secret = private_key.decapsulate(sealed.kem_ciphertext)
        public_key = private_key.public_key().public_bytes_raw()
        key = _message_key(shared_secret, sealed.kem_ciphertext, public_key)
        return key.decrypt(sealed.nonce, sealed.ciphertext, None)
    except (InvalidTag, ValueError):
        return None
