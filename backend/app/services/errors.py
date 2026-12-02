class GameweekNotFoundError(Exception):
    """No stored gameweek matches the request."""

    def __init__(self) -> None:
        super().__init__("Gameweek not found")


class PlanNotFoundError(Exception):
    """No Plan of the current user matches the request."""

    def __init__(self) -> None:
        super().__init__("Plan not found")


class PlanLimitError(Exception):
    """The user already has the most Plans allowed for the gameweek."""

    def __init__(self) -> None:
        super().__init__("You already have five Plans for this gameweek")


class UnknownPlayersError(Exception):
    """A request names players that are not stored."""

    def __init__(self) -> None:
        super().__init__("Unknown players")


class PlayerNotFoundError(Exception):
    """No stored player matches the request."""

    def __init__(self) -> None:
        super().__init__("Player not found")
