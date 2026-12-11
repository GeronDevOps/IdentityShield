import secrets

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

PASSWORDS = PasswordHasher(time_cost=3, memory_cost=65_536, parallelism=2)
DUMMY_HASH = PASSWORDS.hash(secrets.token_urlsafe(32))


def verify_password(encoded: str | None, password: str) -> bool:
    try:
        verified = PASSWORDS.verify(encoded or DUMMY_HASH, password)
    except (VerificationError, InvalidHashError):
        return False
    return encoded is not None and verified
