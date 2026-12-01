import hashlib
import hmac
import secrets

try:
    import bcrypt
except ImportError:  # pragma: no cover
    bcrypt = None

# scrypt is in the standard library, salted and slow on purpose, so no extra dependency is needed
SCRYPT_PARAMS = {"n": 2**14, "r": 8, "p": 1}


def hash_password(password):
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode("utf-8"), salt=salt, **SCRYPT_PARAMS)
    return f"scrypt${salt.hex()}${digest.hex()}"


def verify_password(password, stored_hash):
    if stored_hash.startswith("scrypt$"):
        _, salt_hex, digest_hex = stored_hash.split("$")
        candidate = hashlib.scrypt(password.encode("utf-8"), salt=bytes.fromhex(salt_hex), **SCRYPT_PARAMS)
        return hmac.compare_digest(candidate.hex(), digest_hex)
    if stored_hash.startswith("sha256$"):
        # unsalted hashes written by older versions; still accepted so existing accounts can log in
        digest = hashlib.sha256(password.encode("utf-8")).hexdigest()
        return hmac.compare_digest(stored_hash, f"sha256${digest}")
    if bcrypt:
        return bcrypt.checkpw(password.encode("utf-8"), stored_hash.encode("utf-8"))
    return False
