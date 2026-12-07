from pydantic import BaseModel, Field


class ErrorResponse(BaseModel):
    detail: str
    code: str = Field(description="Identifies the refusal, in snake_case.")


class ValidationProblem(BaseModel):
    loc: list[str | int]
    msg: str
    type: str


class ValidationErrorResponse(BaseModel):
    detail: list[ValidationProblem]
