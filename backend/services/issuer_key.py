"""The issuer's signing key, and the separate public copy that verifiers trust.

The private key is a 32-byte seed, encrypted with a key derived from the issuer
password. It is unlocked at sign-in, kept in memory, and never sent anywhere.
"""

import base64
import hashlib
import json
import os
import secrets
from dataclasses import dataclass
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.mldsa import MLDSA65PrivateKey, MLDSA65PublicKey
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

from backend.errors import ApiError
from backend.services import signatures
from backend.services.credential_format import Claims, SignedDocument, encode

LABEL = b"SHIELD issuer key 1"


def issuer_id_of(key: MLDSA65PublicKey) -> str:
    """A short name for an issuer key. It only identifies the key; it proves nothing."""
    return f"iss_{hashlib.sha256(key.public_bytes_raw()).hexdigest()[:32]}"


@dataclass(frozen=True)
class IssuerSigner:
    key: MLDSA65PrivateKey

    @property
    def issuer_id(self) -> str:
        return issuer_id_of(self.key.public_key())

    def sign(self, claims: Claims) -> SignedDocument:
        payload = encode(claims)
        signature = signatures.sign(self.key, payload.encode(), signatures.CREDENTIAL_CONTEXT)
        return SignedDocument(payload, signature)


def _wrapping_key(password: str, salt: bytes) -> bytes:
    # The library's own encrypted key files use far fewer rounds than this.
    return Scrypt(salt=salt, length=32, n=2**15, r=8, p=1).derive(password.encode())


def _write(path: Path, content: bytes) -> None:
    """Replace the file in one step, readable only by this user."""
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    temporary = path.with_name(f"{path.name}.new")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "wb") as file:
        file.write(content)
    os.replace(temporary, path)


def create() -> IssuerSigner:
    return IssuerSigner(MLDSA65PrivateKey.generate())


def save(path: Path, signer: IssuerSigner, password: str) -> None:
    salt, nonce = secrets.token_bytes(16), secrets.token_bytes(12)
    sealed = AESGCM(_wrapping_key(password, salt)).encrypt(
        nonce, signer.key.private_bytes_raw(), LABEL
    )
    parts = {"salt": salt, "nonce": nonce, "sealed_seed": sealed}
    _write(path, json.dumps({k: base64.b64encode(v).decode() for k, v in parts.items()}).encode())


def unlock(path: Path, password: str) -> IssuerSigner | None:
    """Return the signer, or None if there is no key this password can open."""
    try:
        parts = {k: base64.b64decode(v) for k, v in json.loads(path.read_bytes()).items()}
        seed = AESGCM(_wrapping_key(password, parts["salt"])).decrypt(
            parts["nonce"], parts["sealed_seed"], LABEL
        )
        return IssuerSigner(MLDSA65PrivateKey.from_seed_bytes(seed))
    except (FileNotFoundError, InvalidTag, KeyError, ValueError):
        return None


def install_trusted_key(path: Path, key: MLDSA65PublicKey) -> None:
    _write(
        path,
        key.public_bytes(
            serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
        ),
    )


def installed_key(path: Path) -> MLDSA65PublicKey | None:
    try:
        key = serialization.load_pem_public_key(path.read_bytes())
    except (FileNotFoundError, ValueError):
        return None
    return key if isinstance(key, MLDSA65PublicKey) else None


def trusted_key(path: Path) -> MLDSA65PublicKey:
    """The one issuer key the verifier accepts. Never read from a credential."""
    key = installed_key(path)
    if key is None:
        raise ApiError(
            503, "trusted_issuer_missing", "The verifier has no trusted issuer key. See the README."
        )
    return key
