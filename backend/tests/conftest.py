import os
import time

# Keep test collection self-contained: tests never connect to the real .env database.
os.environ.setdefault("APP_NAME", "ToolBox")
os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("GOOGLE_CLIENT_ID", "test-client-id.apps.googleusercontent.com")
os.environ.setdefault("JWT_SECRET_KEY", "test-jwt-secret-that-is-at-least-32-characters-long")

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from google.oauth2 import id_token as google_id_token
from jose import jwt as jose_jwt
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import Settings, get_settings
from app.db.database import Base, get_db
from app.main import app

TEST_CLIENT_ID = "test-client-id.apps.googleusercontent.com"
TEST_JWT_SECRET = "test-jwt-secret-that-is-at-least-32-characters-long"


@pytest.fixture
def settings() -> Settings:
    return Settings(
        app_name="ToolBox",
        database_url="sqlite://",
        google_client_id=TEST_CLIENT_ID,
        jwt_secret_key=TEST_JWT_SECRET,
        jwt_algorithm="HS256",
        jwt_access_token_expire_minutes=30,
        cors_origins=("http://localhost:5173",),
    )


def _make_rsa_key():
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    public_pem = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    return private_pem, public_pem


@pytest.fixture(scope="session")
def rsa_keypair():
    return _make_rsa_key()


@pytest.fixture(scope="session")
def rsa_private_pem(rsa_keypair):
    return rsa_keypair[0]


@pytest.fixture(scope="session")
def rogue_private_pem():
    return _make_rsa_key()[0]


@pytest.fixture
def google_certs(monkeypatch, rsa_keypair):
    """Serve a local public key instead of calling Google's cert endpoint."""

    def fake_fetch_certs(request, certs_url):
        return {"test-key": rsa_keypair[1]}

    monkeypatch.setattr(google_id_token, "_fetch_certs", fake_fetch_certs)


def make_google_token(private_pem: bytes, client_id: str = TEST_CLIENT_ID, **overrides) -> str:
    now = int(time.time())
    claims = {
        "iss": "https://accounts.google.com",
        "aud": client_id,
        "sub": "google-user-123",
        "email": "ada@example.com",
        "email_verified": True,
        "name": "Ada Lovelace",
        "picture": "https://example.com/ada.png",
        "iat": now,
        "exp": now + 3600,
    }
    for key, value in overrides.items():
        if value is None:
            claims.pop(key, None)
        else:
            claims[key] = value
    return jose_jwt.encode(
        claims,
        private_pem,
        algorithm="RS256",
        headers={"kid": "test-key"},
    )


@pytest.fixture
def google_token(rsa_private_pem) -> str:
    return make_google_token(rsa_private_pem)


@pytest.fixture
def db_session_factory():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    try:
        yield factory
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture
def db_session(db_session_factory):
    session = db_session_factory()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def client(db_session_factory, settings):
    def override_get_db():
        db = db_session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_settings] = lambda: settings
    test_client = TestClient(app)
    try:
        yield test_client
    finally:
        test_client.close()
        app.dependency_overrides.clear()
