class ServiceError(Exception):
    """A service refused a request."""

    code: str


class GameweekNotFoundError(ServiceError):
    """No stored gameweek matches the request."""

    code = "gameweek_not_found"

    def __init__(self) -> None:
        super().__init__("Gameweek not found")


class PlanNotFoundError(ServiceError):
    """No Plan of the current user matches the request."""

    code = "plan_not_found"

    def __init__(self) -> None:
        super().__init__("Plan not found")


class PlanLimitError(ServiceError):
    """The user already has the most Plans allowed for the gameweek."""

    code = "plan_limit_reached"

    def __init__(self) -> None:
        super().__init__("You already have five Plans for this gameweek")


class UnknownPlayersError(ServiceError):
    """A request names players that are not stored."""

    code = "unknown_players"

    def __init__(self) -> None:
        super().__init__("Unknown players")


class TierListNotFoundError(ServiceError):
    """No tier list of the current user matches the request."""

    code = "tier_list_not_found"

    def __init__(self) -> None:
        super().__init__("Tier list not found")


class SharedTierListNotFoundError(ServiceError):
    """No tier list is shared under the token."""

    code = "shared_tier_list_not_found"

    def __init__(self) -> None:
        super().__init__("Shared tier list not found")


class PlayerNotFoundError(ServiceError):
    """No stored player matches the request."""

    code = "player_not_found"

    def __init__(self) -> None:
        super().__init__("Player not found")


class ClubNotFoundError(ServiceError):
    """No stored club matches the request."""

    code = "club_not_found"

    def __init__(self) -> None:
        super().__init__("Club not found")


class TierListLimitError(ServiceError):
    """The user already has the most tier lists allowed."""

    code = "tier_list_limit_reached"

    def __init__(self) -> None:
        super().__init__("You already have twenty tier lists")


class NoFplTeamLinkedError(ServiceError):
    """The user has not linked an FPL team ID."""

    code = "no_fpl_team_linked"

    def __init__(self) -> None:
        super().__init__("No FPL team ID linked")


class FplUnreachableError(ServiceError):
    """FPL could not be reached or sent an unusable response."""

    code = "fpl_unreachable"

    def __init__(self) -> None:
        super().__init__("FPL is not reachable right now")


class ImportedSquadNotFoundError(ServiceError):
    """The user has no imported squad for the gameweek."""

    code = "imported_squad_not_found"

    def __init__(self) -> None:
        super().__init__("No imported squad for this gameweek")


class FplTeamNotFoundError(ServiceError):
    """FPL has no team with the linked ID."""

    code = "linked_fpl_team_not_found"

    def __init__(self) -> None:
        super().__init__("FPL has no team with the linked ID, check it on your account")


class PlayerDataOutOfDateError(ServiceError):
    """The squad has players that are not in the stored player data."""

    code = "player_data_out_of_date"

    def __init__(self) -> None:
        super().__init__("Unable to load your squad: our player data is out of date")


class ImportCooldownError(ServiceError):
    """The last import failed a moment ago."""

    code = "import_cooldown"

    def __init__(self) -> None:
        super().__init__("Wait a few seconds before importing again")


class ImportLimitError(ServiceError):
    """All users together have imported the most squads allowed in a minute."""

    code = "import_limit_reached"

    def __init__(self) -> None:
        super().__init__(
            "Too many squads are being imported right now, try again in a minute"
        )


class UnknownFplTeamError(ServiceError):
    """FPL has no team with the given ID."""

    code = "unknown_fpl_team_id"

    def __init__(self) -> None:
        super().__init__("FPL has no team with this ID")


class NoPredictionsError(ServiceError):
    """No stored prediction matches the request."""

    code = "no_predictions"

    def __init__(self) -> None:
        super().__init__("No predictions yet")
