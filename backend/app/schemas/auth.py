from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class GoogleAuthRequest(BaseModel):
    credential: str = Field(
        min_length=1,
        max_length=8192,
        description="The ID token credential returned by Google Identity Services.",
    )

    @field_validator("credential")
    @classmethod
    def credential_must_not_be_blank(cls, value: str) -> str:
        credential = value.strip()
        if not credential:
            raise ValueError("credential must not be blank")
        return credential


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str
    avatar_url: str | None
    provider: str
    role: str
    created_at: datetime


class GoogleAuthResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    is_new_user: bool
    user: UserOut
