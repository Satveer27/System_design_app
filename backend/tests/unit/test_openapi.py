from http import HTTPStatus
from typing import Any

import pytest

from app.api.openapi import (
    VALIDATION_ERROR_DESCRIPTION,
    add_csrf_header,
    describe_validation_errors,
)
from app.main import app

TAGS = {
    "accounts",
    "players",
    "clubs and fixtures",
    "insights",
    "FPL squad",
    "Plans",
    "tier lists",
    "favourites",
    "predictions",
    "health",
}


def test_each_operation_gets_its_own_csrf_header() -> None:
    schema: dict[str, Any] = {"paths": {"/api/things": {"post": {}, "delete": {}}}}

    add_csrf_header(schema)

    operations = schema["paths"]["/api/things"]
    [posted] = operations["post"]["parameters"]
    [deleted] = operations["delete"]["parameters"]
    assert posted == deleted
    assert posted is not deleted


def test_generated_validation_errors_are_described_and_declared_ones_kept() -> None:
    schema: dict[str, Any] = {
        "paths": {
            "/api/things": {
                "get": {"responses": {"200": {}}},
                "post": {"responses": {"422": {"description": "Validation Error"}}},
                "put": {"responses": {"422": {"description": "Own reason."}}},
            }
        }
    }

    describe_validation_errors(schema)

    operations = schema["paths"]["/api/things"]
    assert "422" not in operations["get"]["responses"]
    assert operations["post"]["responses"]["422"]["description"] == (
        VALIDATION_ERROR_DESCRIPTION
    )
    assert operations["put"]["responses"]["422"]["description"] == "Own reason."


def operations() -> list[tuple[str, dict[str, Any]]]:
    return [
        (f"{method.upper()} {path}", operation)
        for path, methods in app.openapi()["paths"].items()
        for method, operation in methods.items()
    ]


def test_every_summary_is_written_not_generated_from_the_function_name() -> None:
    for name, operation in operations():
        generated = operation["summary"].lower().replace(" ", "_")
        assert not operation["operationId"].startswith(f"{generated}_api_"), name


def test_every_operation_has_a_description_and_a_known_tag() -> None:
    for name, operation in operations():
        assert operation.get("description"), name
        assert operation.get("tags") and set(operation["tags"]) <= TAGS, name


def test_every_parameter_has_a_description() -> None:
    for name, operation in operations():
        for parameter in operation.get("parameters", []):
            assert parameter.get("description"), f"{name} {parameter['name']}"


def test_every_error_status_says_when_it_is_returned() -> None:
    for name, operation in operations():
        for status_code, response in operation["responses"].items():
            if int(status_code) >= 400:
                phrase = HTTPStatus(int(status_code)).phrase
                described = response["description"] not in {phrase, "Validation Error"}
                assert described, f"{name} {status_code}"


def test_every_code_field_says_that_0_means_no_image() -> None:
    schemas = app.openapi()["components"]["schemas"]

    for name in ("TableClub", "ClubRef", "ClubSummary", "PlayerSummary"):
        description = schemas[name]["properties"]["code"]["description"]
        assert "0 when the code is unknown, meaning no image" in description


def schema_422(operation: str) -> dict[str, Any]:
    response = dict(operations())[operation]["responses"]["422"]
    schema: dict[str, Any] = response["content"]["application/json"]["schema"]
    return schema


def ref(name: str) -> dict[str, str]:
    return {"$ref": f"#/components/schemas/{name}"}


@pytest.mark.parametrize(
    "operation",
    [
        "POST /api/auth/sign-up",
        "POST /api/auth/password-reset/confirm",
        "PUT /api/me/password",
    ],
)
def test_a_validation_only_422_has_the_validation_shape(operation: str) -> None:
    assert schema_422(operation) == ref("ValidationErrorResponse")


@pytest.mark.parametrize(
    "operation",
    [
        "PATCH /api/me",
        "POST /api/tier-lists",
        "PUT /api/tier-lists/{tier_list_id}",
        "PUT /api/plans/{plan_id}",
    ],
)
def test_a_422_a_service_can_also_answer_has_both_shapes(operation: str) -> None:
    assert schema_422(operation)["anyOf"] == [
        ref("ErrorResponse"),
        ref("ValidationErrorResponse"),
    ]


def test_the_validation_shape_matches_the_validation_answer() -> None:
    schemas = app.openapi()["components"]["schemas"]

    assert schemas["ValidationErrorResponse"]["required"] == ["detail"]
    assert schemas["ValidationProblem"]["required"] == ["loc", "msg", "type"]
