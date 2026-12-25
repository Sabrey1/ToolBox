import html
import json
import os
import re
import subprocess
import threading
import zipfile
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace

import pymupdf
import pytest
from PIL import Image, ImageDraw

from app.services import pdf_to_word as pdf_service
from app.services import pdf_to_word_worker as pdf_worker
from app.services.pdf_to_word import (
    PdfBusyError,
    PdfConversionError,
    PdfEncryptedError,
    PdfInvalidError,
    PdfNoTextError,
    PdfTimeoutError,
    PdfTooManyPagesError,
    PdfTooLargeError,
    PdfUnavailableError,
    build_content_disposition,
    build_docx_filename,
    convert_pdf_to_docx,
)


def _save_pdf(doc) -> bytes:
    try:
        return doc.tobytes()
    finally:
        doc.close()


def make_text_pdf(pages=1, text="Hello PDF to Word") -> bytes:
    doc = pymupdf.open()
    for index in range(pages):
        page = doc.new_page(width=595, height=842)
        page.insert_text((72, 80), f"Page {index + 1}: {text}", fontsize=16, fontname="helv")
        page.insert_text(
            (72, 112),
            "This is a normal text-based PDF with selectable text.",
            fontsize=11,
            fontname="helv",
        )
    return _save_pdf(doc)


def make_image_bytes() -> bytes:
    image = Image.new("RGB", (160, 96), (235, 110, 70))
    draw = ImageDraw.Draw(image)
    draw.rectangle((16, 16, 144, 80), outline=(255, 255, 255), width=4)
    draw.text((36, 38), "ToolBox", fill=(255, 255, 255))
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def make_rich_pdf() -> bytes:
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((72, 72), "Quarterly Report 2026", fontsize=20, fontname="helv")
    page.insert_text(
        (72, 108),
        "This PDF contains a heading, paragraph, table, and image.",
        fontsize=11,
        fontname="helv",
    )

    x0, y0, col_width, row_height = 72, 150, 150, 30
    rows = [
        ["Item", "Qty", "Price"],
        ["Apples", "10", "$12.00"],
        ["Oranges", "5", "$8.50"],
    ]
    for row_index, row in enumerate(rows):
        for col_index, cell in enumerate(row):
            rect = pymupdf.Rect(
                x0 + col_index * col_width,
                y0 + row_index * row_height,
                x0 + (col_index + 1) * col_width,
                y0 + (row_index + 1) * row_height,
            )
            page.draw_rect(rect, color=(0, 0, 0), width=0.8)
            page.insert_text(
                (rect.x0 + 6, rect.y0 + 20),
                cell,
                fontsize=10,
                fontname="helv",
            )

    page.insert_image(pymupdf.Rect(72, 280, 232, 376), stream=make_image_bytes())
    page.insert_text(
        (72, 420),
        "Thank you for reading this report.",
        fontsize=11,
        fontname="helv",
    )
    return _save_pdf(doc)


def make_image_only_pdf() -> bytes:
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_image(page.rect, stream=make_image_bytes())
    return _save_pdf(doc)


def make_encrypted_pdf(user_pw="user-secret", owner_pw="owner-secret") -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Secret content", fontsize=16)
    try:
        return doc.tobytes(
            encryption=pymupdf.PDF_ENCRYPT_AES_256,
            owner_pw=owner_pw,
            user_pw=user_pw,
        )
    finally:
        doc.close()


def make_owner_encrypted_pdf() -> bytes:
    return make_encrypted_pdf(user_pw="", owner_pw="owner-secret")


def make_malformed_page_tree_pdf() -> bytes:
    doc = pymupdf.open()
    for index in range(2):
        page = doc.new_page()
        page.insert_text((72, 72), f"Page {index + 1}", fontsize=14)
    data = doc.tobytes(deflate=False, garbage=0)
    doc.close()
    original = b"/Kids[4 0 R 8 0 R]"
    replacement = b"/Kids[999 0 R]    "
    assert len(original) == len(replacement)
    mutated = data.replace(original, replacement, 1)
    assert mutated != data
    return mutated


