"""Password derivation and verification for local credentials."""
import base64
import hashlib
import secrets


def _derive_key(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode("utf-8"), salt=salt, n=32768, r=8, p=1, dklen=64, maxmem=64 * 1024 * 1024)


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    derived = _derive_key(password, salt)
    return "scrypt$32768$8$1$" + base64.b64encode(salt).decode("ascii") + "$" + base64.b64encode(derived).decode("ascii")


def verify_password(password: str, encoded: str | None) -> bool:
    """Use the RF-001 parameters, including a dummy derivation for missing credentials."""
    valid_format = False
    salt, expected = bytes(16), bytes(64)
    if encoded is not None:
        parts = encoded.split("$", 5)
        if len(parts) == 6 and parts[:4] == ["scrypt", "32768", "8", "1"] and len(parts[4]) == 24 and len(parts[5]) == 88:
            try:
                decoded_salt = base64.b64decode(parts[4], validate=True)
                decoded_key = base64.b64decode(parts[5], validate=True)
                if (
                    len(decoded_salt) == 16 and len(decoded_key) == 64
                    and base64.b64encode(decoded_salt).decode("ascii") == parts[4]
                    and base64.b64encode(decoded_key).decode("ascii") == parts[5]
                ):
                    salt, expected = decoded_salt, decoded_key
                    valid_format = True
            except ValueError:
                pass
    try:
        matches = secrets.compare_digest(_derive_key(password, salt), expected)
    except UnicodeError:
        return False
    return valid_format and matches
