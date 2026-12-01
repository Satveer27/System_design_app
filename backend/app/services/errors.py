class GameweekNotFoundError(Exception):
    """No stored gameweek matches the request."""

    def __init__(self) -> None:
        super().__init__("Gameweek not found")