def inspect_docx(docx_bytes: bytes):
    with zipfile.ZipFile(BytesIO(docx_bytes)) as archive:
        names = set(archive.namelist())
        xml = archive.read("word/document.xml").decode("utf-8")
    raw_texts = re.findall(r"<w:t[^>]*>(.*?)</w:t>", xml, flags=re.S)
    normalized_text = re.sub(r"\s+", "", html.unescape("".join(raw_texts)))
    return xml, normalized_text, names


@pytest.mark.parametrize(
    ("original", "expected"),
    [
        ("report.pdf", "report.docx"),
        ("REPORT.PDF", "REPORT.docx"),
        ("annual report 2026.pdf", "annual report 2026.docx"),
        ("../../etc/passwd.pdf", "passwd.docx"),
        ("..\\..\\windows\\system32\\file.pdf", "file.docx"),
        ('bad<>:"|?*name.pdf', "bad_name.docx"),
        ("line\nbreak.pdf", "line_break.docx"),
        ("   .pdf", "converted.docx"),
        ("", "converted.docx"),
        (None, "converted.docx"),
        ("សេចក្តីរាយការណ៍.pdf", "សេចក្តីរាយការណ៍.docx"),
    ],
)
def test_build_docx_filename_sanitizes_and_preserves_safe_unicode(original, expected):
    assert build_docx_filename(original) == expected


def test_build_docx_filename_limits_length():
    filename = build_docx_filename("a" * 200 + ".pdf")

    assert len(filename) == len("a" * 80 + ".docx")


def test_build_content_disposition_has_ascii_and_utf8_forms():
    header = build_content_disposition("សេចក្តីរាយការណ៍ 2026.docx")

    assert header.startswith('attachment; filename="')
    assert '2026.docx"' in header
    assert "filename*=UTF-8''" in header
    assert "%E1%9E" in header


def test_build_content_disposition_uses_converted_for_non_ascii_only_name():
    header = build_content_disposition("របាយការណ៍.docx")

    assert 'filename="converted.docx"' in header
    assert "filename*=UTF-8''" in header


def test_empty_and_non_pdf_uploads_are_rejected():
    with pytest.raises(PdfInvalidError, match="empty"):
        convert_pdf_to_docx(b"", "empty.pdf")

    with pytest.raises(PdfInvalidError, match="not a valid PDF"):
        convert_pdf_to_docx(b"this is not a pdf", "fake.pdf")


def test_pdf_over_size_limit_is_rejected(monkeypatch):
    monkeypatch.setattr(pdf_service, "PDF_MAX_BYTES", 64)

    with pytest.raises(PdfTooLargeError, match="20 MB"):
        convert_pdf_to_docx(b"%PDF-1.7\n" + b"x" * 100, "big.pdf")


@pytest.mark.parametrize(
    "pdf_bytes",
    [make_encrypted_pdf(), make_owner_encrypted_pdf()],
    ids=["user-password", "owner-password-only"],
)
def test_password_protected_and_owner_encrypted_pdfs_are_rejected(pdf_bytes):
    with pytest.raises(PdfEncryptedError, match="Password-protected"):
        convert_pdf_to_docx(pdf_bytes, "secret.pdf")


def test_image_only_scanned_pdf_is_rejected():
    with pytest.raises(PdfNoTextError, match="no selectable text"):
        convert_pdf_to_docx(make_image_only_pdf(), "scan.pdf")


def test_malformed_page_tree_pdf_is_rejected_as_invalid():
    with pytest.raises(PdfInvalidError, match="not a valid PDF"):
        convert_pdf_to_docx(make_malformed_page_tree_pdf(), "malformed.pdf")


def test_pdf_over_page_limit_is_rejected():
    with pytest.raises(PdfTooManyPagesError, match="50 pages or fewer"):
        convert_pdf_to_docx(make_text_pdf(pages=51), "long.pdf")


def test_timeout_from_worker_is_mapped(monkeypatch):
    def fake_run(*args, **kwargs):
        raise subprocess.TimeoutExpired(cmd="worker", timeout=120)

    monkeypatch.setattr(pdf_service.subprocess, "run", fake_run)

    with pytest.raises(PdfTimeoutError, match="timed out"):
        convert_pdf_to_docx(make_text_pdf(), "slow.pdf")


