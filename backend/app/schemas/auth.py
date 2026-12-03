from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

NewPassword = Annotated[str, Field(min_length=10, max_length=128)]


class User(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    username: str | None
    fpl_team_id: int | None


class SignUpRequest(BaseModel):
    email: str = Field(max_length=254)
    password: NewPassword
    username: str = Field(pattern=r"^[A-Za-z0-9_]{3,20}$")
    return_to: str = "/"


class ResendVerificationRequest(BaseModel):
    email: str = Field(max_length=254)
    return_to: str = "/"


class PasswordSignInRequest(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=128)


class PasswordResetRequest(BaseModel):
    email: str = Field(max_length=254)


class PasswordResetConfirmRequest(BaseModel):
    token: str = Field(max_length=200)
    password: NewPassword


class SetPasswordRequest(BaseModel):
    current_password: str = Field(max_length=128)
    password: NewPassword


class SessionResponse(BaseModel):
    user: User | None
    csrf_token: str
