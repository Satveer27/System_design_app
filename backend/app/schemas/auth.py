from typing import Annotated, Self

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

from app.auth.passwords import MAX_PASSWORD_BYTES


def fits_in_bytes(password: str) -> str:
    if len(password.encode()) > MAX_PASSWORD_BYTES:
        raise ValueError(f"Password must be at most {MAX_PASSWORD_BYTES} bytes")
    return password


NewPassword = Annotated[
    str,
    Field(min_length=10, max_length=MAX_PASSWORD_BYTES),
    AfterValidator(fits_in_bytes),
]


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


class MeUpdate(BaseModel):
    username: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_]{3,20}$")
    fpl_team_id: int | None = Field(default=None, ge=1, le=2**31 - 1)

    @model_validator(mode="after")
    def username_is_not_null(self) -> Self:
        if "username" in self.model_fields_set and self.username is None:
            raise ValueError("username cannot be null")
        return self
