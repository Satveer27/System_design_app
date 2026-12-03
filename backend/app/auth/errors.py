class AuthError(Exception):
    """A request was refused."""


class InvalidReturnToError(AuthError):
    def __init__(self) -> None:
        super().__init__("return_to must be a path on this site")


class SignInError(AuthError):
    """A failed Google sign-in. `code` tells the sign-in page what to show."""

    code = "google_failed"


class EmailInUseError(SignInError):
    code = "email_in_use"

    def __init__(self) -> None:
        super().__init__("This email belongs to another account")


class InvalidLinkError(SignInError):
    code = "link_invalid"

    def __init__(self) -> None:
        super().__init__("This link is invalid or has expired")


class GoogleError(SignInError):
    def __init__(self) -> None:
        super().__init__("Google sign-in failed, try again")


class InvalidCredentialsError(AuthError):
    def __init__(self) -> None:
        super().__init__("Incorrect email or password")


class AccountExistsError(AuthError):
    def __init__(self) -> None:
        super().__init__("An account with this email already exists")


class EmailNotVerifiedError(AuthError):
    def __init__(self) -> None:
        super().__init__("Confirm your email address before signing in")


class WrongCurrentPasswordError(InvalidCredentialsError):
    def __init__(self) -> None:
        AuthError.__init__(self, "Current password is incorrect")


class InvalidResetLinkError(AuthError):
    def __init__(self) -> None:
        super().__init__("This reset link is invalid or has expired")


class CsrfError(AuthError):
    def __init__(self) -> None:
        super().__init__("Missing or invalid CSRF token")


class RateLimitError(AuthError):
    def __init__(self) -> None:
        super().__init__("Too many requests, try again later")


class NotSignedInError(AuthError):
    def __init__(self) -> None:
        super().__init__("Sign in to continue")
