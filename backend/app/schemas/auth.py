from pydantic import BaseModel, ConfigDict


class User(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    username: str | None
    fpl_team_id: int | None


class SessionResponse(BaseModel):
    user: User | None
    csrf_token: str
