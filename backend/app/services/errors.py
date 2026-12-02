class NotFoundError(Exception):
    """A requested record does not exist."""


class GameweekNotFoundError(NotFoundError):
    """No stored gameweek matches the request."""

    def __init__(self) -> None:
        super().__init__("Gameweek not found")


class PlayerNotFoundError(NotFoundError):
    """No stored player matches the request."""

    def __init__(self) -> None:
        super().__init__("Player not found")
