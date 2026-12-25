from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db.database import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.auth import GoogleAuthRequest, GoogleAuthResponse, UserOut
from app.services.google_auth import (
    GoogleTokenError,
    GoogleVerificationUnavailableError,
    verify_google_token,
)
from app.services.security import create_access_token
from app.services.users import AccountConflictError, get_or_create_user

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post(
    "/google",
    response_model=GoogleAuthResponse,
    summary="Register or sign in with a Google ID token",
)
def google_register_or_login(
    payload: GoogleAuthRequest,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> GoogleAuthResponse:
    try:
        identity = verify_google_token(payload.credential, settings)
    except GoogleTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired Google credential",
        ) from exc
    except GoogleVerificationUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google sign-in is temporarily unavailable",
        ) from exc

    try:
        user, is_new_user = get_or_create_user(db, identity)
    except AccountConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This email is already linked to a different Google account",
        ) from exc

    access_token, expires_in = create_access_token(user, settings)
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"
    return GoogleAuthResponse(
        access_token=access_token,
        expires_in=expires_in,
        is_new_user=is_new_user,
        user=UserOut.model_validate(user),
    )


@router.get(
    "/me",
    response_model=UserOut,
    summary="Get the signed-in user from a Bearer access token",
)
def read_current_user(current_user: User = Depends(get_current_user)) -> User:
    return current_user
