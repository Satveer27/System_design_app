import asyncio

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

hasher = PasswordHasher()
UNUSED_HASH = hasher.hash("password for addresses without an account")


async def hash_password(password: str) -> str:
    return await asyncio.to_thread(hasher.hash, password)


async def verify_password(password_hash: str | None, password: str) -> bool:
    """Checks the password. A missing hash is checked against an unused one, so the
    time taken does not show whether the address has a password."""
    try:
        await asyncio.to_thread(hasher.verify, password_hash or UNUSED_HASH, password)
    except (VerifyMismatchError, InvalidHashError):
        return False
    return password_hash is not None
