from pydantic import BaseModel, ConfigDict, Field


class User(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    username: str | None
    fpl_team_id: int | None


class EmailLinkRequest(BaseModel):
    email: str = Field(max_length=254)
    return_to: str = "/"


class SessionResponse(BaseModel):
    user: User | None
    csrf_token: str
