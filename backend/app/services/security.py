from datetime import datetime, timedelta, timezone

from jose import JWTError, jwt

from app.config import Settings, get_settings

ACCESS_TOKEN_TYPE = "access"


class TokenError(Exception):
    """The access token is missing, invalid, expired, or not an access token."""


def create_access_token(user, settings: Settings | None = None) -> tuple[str, int]:
    """Return a signed JWT access token and its lifetime in seconds."""
    settings = settings or get_settings()
    now = datetime.now(timezone.utc)
    expires_in = settings.jwt_access_token_expire_minutes * 60
    payload = {
        "sub": str(user.id),
        "email": user.email,
        "name": user.name,
        "role": user.role,
        "type": ACCESS_TOKEN_TYPE,
        "iat": now,
        "exp": now + timedelta(seconds=expires_in),
    }
    token = jwt.encode(
        payload,
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )
    return token, expires_in


def decode_access_token(token: str, settings: Settings | None = None) -> int:
    """Validate an access token and return the user id from its subject."""
    settings = settings or get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
            options={
                "require_exp": True,
                "require_iat": True,
                "require_sub": True,
            },
        )
    except JWTError as exc:
        raise TokenError("Invalid or expired access token") from exc

    if payload.get("type") != ACCESS_TOKEN_TYPE:
        raise TokenError("Token is not an access token")

    subject = payload.get("sub")
    if not isinstance(subject, str) or not subject.isdigit():
        raise TokenError("Access token has an invalid subject")

    user_id = int(subject)
    if user_id <= 0:
        raise TokenError("Access token has an invalid subject")
    return user_id
