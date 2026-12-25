from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.user import User
from app.services.google_auth import GoogleIdentity

ACCOUNT_CONFLICT_MESSAGE = "This email is already linked to a different Google account"


class AccountConflictError(Exception):
    """The verified email belongs to a different Google account."""


def _email_owned_by_other_user(db: Session, email: str, user_id: int) -> bool:
    owner_id = db.scalar(
        select(User.id)
        .where(func.lower(User.email) == email, User.id != user_id)
        .limit(1)
    )
    return owner_id is not None


def _claim_unlinked_email(db: Session, user: User, google_id: str) -> User:
    """Atomically claim an unlinked email row, or report who already owns it.

    The conditional UPDATE is what prevents two concurrent requests with
    different Google accounts from both claiming the same unlinked row.
    """
    user_id = user.id
    result = db.execute(
        update(User)
        .where(User.id == user_id, User.google_id.is_(None))
        .values(google_id=google_id)
        .execution_options(synchronize_session=False)
    )

    if result.rowcount == 1:
        user.google_id = google_id
        return user

    # Another transaction won the race. Roll back to start a fresh snapshot so
    # MySQL REPEATABLE READ can see the committed owner.
    db.rollback()
    fresh_user = db.get(User, user_id)
    if fresh_user is None:
        raise AccountConflictError(ACCOUNT_CONFLICT_MESSAGE)
    if fresh_user.google_id == google_id:
        return fresh_user
    raise AccountConflictError(ACCOUNT_CONFLICT_MESSAGE)


def _apply_identity(user: User, identity: GoogleIdentity) -> None:
    user.name = identity.name
    user.email = identity.email
    if identity.avatar_url is not None:
        user.avatar_url = identity.avatar_url


def get_or_create_user(db: Session, identity: GoogleIdentity) -> tuple[User, bool]:
    """Find or register the Google user, returning ``(user, is_new_user)``."""
    user = db.scalar(select(User).where(User.google_id == identity.google_id))
    is_new_user = False

    if user is None:
        owner = db.scalar(
            select(User).where(func.lower(User.email) == identity.email)
        )
        if owner is None:
            user = User(
                google_id=identity.google_id,
                name=identity.name,
                email=identity.email,
                avatar_url=identity.avatar_url,
                provider="google",
            )
            db.add(user)
            is_new_user = True
        else:
            user = _claim_unlinked_email(db, owner, identity.google_id)
    elif _email_owned_by_other_user(db, identity.email, user.id):
        raise AccountConflictError(ACCOUNT_CONFLICT_MESSAGE)

    _apply_identity(user, identity)

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        user = db.scalar(select(User).where(User.google_id == identity.google_id))
        if user is None:
            owner = db.scalar(
                select(User).where(func.lower(User.email) == identity.email)
            )
            if owner is not None:
                raise AccountConflictError(ACCOUNT_CONFLICT_MESSAGE) from exc
            raise

        if _email_owned_by_other_user(db, identity.email, user.id):
            raise AccountConflictError(ACCOUNT_CONFLICT_MESSAGE) from exc

        is_new_user = False
        _apply_identity(user, identity)
        try:
            db.commit()
        except IntegrityError as retry_exc:
            db.rollback()
            raise AccountConflictError(ACCOUNT_CONFLICT_MESSAGE) from retry_exc

    db.refresh(user)
    return user, is_new_user
