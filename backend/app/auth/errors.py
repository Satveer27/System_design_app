class AuthError(Exception):
    """A request was refused."""

    code: str


class InvalidReturnToError(AuthError):
    code = "invalid_return_to"

    def __init__(self) -> None:
        super().__init__("return_to must be a path on this site")


class InvalidLinkError(AuthError):
    """A verification link that cannot be used. `code` tells the sign-in page what
    to show."""

    code = "link_invalid"

    def __init__(self) -> None:
        super().__init__("This link is invalid or has expired")


class InvalidCredentialsError(AuthError):
    code = "invalid_credentials"

    def __init__(self, message: str = "Incorrect email or password") -> None:
        super().__init__(message)


class AccountExistsError(AuthError):
    code = "account_exists"

    def __init__(self) -> None:
        super().__init__("An account with this email already exists")


class UsernameTakenError(AuthError):
    code = "username_taken"

    def __init__(self) -> None:
        super().__init__("Username taken")


class EmailNotVerifiedError(AuthError):
    code = "email_not_verified"

    def __init__(self) -> None:
        super().__init__("Confirm your email address before signing in")


class WrongCurrentPasswordError(InvalidCredentialsError):
    code = "wrong_current_password"

    def __init__(self) -> None:
        super().__init__("Current password is incorrect")


class InvalidResetLinkError(AuthError):
    code = "invalid_reset_link"

    def __init__(self) -> None:
        super().__init__("This reset link is invalid or has expired")


class CsrfError(AuthError):
    code = "csrf_rejected"

    def __init__(self) -> None:
        super().__init__("Missing or invalid CSRF token")


class RateLimitError(AuthError):
    code = "rate_limited"

    def __init__(self) -> None:
        super().__init__("Too many requests, try again later")


class NotSignedInError(AuthError):
    code = "not_signed_in"

    def __init__(self) -> None:
        super().__init__("Sign in to continue")
