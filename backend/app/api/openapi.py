from typing import Any

from fastapi import FastAPI

from app.auth.dependencies import CSRF_HEADER, SAFE_METHODS

VALIDATION_ERROR_DESCRIPTION = (
    "A parameter or the request body is missing, malformed or outside its limits."
)
CSRF_PARAMETER = {
    "name": CSRF_HEADER,
    "in": "header",
    "required": True,
    "description": "The CSRF token from GET /api/session.",
    "schema": {"type": "string"},
}


class ApiWithCsrfHeader(FastAPI):
    """Lists the CSRF header on every state-changing operation in the schema."""

    def openapi(self) -> dict[str, Any]:
        cached = self.openapi_schema
        schema = super().openapi()
        if schema is not cached:
            add_csrf_header(schema)
            describe_validation_errors(schema)
        return schema


def add_csrf_header(schema: dict[str, Any]) -> None:
    for path in schema["paths"].values():
        for method, operation in path.items():
            if method.upper() not in SAFE_METHODS:
                operation.setdefault("parameters", []).append(dict(CSRF_PARAMETER))


def describe_validation_errors(schema: dict[str, Any]) -> None:
    for path in schema["paths"].values():
        for operation in path.values():
            response = operation["responses"].get("422")
            if response and response["description"] == "Validation Error":
                response["description"] = VALIDATION_ERROR_DESCRIPTION
