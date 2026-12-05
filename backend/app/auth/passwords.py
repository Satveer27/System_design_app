import asyncio

import bcrypt

MAX_PASSWORD_BYTES = 72
UNUSED_HASH = bcrypt.hashpw(
    b"password for addresses without an account", bcrypt.gensalt()
)


async def hash_password(password: str) -> str:
    hashed = await asyncio.to_thread(bcrypt.hashpw, password.encode(), bcrypt.gensalt())
    return hashed.decode()


async def verify_password(password_hash: str | None, password: str) -> bool:
    """Checks the password. A missing hash is checked against an unused one and
    fails. A password over 72 bytes or a hash that is not bcrypt fails."""
    secret = password.encode()
    if len(secret) > MAX_PASSWORD_BYTES:
        return False
    stored = password_hash.encode() if password_hash else UNUSED_HASH
    try:
        matches = await asyncio.to_thread(bcrypt.checkpw, secret, stored)
    except ValueError:
        return False
    return matches and password_hash is not None