@pytest.mark.parametrize(
    ("returncode", "expected_error"),
    [
        (1, PdfConversionError),
        (2, PdfConversionError),
        (3, PdfUnavailableError),
        (4, PdfInvalidError),
        (5, PdfEncryptedError),
        (6, PdfTooManyPagesError),
        (7, PdfNoTextError),
    ],
)
def test_worker_failures_are_mapped(monkeypatch, returncode, expected_error):
    monkeypatch.setattr(
        pdf_service.subprocess,
        "run",
        lambda *a, **k: SimpleNamespace(returncode=returncode),
    )

    with pytest.raises(expected_error):
        convert_pdf_to_docx(make_text_pdf(), "broken.pdf")


def test_missing_pdf2docx_reports_unavailable(monkeypatch):
    monkeypatch.setattr(pdf_service, "find_spec", lambda name: None)

    with pytest.raises(PdfUnavailableError, match="unavailable"):
        convert_pdf_to_docx(make_text_pdf(), "report.pdf")


def test_busy_slot_is_checked_before_pdf_validation(monkeypatch):
    slot = threading.BoundedSemaphore(1)
    assert slot.acquire(blocking=False)
    monkeypatch.setattr(pdf_service, "_PDF_SLOTS", slot)
    spawned = []
    monkeypatch.setattr(pdf_service.subprocess, "run", lambda *a, **k: spawned.append(a))
    try:
        with pytest.raises(PdfBusyError, match="busy"):
            convert_pdf_to_docx(b"not even a pdf", "broken.pdf")
    finally:
        slot.release()
    assert spawned == []


def test_busy_converter_slot_raises_busy_error(monkeypatch):
    slot = threading.BoundedSemaphore(1)
    assert slot.acquire(blocking=False)
    monkeypatch.setattr(pdf_service, "_PDF_SLOTS", slot)
    try:
        with pytest.raises(PdfBusyError, match="busy"):
            convert_pdf_to_docx(make_text_pdf(), "report.pdf")
    finally:
        slot.release()


def test_converter_slot_is_released_after_worker_failure(monkeypatch):
    slot = threading.BoundedSemaphore(1)
    monkeypatch.setattr(pdf_service, "_PDF_SLOTS", slot)
    monkeypatch.setattr(
        pdf_service.subprocess,
        "run",
        lambda *a, **k: SimpleNamespace(returncode=1, stdout="", stderr="failed"),
    )

    with pytest.raises(PdfConversionError):
        convert_pdf_to_docx(make_text_pdf(), "report.pdf")

    assert slot.acquire(blocking=False) is True
    slot.release()


def test_worker_command_uses_argv_list_and_server_temp_paths(monkeypatch):
    captured = {}
    monkeypatch.setenv("JWT_SECRET_KEY", "must-not-leak-to-worker")

    def fake_run(args, **kwargs):
        captured["args"] = args
        captured["kwargs"] = kwargs
        output_path = Path(args[4])
        result_path = Path(args[5])
        output_path.write_bytes(b"PK\x03\x04fake docx")
        result_path.write_text(json.dumps({"pages": 1}), encoding="utf-8")
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(pdf_service.subprocess, "run", fake_run)

    result = convert_pdf_to_docx(make_text_pdf(), "report.pdf")

    assert result.docx_bytes == b"PK\x03\x04fake docx"
    assert result.pages == 1
    assert captured["args"][:3] == [
        pdf_service.sys.executable,
        "-m",
        "app.services.pdf_to_word_worker",
    ]
    assert Path(captured["args"][3]).name == "input.pdf"
    assert Path(captured["args"][4]).name == "output.docx"
    assert Path(captured["args"][5]).name == "result.json"
    assert "toolbox-pdf-" in str(Path(captured["args"][3]).parent)
    assert captured["kwargs"]["timeout"] == pdf_service.PDF_CONVERSION_TIMEOUT_SECONDS
    assert captured["kwargs"]["check"] is False
    assert captured["kwargs"]["stdout"] is subprocess.DEVNULL
    assert "stderr" in captured["kwargs"]
    assert "capture_output" not in captured["kwargs"]
    assert "JWT_SECRET_KEY" not in captured["kwargs"]["env"]
    assert captured["kwargs"]["env"]["PYTHONIOENCODING"] == "utf-8"
    assert Path(captured["args"][3]).parent.exists() is False


