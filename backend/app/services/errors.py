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


class TierListNotFoundError(Exception):
    """No tier list of the current user matches the request."""

    def __init__(self) -> None:
        super().__init__("Tier list not found")


class SharedTierListNotFoundError(Exception):
    """No tier list is shared under the token."""

    def __init__(self) -> None:
        super().__init__("Shared tier list not found")


class PlayerNotFoundError(Exception):
    """No stored player matches the request."""

    def __init__(self) -> None:
        super().__init__("Player not found")


class ClubNotFoundError(Exception):
    """No stored club matches the request."""

    def __init__(self) -> None:
        super().__init__("Club not found")


class TierListLimitError(Exception):
    """The user already has the most tier lists allowed."""

    def __init__(self) -> None:
        super().__init__("You already have twenty tier lists")


class NoFplTeamLinkedError(Exception):
    """The user has not linked an FPL team ID."""

    def __init__(self) -> None:
        super().__init__("No FPL team ID linked")


class FplUnreachableError(Exception):
    """FPL could not be reached or sent an unusable response."""

    def __init__(self) -> None:
        super().__init__("FPL is not reachable right now")


class ImportedSquadNotFoundError(Exception):
    """The user has no imported squad for the gameweek."""

    def __init__(self) -> None:
        super().__init__("No imported squad for this gameweek")


class FplTeamNotFoundError(Exception):
    """FPL has no team with the linked ID."""

    def __init__(self) -> None:
        super().__init__("FPL has no team with the linked ID, check it on your account")


class PlayerDataOutOfDateError(Exception):
    """The squad has players that are not in the stored player data."""

    def __init__(self) -> None:
        super().__init__("Unable to load your squad: our player data is out of date")


class ImportCooldownError(Exception):
    """The last import failed a moment ago."""

    def __init__(self) -> None:
        super().__init__("Wait a few seconds before importing again")


class ImportLimitError(Exception):
    """All users together have imported the most squads allowed in a minute."""

    def __init__(self) -> None:
        super().__init__(
            "Too many squads are being imported right now, try again in a minute"
        )


class UnknownFplTeamError(Exception):
    """FPL has no team with the given ID."""

    def __init__(self) -> None:
        super().__init__("FPL has no team with this ID")
