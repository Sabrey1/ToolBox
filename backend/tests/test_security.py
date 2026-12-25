from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from jose import jwt as jose_jwt

from app.services.security import (
    TokenError,
    create_access_token,
    decode_access_token,
)


def make_user():
    return SimpleNamespace(id=42, email="ada@example.com", name="Ada Lovelace", role="user")


def test_create_access_token_returns_bearer_compatible_jwt(settings):
    token, expires_in = create_access_token(make_user(), settings)

    payload = jose_jwt.decode(
        token,
        settings.jwt_secret_key,
        algorithms=[settings.jwt_algorithm],
    )

    assert expires_in == 30 * 60
    assert payload["sub"] == "42"
    assert payload["email"] == "ada@example.com"
    assert payload["name"] == "Ada Lovelace"
    assert payload["role"] == "user"
    assert payload["type"] == "access"
    assert payload["exp"] - payload["iat"] == expires_in


def test_decode_access_token_returns_user_id(settings):
    token, _ = create_access_token(make_user(), settings)

    assert decode_access_token(token, settings) == 42


def test_expired_access_token_is_rejected(settings):
    now = datetime.now(timezone.utc)
    token = jose_jwt.encode(
        {
            "sub": "42",
            "type": "access",
            "iat": now - timedelta(hours=2),
            "exp": now - timedelta(hours=1),
        },
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )

    with pytest.raises(TokenError):
        decode_access_token(token, settings)


def test_access_token_signed_with_another_secret_is_rejected(settings):
    token, _ = create_access_token(make_user(), settings)
    other_secret_settings = type(settings)(
        **{**settings.__dict__, "jwt_secret_key": "a-different-secret-that-is-also-long-enough"}
    )

    with pytest.raises(TokenError):
        decode_access_token(token, other_secret_settings)


def test_tampered_access_token_is_rejected(settings):
    token, _ = create_access_token(make_user(), settings)
    header, payload, signature = token.split(".")
    flipped = ("A" if signature[0] != "A" else "B") + signature[1:]

    with pytest.raises(TokenError):
        decode_access_token(f"{header}.{payload}.{flipped}", settings)


def test_non_access_token_type_is_rejected(settings):
    now = int(datetime.now(timezone.utc).timestamp())
    token = jose_jwt.encode(
        {
            "sub": "42",
            "type": "refresh",
            "iat": now,
            "exp": now + 1800,
        },
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )

    with pytest.raises(TokenError):
        decode_access_token(token, settings)


@pytest.mark.parametrize("subject", ["", "abc", "0", "-5", "4.2", None])
def test_invalid_subject_is_rejected(settings, subject):
    now = int(datetime.now(timezone.utc).timestamp())
    token = jose_jwt.encode(
        {"sub": subject, "type": "access", "iat": now, "exp": now + 1800},
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )

    with pytest.raises(TokenError):
        decode_access_token(token, settings)


def test_token_without_expiry_is_rejected(settings):
    now = int(datetime.now(timezone.utc).timestamp())
    token = jose_jwt.encode(
        {"sub": "42", "type": "access", "iat": now},
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )

    with pytest.raises(TokenError):
        decode_access_token(token, settings)
