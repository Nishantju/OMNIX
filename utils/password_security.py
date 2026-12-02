import hashlib
import hmac
import secrets


# ============================================================
# PASSWORD SECURITY CONFIGURATION
# ============================================================

HASH_ALGORITHM = "sha256"

HASH_ITERATIONS = 600_000

SALT_LENGTH = 16

MIN_PASSWORD_LENGTH = 12

MAX_PASSWORD_LENGTH = 128


# ============================================================
# PASSWORD VALIDATION
# ============================================================

def validate_password(password):

    if not isinstance(password, str):
        raise ValueError("Password must be a string.")

    if not password.strip():
        raise ValueError("Password cannot be empty.")

    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(
            f"Password must contain at least "
            f"{MIN_PASSWORD_LENGTH} characters."
        )

    if len(password) > MAX_PASSWORD_LENGTH:
        raise ValueError(
            f"Password cannot exceed "
            f"{MAX_PASSWORD_LENGTH} characters."
        )

    return True


# ============================================================
# PASSWORD HASHING
# ============================================================

def hash_password(password):
    """
    Generate a secure PBKDF2-HMAC-SHA256 password hash.

    Stored format:

    algorithm$iterations$salt$digest
    """

    validate_password(password)

    salt = secrets.token_bytes(SALT_LENGTH)

    password_hash = hashlib.pbkdf2_hmac(
        HASH_ALGORITHM,
        password.encode("utf-8"),
        salt,
        HASH_ITERATIONS
    )

    return (
        f"pbkdf2_sha256$"
        f"{HASH_ITERATIONS}$"
        f"{salt.hex()}$"
        f"{password_hash.hex()}"
    )


# ============================================================
# PASSWORD VERIFICATION
# ============================================================

def verify_password(password, stored_hash):
    """
    Verify a password against its stored PBKDF2 hash.

    Returns True for a correct password.
    Returns False for an incorrect password or invalid hash.
    """

    if not isinstance(password, str):
        return False

    if not isinstance(stored_hash, str):
        return False

    try:

        parts = stored_hash.split("$")

        if len(parts) != 4:
            return False

        algorithm, iterations, salt_hex, digest_hex = parts

        if algorithm != "pbkdf2_sha256":
            return False

        iterations = int(iterations)

        # Reject unexpected or unsafe iteration values.
        if not 600_000 <= iterations <= 2_000_000:
            return False

        salt = bytes.fromhex(salt_hex)

        expected_digest = bytes.fromhex(digest_hex)

        if len(salt) != SALT_LENGTH:
            return False

        if len(expected_digest) != 32:
            return False

        calculated_digest = hashlib.pbkdf2_hmac(
            HASH_ALGORITHM,
            password.encode("utf-8"),
            salt,
            iterations
        )

        return hmac.compare_digest(
            calculated_digest,
            expected_digest
        )

    except (ValueError, TypeError, OverflowError):
        return False
