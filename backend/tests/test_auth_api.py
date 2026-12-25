import time
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from google.auth import exceptions as google_exceptions
from google.oauth2 import id_token as google_id_token
from jose import jwt as jose_jwt
from sqlalchemy import func, select

from app.models.user import User
from app.services.security import create_access_token
from tests.conftest import TEST_CLIENT_ID, TEST_JWT_SECRET, make_google_token


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def google_login(client, token: str):
    return client.post("/api/auth/google", json={"credential": token})


def test_google_login_registers_user_and_returns_working_access_token(
    client, db_session, google_certs, google_token
):
    response = google_login(client, google_token)

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == 30 * 60
    assert body["is_new_user"] is True
    assert response.headers["cache-control"] == "no-store"
    assert body["user"] == {
        "id": body["user"]["id"],
        "name": "Ada Lovelace",
        "email": "ada@example.com",
        "avatar_url": "https://example.com/ada.png",
        "provider": "google",
        "role": "user",
        "created_at": body["user"]["created_at"],
    }

    db_session.expire_all()
    stored = db_session.scalar(select(User))
    assert stored is not None
    assert stored.id == body["user"]["id"]
    assert stored.google_id == "google-user-123"
    assert stored.email == "ada@example.com"
    assert stored.provider == "google"

    me = client.get("/api/auth/me", headers=bearer(body["access_token"]))
    assert me.status_code == 200
    assert me.json() == body["user"]


def test_repeat_google_login_reuses_user_and_refreshes_profile(
    client, db_session, google_certs, rsa_private_pem, google_token
):
    first = google_login(client, google_token).json()

    updated_token = make_google_token(
        rsa_private_pem,
        name="Ada Byron",
        picture="https://example.com/ada-new.png",
    )
    second_response = google_login(client, updated_token)

    assert second_response.status_code == 200
    second = second_response.json()
    assert second["is_new_user"] is False
    assert second["user"]["id"] == first["user"]["id"]
    assert second["user"]["name"] == "Ada Byron"
    assert second["user"]["avatar_url"] == "https://example.com/ada-new.png"
    db_session.expire_all()
    assert db_session.scalar(select(func.count()).select_from(User)) == 1


def test_google_login_links_existing_email_without_duplicating_user(
    client, db_session, google_certs, google_token
):
    existing = User(
        google_id=None,
        name="Ada",
        email="ADA@EXAMPLE.COM",
        avatar_url=None,
        provider="google",
        role="admin",
    )
    db_session.add(existing)
    db_session.commit()
    existing_id = existing.id

    response = google_login(client, google_token)

    assert response.status_code == 200
    body = response.json()
    assert body["is_new_user"] is False
    assert body["user"]["id"] == existing_id
    assert body["user"]["role"] == "admin"
    assert body["user"]["email"] == "ada@example.com"
    db_session.expire_all()
    linked = db_session.get(User, existing_id)
    assert linked.google_id == "google-user-123"
    assert linked.email == "ada@example.com"
    assert db_session.scalar(select(func.count()).select_from(User)) == 1


def test_google_login_rejects_email_already_linked_to_another_google_account(
    client, db_session, google_certs, google_token
):
    other = User(
        google_id="another-google-user",
        name="Someone Else",
        email="ada@example.com",
        provider="google",
        role="user",
    )
    db_session.add(other)
    db_session.commit()

    response = google_login(client, google_token)

    assert response.status_code == 409
    assert "already linked" in response.json()["detail"]
    db_session.expire_all()
    unchanged = db_session.scalar(select(User))
    assert unchanged.google_id == "another-google-user"
    assert unchanged.name == "Someone Else"
    assert db_session.scalar(select(func.count()).select_from(User)) == 1


def test_google_login_rejects_invalid_google_token(
    client, db_session, google_certs
):
    response = google_login(client, "not-a-valid-google-token")

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid or expired Google credential"
    assert db_session.scalar(select(func.count()).select_from(User)) == 0


