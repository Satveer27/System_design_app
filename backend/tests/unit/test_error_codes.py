import json

import pytest
from fastapi import Request

from app.api.errors import (
    SERVICE_STATUS_CODES,
    STATUS_CODES,
    handle_auth_error,
    handle_service_error,
)
from app.auth import errors as auth
from app.main import app
from app.services import errors as services

AUTH_CODES: dict[type[auth.AuthError], str] = {
    auth.InvalidReturnToError: "invalid_return_to",
    auth.InvalidResetLinkError: "invalid_reset_link",
    auth.WrongCurrentPasswordError: "wrong_current_password",
    auth.InvalidCredentialsError: "invalid_credentials",
    auth.CsrfError: "csrf_rejected",
    auth.EmailNotVerifiedError: "email_not_verified",
    auth.NotSignedInError: "not_signed_in",
    auth.AccountExistsError: "account_exists",
    auth.UsernameTakenError: "username_taken",
    auth.RateLimitError: "rate_limited",
}

SERVICE_CODES: dict[type[services.ServiceError], str] = {
    services.GameweekNotFoundError: "gameweek_not_found",
    services.PlanNotFoundError: "plan_not_found",
    services.ImportedSquadNotFoundError: "imported_squad_not_found",
    services.SharedTierListNotFoundError: "shared_tier_list_not_found",
    services.TierListNotFoundError: "tier_list_not_found",
    services.PlayerNotFoundError: "player_not_found",
    services.ClubNotFoundError: "club_not_found",
    services.NoPredictionsError: "no_predictions",
    services.PlanLimitError: "plan_limit_reached",
    services.NoFplTeamLinkedError: "no_fpl_team_linked",
    services.FplTeamNotFoundError: "linked_fpl_team_not_found",
    services.FplUnreachableError: "fpl_unreachable",
    services.UnknownFplTeamError: "unknown_fpl_team_id",
    services.PlayerDataOutOfDateError: "player_data_out_of_date",
    services.ImportCooldownError: "import_cooldown",
    services.ImportLimitError: "import_limit_reached",
    services.TierListLimitError: "tier_list_limit_reached",
    services.UnknownPlayersError: "unknown_players",
}

REQUEST = Request({"type": "http"})


def test_every_handled_error_has_its_own_code() -> None:
    assert AUTH_CODES.keys() == STATUS_CODES.keys()
    assert SERVICE_CODES.keys() == SERVICE_STATUS_CODES.keys()
    codes = [*AUTH_CODES.values(), *SERVICE_CODES.values()]
    assert len(codes) == len(set(codes))


@pytest.mark.parametrize(("error_type", "code"), AUTH_CODES.items())
async def test_auth_error_answers_with_its_sentence_and_code(
    error_type: type[auth.AuthError], code: str
) -> None:
    error = error_type()

    response = await handle_auth_error(REQUEST, error)

    assert json.loads(bytes(response.body)) == {"detail": str(error), "code": code}


@pytest.mark.parametrize(("error_type", "code"), SERVICE_CODES.items())
async def test_service_error_answers_with_its_sentence_and_code(
    error_type: type[services.ServiceError], code: str
) -> None:
    error = error_type()

    response = await handle_service_error(REQUEST, error)

    assert json.loads(bytes(response.body)) == {"detail": str(error), "code": code}


def test_openapi_error_response_requires_detail_and_code() -> None:
    schema = app.openapi()["components"]["schemas"]["ErrorResponse"]

    assert schema["required"] == ["detail", "code"]
    assert schema["properties"]["code"]["type"] == "string"
