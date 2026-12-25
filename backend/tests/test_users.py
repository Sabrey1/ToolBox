import pytest
from sqlalchemy import func, select

from app.models.user import User
from app.services.google_auth import GoogleIdentity
from app.services.users import (
    AccountConflictError,
    _claim_unlinked_email,
    get_or_create_user,
)


def make_identity(google_id="google-ada", email="ada@example.com", name="Ada"):
    return GoogleIdentity(
        google_id=google_id,
        email=email,
        name=name,
        avatar_url=None,
    )


def add_unlinked_user(session, email="ada@example.com"):
    user = User(
        google_id=None,
        name="Existing Ada",
        email=email,
        provider="google",
        role="user",
    )
    session.add(user)
    session.commit()
    return user.id


def test_stale_session_cannot_claim_unlinked_email_for_a_conflicting_google_account(
    db_session_factory, db_session
):
    user_id = add_unlinked_user(db_session)
    stale_session = db_session_factory()
    try:
        stale_user = stale_session.scalar(select(User).where(User.id == user_id))
        assert stale_user.google_id is None

        winner, _ = get_or_create_user(db_session, make_identity(google_id="google-winner"))

        with pytest.raises(AccountConflictError):
            _claim_unlinked_email(stale_session, stale_user, "google-loser")

        stale_session.rollback()
        db_session.expire_all()
        stored = db_session.get(User, user_id)
        assert winner.google_id == "google-winner"
        assert stored.google_id == "google-winner"
    finally:
        stale_session.close()


def test_stale_session_claiming_the_same_google_account_returns_the_fresh_user(
    db_session_factory, db_session
):
    user_id = add_unlinked_user(db_session)
    stale_session = db_session_factory()
    try:
        stale_user = stale_session.scalar(select(User).where(User.id == user_id))

        winner, _ = get_or_create_user(
            db_session, make_identity(google_id="google-winner", name="Winner")
        )
        claimed = _claim_unlinked_email(stale_session, stale_user, "google-winner")

        assert winner.id == user_id
        assert claimed.id == user_id
        assert claimed.google_id == "google-winner"
    finally:
        stale_session.close()


def test_after_unlinked_email_is_won_other_google_account_gets_conflict(
    db_session, db_session_factory
):
    user_id = add_unlinked_user(db_session)
    stale_session = db_session_factory()
    try:
        stale_session.scalar(select(User).where(User.id == user_id))
        get_or_create_user(db_session, make_identity(google_id="google-winner"))

        # In a real race the losing request read the row as unlinked before the winner
        # committed. Calling through a fresh transaction still resolves to a conflict.
        with pytest.raises(AccountConflictError):
            get_or_create_user(
                stale_session,
                make_identity(google_id="google-winner-2", email="ada@example.com"),
            )

        db_session.expire_all()
        assert db_session.get(User, user_id).google_id == "google-winner"
        assert db_session.scalar(select(func.count()).select_from(User)) == 1
    finally:
        stale_session.close()


def test_existing_google_user_cannot_take_email_owned_by_another_account(db_session):
    first, _ = get_or_create_user(
        db_session,
        make_identity(google_id="google-first", email="first@example.com", name="First"),
    )
    second, _ = get_or_create_user(
        db_session,
        make_identity(google_id="google-second", email="second@example.com", name="Second"),
    )

    with pytest.raises(AccountConflictError):
        get_or_create_user(
            db_session,
            make_identity(google_id="google-second", email="first@example.com", name="Second"),
        )

    db_session.expire_all()
    assert db_session.get(User, first.id).google_id == "google-first"
    assert db_session.get(User, first.id).email == "first@example.com"
    assert db_session.get(User, second.id).email == "second@example.com"


def test_repeat_login_updates_profile_but_preserves_missing_avatar(db_session):
    user, is_new = get_or_create_user(
        db_session,
        GoogleIdentity(
            google_id="google-ada",
            email="ada@example.com",
            name="Ada",
            avatar_url="https://example.com/ada.png",
        ),
    )
    assert is_new is True

    again, is_new_again = get_or_create_user(
        db_session,
        GoogleIdentity(
            google_id="google-ada",
            email="ada@example.com",
            name="Ada Byron",
            avatar_url=None,
        ),
    )

    assert is_new_again is False
    assert again.id == user.id
    assert again.name == "Ada Byron"
    assert again.avatar_url == "https://example.com/ada.png"