def test_google_login_rejects_unverified_google_email(
    client, db_session, google_certs, rsa_private_pem
):
    token = make_google_token(rsa_private_pem, email_verified=False)

    response = google_login(client, token)

    assert response.status_code == 401
    assert db_session.scalar(select(func.count()).select_from(User)) == 0


def test_google_login_rejects_wrong_audience(
    client, db_session, google_certs, rsa_private_pem
):
    token = make_google_token(rsa_private_pem, client_id="wrong-client-id")

    response = google_login(client, token)

    assert response.status_code == 401
    assert db_session.scalar(select(func.count()).select_from(User)) == 0


def test_google_login_returns_503_when_google_cannot_be_reached(
    client, db_session, monkeypatch, google_token
):
    def failing_fetch(request, certs_url):
        raise google_exceptions.TransportError("network down")

    monkeypatch.setattr(google_id_token, "_fetch_certs", failing_fetch)

    response = google_login(client, google_token)

    assert response.status_code == 503
    assert "temporarily unavailable" in response.json()["detail"]
    assert db_session.scalar(select(func.count()).select_from(User)) == 0


@pytest.mark.parametrize("payload", [{}, {"credential": ""}, {"credential": "   "}])
def test_google_login_requires_non_blank_credential(client, payload):
    response = client.post("/api/auth/google", json=payload)

    assert response.status_code == 422


def test_protected_me_requires_bearer_token(client):
    response = client.get("/api/auth/me")

    assert response.status_code == 401
    assert response.json()["detail"] == "Not authenticated"
    assert response.headers["www-authenticate"] == "Bearer"


def test_protected_me_rejects_invalid_bearer_token(client):
    response = client.get("/api/auth/me", headers=bearer("not-a-jwt"))

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid or expired access token"
    assert response.headers["www-authenticate"] == "Bearer"


def test_protected_me_rejects_expired_access_token(
    client, db_session, google_certs, google_token, settings
):
    user_id = google_login(client, google_token).json()["user"]["id"]
    now = datetime.now(timezone.utc)
    expired = jose_jwt.encode(
        {
            "sub": str(user_id),
            "type": "access",
            "iat": now - timedelta(hours=2),
            "exp": now - timedelta(hours=1),
        },
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )

    response = client.get("/api/auth/me", headers=bearer(expired))

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_protected_me_rejects_access_token_signed_with_another_secret(
    client, google_certs, google_token
):
    token = google_login(client, google_token).json()["access_token"]
    header, payload, signature = token.split(".")
    tampered = f"{header}.{payload}.{'A' if signature[0] != 'A' else 'B'}{signature[1:]}"

    response = client.get("/api/auth/me", headers=bearer(tampered))

    assert response.status_code == 401


def test_protected_me_rejects_valid_token_for_deleted_user(
    client, google_certs, google_token, settings
):
    token = google_login(client, google_token).json()["access_token"]
    orphan_token, _ = create_access_token(
        SimpleNamespace(
            id=999999,
            email="ghost@example.com",
            name="Ghost",
            role="user",
        ),
        settings,
    )

    first = client.get("/api/auth/me", headers=bearer(token))
    ghost = client.get("/api/auth/me", headers=bearer(orphan_token))

    assert first.status_code == 200
    assert ghost.status_code == 401
    assert ghost.json()["detail"] == "Invalid or expired access token"


def test_protected_me_rejects_non_access_token_type(
    client, google_certs, google_token, settings
):
    user_id = google_login(client, google_token).json()["user"]["id"]
    now = int(time.time())
    refresh_token = jose_jwt.encode(
        {"sub": str(user_id), "type": "refresh", "iat": now, "exp": now + 1800},
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )

    response = client.get("/api/auth/me", headers=bearer(refresh_token))

    assert response.status_code == 401


def test_health_and_root_endpoints_still_work(client):
    assert client.get("/").status_code == 200
    assert client.get("/api/health").json() == {"status": "healthy"}


def test_settings_use_expected_google_client_id(settings):
    assert settings.google_client_id == TEST_CLIENT_ID
    assert settings.jwt_secret_key == TEST_JWT_SECRET
