from http import HTTPStatus
from typing import Any

from app.api.openapi import add_csrf_header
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
