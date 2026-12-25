import zipfile
from io import BytesIO

import pymupdf
import pytest
from sqlalchemy import select

from app.core.body_limit import MAX_PDF_BODY_BYTES
from app.models.user import User
from app.routers import tools as tools_router
from app.services import pdf_to_word as pdf_service
from app.services.pdf_to_word import (
    DOCX_MEDIA_TYPE,
    PdfBusyError,
    PdfConversionError,
    PdfEncryptedError,
    PdfInvalidError,
    PdfNoTextError,
    PdfTimeoutError,
    PdfTooManyPagesError,
    PdfTooLargeError,
    PdfUnavailableError,
)
from app.services.security import create_access_token

ENDPOINT = "/api/tools/pdf-to-word"


def make_text_pdf(text="Hello PDF to Word") -> bytes:
    doc = pymupdf.open()
    try:
        page = doc.new_page(width=595, height=842)
        page.insert_text((72, 80), text, fontsize=16, fontname="helv")
        return doc.tobytes()
    finally:
        doc.close()


@pytest.fixture
def auth_headers(db_session, settings):
    user = User(
        google_id="pdf-api-test-google",
        name="PDF Tester",
        email="pdf.tester@example.com",
        provider="google",
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    token, _ = create_access_token(user, settings)
    return {"Authorization": f"Bearer {token}"}


def test_pdf_to_word_is_public(client):
    response = client.post(
        ENDPOINT,
        files={"file": ("sample.pdf", make_text_pdf(), "application/pdf")},
    )

    assert response.status_code == 200
    assert response.headers["content-type"] == DOCX_MEDIA_TYPE
    assert response.content.startswith(b"PK")


def test_pdf_to_word_converts_and_returns_downloadable_docx(client, auth_headers):
    filename = "សេចក្តីរាយការណ៍.pdf"

    response = client.post(
        ENDPOINT,
        headers={**auth_headers, "Origin": "http://localhost:5173"},
        files={"file": (filename, make_text_pdf(), "application/pdf")},
    )

    assert response.status_code == 200
    assert response.headers["content-type"] == DOCX_MEDIA_TYPE
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["pragma"] == "no-cache"
    assert response.headers["x-pdf-pages"] == "1"
    assert int(response.headers["x-conversion-time-ms"]) >= 0
    assert int(response.headers["content-length"]) == len(response.content)

    disposition = response.headers["content-disposition"]
    assert disposition.startswith('attachment; filename="converted.docx"')
    assert "filename*=UTF-8''%E1%9E" in disposition

    exposed = response.headers["access-control-expose-headers"].lower()
    for header in ("content-disposition", "x-pdf-pages", "x-conversion-time-ms"):
        assert header in exposed

    assert response.content.startswith(b"PK")
    with zipfile.ZipFile(BytesIO(response.content)) as archive:
        xml = archive.read("word/document.xml").decode("utf-8")
    assert "Hello" in xml
    assert "PDF" in xml


def test_pdf_to_word_rejects_files_over_twenty_megabytes(
    client, auth_headers, monkeypatch
):
    monkeypatch.setattr(pdf_service, "PDF_MAX_BYTES", 64)

    response = client.post(
        ENDPOINT,
        headers=auth_headers,
        files={"file": ("huge.pdf", b"%PDF-1.7\n" + b"x" * 100, "application/pdf")},
    )

    assert response.status_code == 413
    assert response.json()["detail"] == "PDF must be 20 MB or smaller"


def test_oversized_pdf_request_body_is_rejected_before_auth_with_cors(client):
    oversized = b"x" * (MAX_PDF_BODY_BYTES + 1)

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


def test_pdf_to_word_rejects_invalid_pdf_bytes(client, auth_headers):
    response = client.post(
        ENDPOINT,
        headers=auth_headers,
        files={"file": ("fake.pdf", b"not a pdf", "application/pdf")},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "The uploaded file is not a valid PDF"


@pytest.mark.parametrize(
    ("error", "status_code", "detail_part"),
    [
        (PdfInvalidError("The uploaded file is empty"), 400, "empty"),
        (PdfEncryptedError("Password-protected PDFs are not supported"), 400, "Password-protected"),
        (
            PdfNoTextError(
                "This PDF has no selectable text. Scanned or image-only PDFs are not supported yet."
            ),
            400,
            "no selectable text",
        ),
        (PdfTooManyPagesError("PDF must be 50 pages or fewer"), 400, "50 pages"),
        (PdfTooLargeError("PDF must be 20 MB or smaller"), 413, "20 MB"),
        (PdfBusyError("PDF converter is busy right now."), 429, "busy"),
        (PdfUnavailableError("PDF converter is unavailable right now"), 503, "unavailable"),
        (PdfTimeoutError("PDF conversion timed out."), 504, "timed out"),
        (PdfConversionError("Could not convert this PDF to Word"), 500, "Could not convert"),
    ],
)
def test_pdf_to_word_maps_service_errors(
    client, auth_headers, monkeypatch, error, status_code, detail_part
):
    def failing_convert(pdf_bytes, filename, settings=None):
        raise error

    monkeypatch.setattr(tools_router, "convert_pdf_to_docx", failing_convert)

    response = client.post(
        ENDPOINT,
        headers=auth_headers,
        files={"file": ("sample.pdf", make_text_pdf(), "application/pdf")},
    )

    assert response.status_code == status_code
    assert detail_part in response.json()["detail"]


def test_pdf_to_word_requires_a_file(client, auth_headers):
    response = client.post(ENDPOINT, headers=auth_headers)

    assert response.status_code == 422
