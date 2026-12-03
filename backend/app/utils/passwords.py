import re
import secrets
import string
from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerifyMismatchError

_HASHER = PasswordHasher(
    time_cost=2,
    memory_cost=65536,
    parallelism=1,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)

SPECIAL_CHARS_RE = re.compile(r"[^A-Za-z0-9]")


def hash_password(plain_password: str) -> str:
    """Hash a password with Argon2id."""
    if not plain_password:
        raise ValueError("Password cannot be empty.")
    return _HASHER.hash(plain_password)


def verify_password(password_hash: str, plain_password: str) -> bool:
    """Verify plaintext password against stored Argon2id hash."""
    if not password_hash or not plain_password:
        return False
    try:
        return _HASHER.verify(password_hash, plain_password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def needs_rehash(password_hash: str) -> bool:
    try:
        return _HASHER.check_needs_rehash(password_hash)
    except InvalidHashError:
        return True


def validate_password_strength(password: str, min_length: int = 8) -> tuple[bool, str | None]:
    """Validate strong password rules for user-chosen passwords."""
    if not password or len(password) < min_length:
        return False, f"Password must be at least {min_length} characters long."
    if not any(ch.isalpha() for ch in password):
        return False, "Password must contain at least one letter."
    if not any(ch.isdigit() for ch in password):
        return False, "Password must contain at least one digit."
    if any(ch.isspace() for ch in password):
        return False, "Password must not contain whitespace."
    return True, None


def generate_secure_temp_password(length: int = 12) -> str:
    """Generate a cryptographically secure random temporary password."""
    letters = string.ascii_uppercase + string.ascii_lowercase
    digits = string.digits
    specials = "@#$%!"
    chars = [
        secrets.choice(string.ascii_uppercase),
        secrets.choice(string.ascii_lowercase),
        secrets.choice(digits),
        secrets.choice(specials),
    ]
    pool = letters + digits + specials
    chars.extend(secrets.choice(pool) for _ in range(max(length - 4, 4)))
    secrets.SystemRandom().shuffle(chars)
    return "".join(chars)


def generate_customer_initial_password(full_name: str, whatsapp_number: str) -> str:
    """
    Generate customer initial password per business rule:
    First 4 uppercase ASCII letters of customer's name + first 2 digits of WhatsApp number.
    Example: 'Rahul Kumar' + '9876543210' -> 'RAHU98'.
    Falls back safely to a secure random temporary password when letters (<4) or digits (<2)
    cannot satisfy the deterministic rule.
    """
    letters_only = "".join(ch for ch in (full_name or "") if ch.isascii() and ch.isalpha()).upper()
    digits_only = "".join(ch for ch in (whatsapp_number or "") if ch.isdigit())

    if len(letters_only) >= 4 and len(digits_only) >= 2:
        candidate = f"{letters_only[:4]}{digits_only[:2]}"
        if len(candidate) == 6 and candidate[:4].isalpha() and candidate[4:].isdigit():
            return candidate

    return generate_secure_temp_password(10)
