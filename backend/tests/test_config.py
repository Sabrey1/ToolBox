from pathlib import Path

import pytest

import app.config as config_module
from app.config import DEFAULT_CORS_ORIGINS, DEFAULT_TESSDATA_DIR, get_settings


@pytest.fixture
def valid_env(monkeypatch):
    monkeypatch.setenv("APP_NAME", "ToolBox Test")
    monkeypatch.setenv("DATABASE_URL", "mysql+pymysql://user:pw@localhost:3306/db")
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "client-id.apps.googleusercontent.com")
    monkeypatch.setenv("JWT_SECRET_KEY", "a" * 64)
    monkeypatch.setenv("JWT_ALGORITHM", "HS256")
    monkeypatch.setenv("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "45")
    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    monkeypatch.delenv("TESSERACT_CMD", raising=False)
    monkeypatch.delenv("TESSDATA_DIR", raising=False)
    return monkeypatch


def test_get_settings_reads_valid_environment(valid_env):
    settings = get_settings()

    assert settings.app_name == "ToolBox Test"
    assert settings.database_url == "mysql+pymysql://user:pw@localhost:3306/db"
    assert settings.google_client_id == "client-id.apps.googleusercontent.com"
    assert settings.jwt_secret_key == "a" * 64
    assert settings.jwt_algorithm == "HS256"
    assert settings.jwt_access_token_expire_minutes == 45
    assert settings.cors_origins == DEFAULT_CORS_ORIGINS


@pytest.mark.parametrize(
    "placeholder",
    [
        "",
        "short-secret",
        "replace-with-a-random-secret-that-is-at-least-32-characters",
        "CHANGE_ME_TO_A_RANDOM_SECRET_VALUE_1234567890",
        "change-me-please-this-is-at-least-32-characters",
        "your-secret-key-goes-here-and-must-be-replaced-now",
        "example-secret-key-that-is-long-enough-1234567890",
        "placeholder-secret-value-for-local-development-only",
    ],
)
def test_get_settings_rejects_missing_short_or_placeholder_jwt_secrets(
    valid_env, placeholder
):
    valid_env.setenv("JWT_SECRET_KEY", placeholder)

    with pytest.raises(RuntimeError, match="JWT_SECRET_KEY"):
        get_settings()


@pytest.mark.parametrize("missing", ["DATABASE_URL", "GOOGLE_CLIENT_ID", "JWT_SECRET_KEY"])
def test_get_settings_requires_core_environment_variables(valid_env, missing):
    valid_env.delenv(missing, raising=False)

    with pytest.raises(RuntimeError, match=missing):
        get_settings()


@pytest.mark.parametrize("algorithm", ["none", "RS256", "HS255", ""])
def test_get_settings_rejects_unsupported_jwt_algorithms(valid_env, algorithm):
    valid_env.setenv("JWT_ALGORITHM", algorithm)

    with pytest.raises(RuntimeError, match="JWT_ALGORITHM"):
        get_settings()


@pytest.mark.parametrize("expiry", ["0", "-5", "soon"])
def test_get_settings_rejects_invalid_token_expiry(valid_env, expiry):
    valid_env.setenv("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", expiry)

    with pytest.raises(RuntimeError, match="JWT_ACCESS_TOKEN_EXPIRE_MINUTES"):
        get_settings()


def test_get_settings_parses_cors_origins(valid_env):
    valid_env.setenv(
        "CORS_ORIGINS",
        "http://localhost:5173, https://app.example.com ,",
    )

    settings = get_settings()

    assert settings.cors_origins == (
        "http://localhost:5173",
        "https://app.example.com",
    )


def test_get_settings_strips_trailing_slashes_from_cors_origins(valid_env):
    valid_env.setenv(
        "CORS_ORIGINS",
        "https://toolbox.sabrey.xyz/, https://toolbox.limsabriey94.workers.dev/",
    )

    settings = get_settings()

    assert settings.cors_origins == (
        "https://toolbox.sabrey.xyz",
        "https://toolbox.limsabriey94.workers.dev",
    )


def test_get_settings_uses_default_cors_origins_when_blank(valid_env):
    valid_env.setenv("CORS_ORIGINS", "   ")

    settings = get_settings()

    assert settings.cors_origins == DEFAULT_CORS_ORIGINS


def test_get_settings_uses_tesseract_env_overrides(valid_env):
    valid_env.setenv("TESSERACT_CMD", r"C:\custom\tesseract.exe")
    valid_env.setenv("TESSDATA_DIR", r"C:\custom\tessdata")

    settings = get_settings()

    assert settings.tesseract_cmd == r"C:\custom\tesseract.exe"
    assert settings.tessdata_dir == r"C:\custom\tessdata"


def test_get_settings_resolves_default_ocr_paths(valid_env, monkeypatch):
    expected_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
    monkeypatch.setattr("app.config.discover_tesseract_cmd", lambda: expected_cmd)

    settings = get_settings()

    assert settings.tesseract_cmd == expected_cmd
    assert settings.tessdata_dir == str(DEFAULT_TESSDATA_DIR)
    assert DEFAULT_TESSDATA_DIR == (
        Path(config_module.__file__).resolve().parents[1] / "tessdata"
    )
