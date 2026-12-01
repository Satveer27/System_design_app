from itsdangerous import BadData, URLSafeTimedSerializer
from pydantic import BaseModel, Field

from app.auth.tokens import new_token

VISITOR_LIFETIME_SECONDS = 2 * 60 * 60


class PendingSignIn(BaseModel):
    """A Google sign-in that has started and not yet returned."""

    state: str = Field(default_factory=new_token)
    return_to: str


class VisitorData(BaseModel):
    csrf_token: str = Field(default_factory=new_token)
    pending_sign_in: PendingSignIn | None = None


class VisitorSigner:
    """Turns visitor data into a signed, timestamped cookie value and back.

    The value is readable by the browser that holds it, and cannot be altered.
    """

    def __init__(self, secret: str) -> None:
        self.serializer = URLSafeTimedSerializer(secret, salt="visitor")

    def sign(self, visitor: VisitorData) -> str:
        return str(self.serializer.dumps(visitor.model_dump()))

    def read(self, value: str) -> VisitorData | None:
        """None if the value was altered, wrongly signed or has expired."""
        try:
            data = self.serializer.loads(value, max_age=VISITOR_LIFETIME_SECONDS)
        except BadData:
            return None
        return VisitorData.model_validate(data)
