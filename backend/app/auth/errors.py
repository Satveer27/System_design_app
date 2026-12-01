class AuthError(Exception):
    """A request was refused; the message is shown to the client."""


class InvalidReturnToError(AuthError):
    def __init__(self) -> None:
        super().__init__("return_to must be a path on this site")


class SignInError(AuthError):
    """The sign-in attempt cannot be accepted."""


class GoogleError(AuthError):
    def __init__(self) -> None:
        super().__init__("Google sign-in failed, try again")


class CsrfError(AuthError):
    def __init__(self) -> None:
        super().__init__("Missing or invalid CSRF token")


class RateLimitError(AuthError):
    def __init__(self) -> None:
        super().__init__("Too many requests, try again later")
