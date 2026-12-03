from urllib.parse import urlencode

from app.config import AuthSettings


def verify_link(settings: AuthSettings, token: str) -> str:
    """The API link that verifies an account's email address and signs it in."""
    base = settings.api_url.rstrip("/")
    return f"{base}/api/auth/verify-email?{urlencode({'token': token})}"


def reset_link(settings: AuthSettings, token: str) -> str:
    """The site page where a person chooses a new password."""
    base = settings.site_url.rstrip("/")
    return f"{base}/reset-password?{urlencode({'token': token})}"
