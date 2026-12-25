import os
import shutil
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ENV_FILE = Path(__file__).resolve().parents[1] / ".env"
load_dotenv(ENV_FILE)

DEFAULT_TESSDATA_DIR = Path(__file__).resolve().parents[1] / "tessdata"

DEFAULT_CORS_ORIGINS = (
    "http://localhost:5173",
    "http://127.0.0.1:5173",
)
SUPPORTED_JWT_ALGORITHMS = ("HS256", "HS384", "HS512")
PLACEHOLDER_JWT_SECRET_MARKERS = (
    "replace-with",
    "replace_with",
    "change-me",
    "change_me",
    "changeme",
    "change-this",
    "change_this",
    "your-secret",
    "your_secret",
    "example",
    "placeholder",
)


@dataclass(frozen=True)
class Settings:
    app_name: str
    database_url: str
    google_client_id: str
    jwt_secret_key: str
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 30
    cors_origins: tuple[str, ...] = DEFAULT_CORS_ORIGINS
    tesseract_cmd: str | None = None
    tessdata_dir: str | None = None


def _required_env(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


def _parse_cors_origins(raw: str | None) -> tuple[str, ...]:
    if not raw:
        return DEFAULT_CORS_ORIGINS
    origins = tuple(
        origin.strip().rstrip("/") for origin in raw.split(",") if origin.strip()
    )
    return origins or DEFAULT_CORS_ORIGINS


def discover_tesseract_cmd() -> str | None:
    """Find a Tesseract executable from TESSERACT_CMD, PATH, or standard installs."""
    env_cmd = os.getenv("TESSERACT_CMD", "").strip()
    if env_cmd:
        return env_cmd

    found = shutil.which("tesseract")
    if found:
        return found

    if os.name == "nt":
        program_files = Path(os.getenv("ProgramFiles", r"C:\Program Files"))
        program_files_x86 = Path(os.getenv("ProgramFiles(x86)", r"C:\Program Files (x86)"))
        candidates = [
            program_files / "Tesseract-OCR" / "tesseract.exe",
            program_files_x86 / "Tesseract-OCR" / "tesseract.exe",
        ]
        local_app_data = os.getenv("LOCALAPPDATA")
        if local_app_data:
            candidates.append(
                Path(local_app_data) / "Programs" / "Tesseract-OCR" / "tesseract.exe"
            )
    else:
        candidates = [
            Path("/usr/bin/tesseract"),
            Path("/usr/local/bin/tesseract"),
            Path("/opt/homebrew/bin/tesseract"),
        ]

    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    return None


def get_settings() -> Settings:
    jwt_secret_key = _required_env("JWT_SECRET_KEY")
    if len(jwt_secret_key) < 32:
        raise RuntimeError("JWT_SECRET_KEY must be at least 32 characters long")
    normalized_secret = jwt_secret_key.lower()
    if any(marker in normalized_secret for marker in PLACEHOLDER_JWT_SECRET_MARKERS):
        raise RuntimeError(
            "JWT_SECRET_KEY must be a random secret, not a placeholder value"
        )

    jwt_algorithm = os.getenv("JWT_ALGORITHM", "HS256").strip().upper()
    if jwt_algorithm not in SUPPORTED_JWT_ALGORITHMS:
        supported = ", ".join(SUPPORTED_JWT_ALGORITHMS)
        raise RuntimeError(f"JWT_ALGORITHM must be one of: {supported}")

    raw_expire_minutes = os.getenv("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "30").strip()
    try:
        expire_minutes = int(raw_expire_minutes)
    except ValueError as exc:
        raise RuntimeError(
            "JWT_ACCESS_TOKEN_EXPIRE_MINUTES must be a whole number"
        ) from exc
    if expire_minutes <= 0:
        raise RuntimeError("JWT_ACCESS_TOKEN_EXPIRE_MINUTES must be greater than zero")

    tessdata_dir = os.getenv("TESSDATA_DIR", "").strip() or str(DEFAULT_TESSDATA_DIR)

    return Settings(
        app_name=os.getenv("APP_NAME", "ToolBox").strip() or "ToolBox",
        database_url=_required_env("DATABASE_URL"),
        google_client_id=_required_env("GOOGLE_CLIENT_ID"),
        jwt_secret_key=jwt_secret_key,
        jwt_algorithm=jwt_algorithm,
        jwt_access_token_expire_minutes=expire_minutes,
        cors_origins=_parse_cors_origins(os.getenv("CORS_ORIGINS")),
        tesseract_cmd=discover_tesseract_cmd(),
        tessdata_dir=tessdata_dir,
    )
