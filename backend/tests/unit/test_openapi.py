from typing import Any

from app.api.openapi import add_csrf_header


def test_each_operation_gets_its_own_csrf_header() -> None:
    schema: dict[str, Any] = {"paths": {"/api/things": {"post": {}, "delete": {}}}}

    add_csrf_header(schema)

    operations = schema["paths"]["/api/things"]
    [posted] = operations["post"]["parameters"]
    [deleted] = operations["delete"]["parameters"]
    assert posted == deleted
    assert posted is not deleted
