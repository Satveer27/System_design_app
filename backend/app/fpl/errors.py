from datetime import timedelta


class FplError(Exception):
    """FPL data could not be used."""


class FplRequestError(FplError):
    """FPL could not be reached or did not answer with 200."""


class FplRateLimitError(FplRequestError):
    """FPL answered 429. Requests should wait for `retry_after`."""

    def __init__(self, message: str, retry_after: timedelta) -> None:
        super().__init__(message)
        self.retry_after = retry_after


class FplShapeError(FplError):
    """An FPL response does not have the expected fields."""