def test_worker_environment_allows_runtime_variables_but_not_secrets(monkeypatch):
    monkeypatch.setenv("JWT_SECRET_KEY", "secret-value")
    monkeypatch.setenv("DATABASE_URL", "mysql+pymysql://user:pw@localhost/db")
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "client-id")
    monkeypatch.setenv("PYTHONPATH", "/untrusted/path")
    monkeypatch.setenv("CUSTOM_SECRET", "do-not-pass")

    env = pdf_service._worker_environment()

    assert "JWT_SECRET_KEY" not in env
    assert "DATABASE_URL" not in env
    assert "GOOGLE_CLIENT_ID" not in env
    assert "PYTHONPATH" not in env
    assert "CUSTOM_SECRET" not in env
    assert env["PYTHONIOENCODING"] == "utf-8"
    if "PATH" in os.environ:
        assert env["PATH"] == os.environ["PATH"]


def test_worker_with_missing_result_or_output_file_is_a_conversion_error(monkeypatch):
    monkeypatch.setattr(
        pdf_service.subprocess,
        "run",
        lambda *a, **k: SimpleNamespace(returncode=0),
    )

    with pytest.raises(PdfConversionError, match="Could not convert"):
        convert_pdf_to_docx(make_text_pdf(), "report.pdf")


def test_worker_with_output_but_no_result_metadata_is_a_conversion_error(monkeypatch):
    def fake_run(args, **kwargs):
        Path(args[4]).write_bytes(b"PK\x03\x04fake docx")
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(pdf_service.subprocess, "run", fake_run)

    with pytest.raises(PdfConversionError, match="Could not convert"):
        convert_pdf_to_docx(make_text_pdf(), "report.pdf")


class _RaisingIterationDocument:
    needs_pass = 0
    metadata = {"encryption": None}
    page_count = 2

    def __iter__(self):
        raise RuntimeError("malformed page tree")

    def close(self):
        raise AssertionError("fake docs are not closed by validate_pdf_document")


class _RaisingTextPage:
    def get_text(self, *args, **kwargs):
        raise RuntimeError("cannot extract text")


class _RaisingTextDocument:
    needs_pass = 0
    metadata = {"encryption": None}
    page_count = 1

    def __iter__(self):
        return iter([_RaisingTextPage()])


class _OwnerEncryptedDocument:
    needs_pass = 0
    metadata = {"encryption": "Standard V5 R6 256-bit AES"}
    page_count = 1

    def __iter__(self):
        return iter([])


def test_worker_validation_maps_page_tree_errors_to_invalid_pdf():
    with pytest.raises(pdf_worker.WorkerValidationError) as caught:
        pdf_worker.validate_pdf_document(_RaisingIterationDocument())

    assert caught.value.exit_code == pdf_service.WORKER_EXIT_INVALID_PDF


def test_worker_validation_maps_page_text_errors_to_invalid_pdf():
    with pytest.raises(pdf_worker.WorkerValidationError) as caught:
        pdf_worker.validate_pdf_document(_RaisingTextDocument())

    assert caught.value.exit_code == pdf_service.WORKER_EXIT_INVALID_PDF


def test_worker_validation_rejects_owner_only_encryption_metadata():
    with pytest.raises(pdf_worker.WorkerValidationError) as caught:
        pdf_worker.validate_pdf_document(_OwnerEncryptedDocument())

    assert caught.value.exit_code == pdf_service.WORKER_EXIT_ENCRYPTED


def test_real_conversion_returns_valid_docx_with_text():
    result = convert_pdf_to_docx(make_text_pdf(pages=2), "My Report.pdf")

    assert result.filename == "My Report.docx"
    assert result.pages == 2
    assert result.processing_ms >= 0
    assert result.docx_bytes.startswith(b"PK")
    xml, text, names = inspect_docx(result.docx_bytes)
    assert "word/document.xml" in names
    assert "HelloPDFtoWord" in text
    assert "normaltext-basedPDF" in text
    assert xml


def test_real_conversion_preserves_image_and_table_layout():
    result = convert_pdf_to_docx(make_rich_pdf(), "Quarterly Report.pdf")

    xml, text, names = inspect_docx(result.docx_bytes)
    assert result.pages == 1
    assert "QuarterlyReport2026" in text
    assert "Apples" in text
    assert "Oranges" in text
    assert "$12.00" in text
    assert "Thankyouforreadingthisreport." in text
    assert "<w:tbl>" in xml
    assert any(name.startswith("word/media/") for name in names)
