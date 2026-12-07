from pydantic import BaseModel, Field


class ErrorResponse(BaseModel):
    detail: str
    code: str = Field(description="Identifies the refusal, in snake_case.")
