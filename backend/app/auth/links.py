from urllib.parse import urlencode

from app.config import AuthSettings


def verify_link(settings: AuthSettings, token: str) -> str:
    """The API link that signs a person in, or finishes their sign-up."""
    base = settings.api_url.rstrip("/")
    return f"{base}/api/auth/email-link/verify?{urlencode({'token': token})}"


def reset_link(settings: AuthSettings, token: str) -> str:
    """The site page where a person chooses a new password."""
    base = settings.site_url.rstrip("/")
    return f"{base}/reset-password?{urlencode({'token': token})}"
