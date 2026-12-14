"""RS256 signature of a Registry partner message (farmer-registry docs/imported-records-intake.md).

The registry verifies `signature`, a JWT signed with the private key whose public half
Partner Management holds for the sender:

* header: alg RS256, kid = the key id registered in Partner Management
* claims: iss = header.sender_id, iat, exp (exp - iat at most 300 s), message_id = header.message_id,
  body_sha256 = hex SHA-256 of `message` serialized with sorted keys and no spaces

Built with `cryptography` (already installed), so no JWT library is needed.
"""
import base64
import hashlib
import json
import time

# The registry refuses a signature that lives longer than 300 seconds; sign each send.
LIFETIME_SECONDS = 240
# Signed a little in the past, so a registry clock slightly behind still accepts it.
CLOCK_SKEW_SECONDS = 30


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def body_sha256(message) -> str:
    """Hex SHA-256 of `message` as the registry serializes it."""
    canonical = json.dumps(message, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(canonical.encode()).hexdigest()


def sign_message(private_key_pem: str, key_id: str, sender_id: str, message_id: str, message, now=None) -> str:
    """The RS256 JWT for one message."""
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding, rsa

    if not private_key_pem or not key_id:
        raise ValueError("The partner private key and key id are not configured")
    key = serialization.load_pem_private_key(private_key_pem.strip().encode(), password=None)
    if not isinstance(key, rsa.RSAPrivateKey):
        raise ValueError("The partner private key must be an RSA key")
    issued = int(now if now is not None else time.time()) - CLOCK_SKEW_SECONDS
    header = {"alg": "RS256", "typ": "JWT", "kid": key_id}
    claims = {
        "iss": sender_id,
        "iat": issued,
        "exp": issued + LIFETIME_SECONDS,
        "message_id": message_id,
        "body_sha256": body_sha256(message),
    }
    signing_input = ".".join(
        _b64url(json.dumps(part, separators=(",", ":")).encode()) for part in (header, claims)
    )
    signature = key.sign(signing_input.encode("ascii"), padding.PKCS1v15(), hashes.SHA256())
    return f"{signing_input}.{_b64url(signature)}"
