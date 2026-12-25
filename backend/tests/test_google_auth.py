import time
from dataclasses import replace

import pytest
from google.auth import exceptions as google_exceptions
from google.oauth2 import id_token as google_id_token

from app.services.google_auth import (
    GoogleIdentity,
    GoogleTokenError,
    GoogleVerificationUnavailableError,
    verify_google_token,
)
from tests.conftest import make_google_token


def test_valid_google_token_returns_identity(google_certs, google_token, settings):
    identity = verify_google_token(google_token, settings)

    assert identity == GoogleIdentity(
        google_id="google-user-123",
        email="ada@example.com",
        name="Ada Lovelace",
        avatar_url="https://example.com/ada.png",
    )


def test_google_token_with_wrong_audience_is_rejected(
    google_certs, rsa_private_pem, settings
):
    token = make_google_token(rsa_private_pem, client_id="someone-elses-client-id")

    with pytest.raises(GoogleTokenError):
        verify_google_token(token, settings)


def test_expired_google_token_is_rejected(google_certs, rsa_private_pem, settings):
    now = int(time.time())
    token = make_google_token(
        rsa_private_pem, iat=now - 7200, exp=now - 3600
    )

    with pytest.raises(GoogleTokenError):
        verify_google_token(token, settings)


def test_google_token_issued_slightly_in_future_is_accepted_for_clock_skew(
    google_certs, rsa_private_pem, settings
):
    now = int(time.time())
    token = make_google_token(
        rsa_private_pem, iat=now + 45, exp=now + 3645
    )

    identity = verify_google_token(token, settings)

    assert identity.google_id == "google-user-123"
    assert identity.email == "ada@example.com"


def test_google_token_issued_far_in_future_is_rejected(
    google_certs, rsa_private_pem, settings
):
    now = int(time.time())
    token = make_google_token(
        rsa_private_pem, iat=now + 300, exp=now + 3900
    )

    with pytest.raises(GoogleTokenError):
        verify_google_token(token, settings)


def test_google_token_with_invalid_signature_is_rejected(
    google_certs, rogue_private_pem, settings
):
    token = make_google_token(rogue_private_pem)

    with pytest.raises(GoogleTokenError):
        verify_google_token(token, settings)


def test_google_token_with_wrong_issuer_is_rejected(
    google_certs, rsa_private_pem, settings
):
    token = make_google_token(
        rsa_private_pem, iss="https://accounts.example.com"
    )

    with pytest.raises(GoogleTokenError):
        verify_google_token(token, settings)


def test_google_token_with_unverified_email_is_rejected(
    google_certs, rsa_private_pem, settings
):
    token = make_google_token(rsa_private_pem, email_verified=False)

    with pytest.raises(GoogleTokenError):
        verify_google_token(token, settings)


@pytest.mark.parametrize("missing_claim", ["sub", "email"])
def test_google_token_missing_required_claims_is_rejected(
    google_certs, rsa_private_pem, settings, missing_claim
):
    token = make_google_token(rsa_private_pem, **{missing_claim: None})

    with pytest.raises(GoogleTokenError):
        verify_google_token(token, settings)


def test_malformed_google_token_is_rejected(google_certs, settings):
    with pytest.raises(GoogleTokenError):
        verify_google_token("not-a-jwt", settings)


def test_google_certificate_fetch_failure_is_reported_as_unavailable(
    monkeypatch, google_token, settings
):
    def failing_fetch(request, certs_url):
        raise google_exceptions.TransportError("network down")

    monkeypatch.setattr(google_id_token, "_fetch_certs", failing_fetch)

    with pytest.raises(GoogleVerificationUnavailableError):
        verify_google_token(google_token, settings)


def test_missing_google_client_id_is_reported_as_unavailable(
    google_certs, google_token, settings
):
    bad_settings = replace(settings, google_client_id="")

    with pytest.raises(GoogleVerificationUnavailableError):
        verify_google_token(google_token, bad_settings)


def test_missing_name_falls_back_to_email_local_part(
    google_certs, rsa_private_pem, settings
):
    token = make_google_token(rsa_private_pem, name=None, picture=None)

    identity = verify_google_token(token, settings)

    assert identity.name == "ada"
    assert identity.avatar_url is None


def test_email_is_normalized(google_certs, rsa_private_pem, settings):
    token = make_google_token(rsa_private_pem, email="Ada.Lovelace@Example.COM")

    identity = verify_google_token(token, settings)

    assert identity.email == "ada.lovelace@example.com"
