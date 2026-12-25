import struct
import zlib
from io import BytesIO

import pytest
from PIL import Image

from app.core.body_limit import MAX_OCR_BODY_BYTES
from app.models.user import User
from app.routers import tools as tools_router
from app.services import ocr as ocr_service
from app.services.ocr import (
    AUTO_LANGUAGE_LABEL,
    OcrBusyError,
    OcrEngineError,
    OcrImageTooLargeError,
    OcrInvalidImageError,
    OcrInvalidLanguageError,
    OcrResult,
    OcrTimeoutError,
    OcrUnavailableError,
)
from app.services.security import create_access_token

ENDPOINT = "/api/tools/image-to-text"
LANGUAGES_ENDPOINT = "/api/tools/image-to-text/languages"


def make_png(width=320, height=160, color="white") -> bytes:
    image = Image.new("RGB", (width, height), color)
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def make_bomb_png(width=20000, height=20000) -> bytes:
    def chunk(chunk_type: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + chunk_type
            + data
            + struct.pack(">I", zlib.crc32(chunk_type + data) & 0xFFFFFFFF)
        )

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IEND", b"")


@pytest.fixture
def auth_headers(db_session, settings):
    user = User(
        google_id="ocr-api-test-google",
        name="OCR Tester",
        email="ocr.tester@example.com",
        provider="google",
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    token, _ = create_access_token(user, settings)
    return {"Authorization": f"Bearer {token}"}


def test_languages_endpoint_is_public(client):
    response = client.get(LANGUAGES_ENDPOINT)

    assert response.status_code == 200
    body = response.json()
    assert body["auto"] == AUTO_LANGUAGE_LABEL
    assert body["languages"][0] == {"code": "khm+eng", "label": "Khmer + English"}


def test_languages_endpoint_returns_auto_and_supported_languages(client, auth_headers):
    response = client.get(LANGUAGES_ENDPOINT, headers=auth_headers)

    assert response.status_code == 200
    body = response.json()
    assert body["auto"] == AUTO_LANGUAGE_LABEL
    assert len(body["languages"]) == 18
    assert body["languages"][0] == {"code": "khm+eng", "label": "Khmer + English"}
    assert {"code": "eng", "label": "English"} in body["languages"]
    assert {"code": "khm", "label": "Khmer"} in body["languages"]


def test_image_to_text_is_public(client, monkeypatch, settings):
    calls = []

    def fake_run_ocr(image_bytes, language, ocr_settings):
        calls.append((image_bytes, language, ocr_settings))
        return OcrResult(
            text="Guest text",
            language="auto",
            language_label=AUTO_LANGUAGE_LABEL,
            auto_detected=True,
            processing_ms=42,
            image_width=320,
            image_height=160,
        )

    monkeypatch.setattr(tools_router, "run_ocr", fake_run_ocr)
    png = make_png()

    response = client.post(
        ENDPOINT,
        files={"file": ("guest.png", png, "image/png")},
    )

    assert response.status_code == 200
    assert response.json()["text"] == "Guest text"
    assert calls == [(png, "auto", settings)]


def test_image_to_text_defaults_to_auto_and_returns_ocr_result(
    client, auth_headers, monkeypatch, settings
):
    png = make_png()
    calls = []

    def fake_run_ocr(image_bytes, language, ocr_settings):
        calls.append((image_bytes, language, ocr_settings))
        return OcrResult(
            text="Hello from the image",
            language="auto",
            language_label=AUTO_LANGUAGE_LABEL,
            auto_detected=True,
            processing_ms=87,
            image_width=320,
            image_height=160,
        )

    monkeypatch.setattr(tools_router, "run_ocr", fake_run_ocr)

    response = client.post(
        ENDPOINT,
        headers=auth_headers,
        files={"file": ("sample.png", png, "image/png")},
    )

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.json() == {
        "text": "Hello from the image",
        "language": "auto",
        "language_label": AUTO_LANGUAGE_LABEL,
        "auto_detected": True,
        "processing_ms": 87,
        "image": {"width": 320, "height": 160},
    }
    assert calls == [(png, "auto", settings)]


def test_image_to_text_passes_selected_language(client, auth_headers, monkeypatch):
    captured = {}

    def fake_run_ocr(image_bytes, language, ocr_settings):
        captured["language"] = language
        return OcrResult(
            text="សួស្តី",
            language="khm",
            language_label="Khmer",
            auto_detected=False,
            processing_ms=50,
            image_width=100,
            image_height=100,
        )

    monkeypatch.setattr(tools_router, "run_ocr", fake_run_ocr)

    response = client.post(
        ENDPOINT,
        headers=auth_headers,
        files={"file": ("khmer.png", make_png(100, 100), "image/png")},
        data={"language": "khm"},
    )

    assert response.status_code == 200
    assert captured["language"] == "khm"
    assert response.json()["language"] == "khm"
    assert response.json()["auto_detected"] is False


@pytest.mark.parametrize(
    ("error", "status_code", "detail_part"),
    [
        (OcrInvalidLanguageError("Unsupported OCR language"), 400, "Unsupported OCR language"),
        (OcrInvalidImageError("The uploaded file is not a valid image"), 400, "not a valid image"),
        (OcrImageTooLargeError("Image must be 10 MB or smaller"), 413, "10 MB"),
        (OcrUnavailableError("OCR engine is unavailable"), 503, "unavailable"),
        (OcrBusyError("OCR is busy"), 429, "busy"),
        (OcrTimeoutError("OCR timed out"), 504, "timed out"),
        (OcrEngineError("OCR failed"), 500, "could not read"),
    ],
)
def test_image_to_text_maps_ocr_errors(
    client, auth_headers, monkeypatch, error, status_code, detail_part
):
    def failing_run_ocr(image_bytes, language, ocr_settings):
        raise error

    monkeypatch.setattr(tools_router, "run_ocr", failing_run_ocr)

    response = client.post(
        ENDPOINT,
        headers=auth_headers,
        files={"file": ("sample.png", make_png(), "image/png")},
    )

    assert response.status_code == status_code
    assert detail_part in response.json()["detail"]


def test_image_to_text_rejects_invalid_image_bytes_without_engine(
    client, auth_headers
):
    response = client.post(
        ENDPOINT,
        headers=auth_headers,
        files={"file": ("bad.png", b"not an image", "image/png")},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "The uploaded file is not a valid image"


def test_image_to_text_rejects_unsupported_language_with_real_service(
    client, auth_headers
):
    response = client.post(
        ENDPOINT,
        headers=auth_headers,
        files={"file": ("sample.png", make_png(), "image/png")},
        data={"language": "xx"},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Unsupported OCR language"


def test_image_to_text_rejects_decompression_bomb_as_400(client, auth_headers):
    bomb = make_bomb_png()

    response = client.post(
        ENDPOINT,
        headers=auth_headers,
        files={"file": ("bomb.png", bomb, "image/png")},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Image dimensions are too large"


def test_image_to_text_rejects_files_over_ten_megabytes(client, auth_headers):
    oversized = b"0" * (ocr_service.OCR_MAX_BYTES + 1)

    response = client.post(
        ENDPOINT,
        headers=auth_headers,
        files={"file": ("huge.png", oversized, "image/png")},
    )

    assert response.status_code == 413
    assert response.json()["detail"] == "Image must be 10 MB or smaller"


def test_oversized_request_body_is_rejected_before_auth_and_keeps_cors(client):
    oversized = b"x" * (MAX_OCR_BODY_BYTES + 1)

    response = client.post(
        ENDPOINT,
        content=oversized,
        headers={
            "Content-Type": "multipart/form-data; boundary=test",
            "Origin": "http://localhost:5173",
        },
    )

    assert response.status_code == 413
    assert response.json()["detail"] == "Request body is too large"
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_image_to_text_requires_a_file(client, auth_headers):
    response = client.post(ENDPOINT, headers=auth_headers, data={"language": "auto"})

    assert response.status_code == 422
