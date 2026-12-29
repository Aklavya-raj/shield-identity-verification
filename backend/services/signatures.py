"""ML-DSA-65 through the `cryptography` library. No signature maths is written here."""

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.mldsa import MLDSA65PrivateKey, MLDSA65PublicKey

# Signed into every credential signature, so that a signature made for another
# purpose can never be passed off as one on a credential.
CREDENTIAL_CONTEXT = b"SHIELD credential 1"
HOLDER_CONTEXT = b"SHIELD holder proof 1"


def sign(key: MLDSA65PrivateKey, message: bytes, context: bytes) -> bytes:
    return key.sign(message, context)


def is_valid(key: MLDSA65PublicKey, signature: bytes, message: bytes, context: bytes) -> bool:
    """Anything other than a clean success counts as not valid."""
    try:
        key.verify(signature, message, context)
    except (InvalidSignature, ValueError):
        return False
    return True
