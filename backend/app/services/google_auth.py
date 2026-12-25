from dataclasses import dataclass

from google.auth import exceptions as google_auth_exceptions
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token

from app.config import Settings, get_settings

GOOGLE_ISSUERS = ("accounts.google.com", "https://accounts.google.com")

# Google stamps `iat` with Google's clock. A small leeway keeps freshly issued
# tokens valid when the backend machine's clock drifts a little behind Google.
GOOGLE_TOKEN_CLOCK_SKEW_SECONDS = 120


class GoogleTokenError(Exception):
    """The Google credential is invalid, expired, or lacks required claims."""


class GoogleVerificationUnavailableError(Exception):
    """Google's signing keys could not be reached or the client ID is missing."""


@dataclass(frozen=True)
class GoogleIdentity:
    google_id: str
    email: str
    name: str
    avatar_url: str | None


def _clean_optional_text(value: object, max_length: int) -> str | None:
    if not isinstance(value, str):
        return None
    cleaned = value.strip()
    return cleaned[:max_length] if cleaned else None


def verify_google_token(
    credential: str, settings: Settings | None = None
) -> GoogleIdentity:
    settings = settings or get_settings()

    if not settings.google_client_id:
        raise GoogleVerificationUnavailableError("Google client ID is not configured")
    if not isinstance(credential, str) or not credential.strip():
        raise GoogleTokenError("Google credential is missing")

    try:
        claims = id_token.verify_oauth2_token(
            credential.strip(),
            google_requests.Request(),
            settings.google_client_id,
            clock_skew_in_seconds=GOOGLE_TOKEN_CLOCK_SKEW_SECONDS,
        )
    except google_auth_exceptions.TransportError as exc:
        raise GoogleVerificationUnavailableError(
            "Google signing keys could not be reached"
        ) from exc
    except (ValueError, google_auth_exceptions.GoogleAuthError) as exc:
        raise GoogleTokenError("Invalid or expired Google credential") from exc

    if claims.get("iss") not in GOOGLE_ISSUERS:
        raise GoogleTokenError("Google credential has an unexpected issuer")
    if claims.get("email_verified") is not True:
        raise GoogleTokenError("Google account email is not verified")

    google_id = claims.get("sub")
    email = claims.get("email")
    if not isinstance(google_id, str) or not google_id.strip():
        raise GoogleTokenError("Google credential is missing a subject")
    if not isinstance(email, str) or not email.strip():
        raise GoogleTokenError("Google credential is missing an email")

    email = email.strip().lower()
    if len(email) > 255 or len(google_id.strip()) > 255:
        raise GoogleTokenError("Google credential contains an oversized claim")

    name = _clean_optional_text(claims.get("name"), 150)
    if name is None:
        name = email.split("@", 1)[0][:150]

    return GoogleIdentity(
        google_id=google_id.strip(),
        email=email,
        name=name,
        avatar_url=_clean_optional_text(claims.get("picture"), 500),
    )
