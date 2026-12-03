import hashlib
import secrets

TOKEN_BYTES = 32


def new_token() -> str:
    return secrets.token_urlsafe(TOKEN_BYTES)


def tokens_match(received: str, expected: str) -> bool:
    """Compares in constant time."""
    return secrets.compare_digest(received.encode(), expected.encode())


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()
