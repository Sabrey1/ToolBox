import json
import logging
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
from dataclasses import dataclass
from importlib.util import find_spec
from pathlib import Path
from urllib.parse import quote

from app.config import Settings

logger = logging.getLogger(__name__)

PDF_MAX_BYTES = 20 * 1024 * 1024
PDF_MAX_PAGES = 50
PDF_CONVERSION_TIMEOUT_SECONDS = 120
PDF_MAX_CONCURRENT_JOBS = 1
DOCX_MEDIA_TYPE = (
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
)

WORKER_EXIT_CONVERSION_ERROR = 1
WORKER_EXIT_BAD_ARGS = 2
WORKER_EXIT_UNAVAILABLE = 3
WORKER_EXIT_INVALID_PDF = 4
WORKER_EXIT_ENCRYPTED = 5
WORKER_EXIT_TOO_MANY_PAGES = 6
WORKER_EXIT_NO_TEXT = 7

WORKER_LOG_TAIL_BYTES = 2000
_WORKER_ENV_ALLOWLIST = (
    "PATH",
    "SYSTEMROOT",
    "SYSTEMDRIVE",
    "WINDIR",
    "COMSPEC",
    "PATHEXT",
    "TEMP",
    "TMP",
    "TMPDIR",
    "HOME",
    "USERPROFILE",
    "LOCALAPPDATA",
    "APPDATA",
    "PROGRAMDATA",
    "PROGRAMFILES",
    "PROGRAMFILES(X86)",
    "COMMONPROGRAMFILES",
    "NUMBER_OF_PROCESSORS",
    "PROCESSOR_ARCHITECTURE",
    "OS",
    "LD_LIBRARY_PATH",
    "DYLD_LIBRARY_PATH",
)

_PDF_SLOTS = threading.BoundedSemaphore(PDF_MAX_CONCURRENT_JOBS)
_UNSAFE_FILENAME_CHARS = re.compile(r'[\x00-\x1f\x7f<>:"/\\|?*]+')
_WHITESPACE = re.compile(r"\s+")


class PdfError(Exception):
    """Base class for PDF-to-Word failures that are safe to show to users."""


class PdfInvalidError(PdfError):
    pass


class PdfEncryptedError(PdfError):
    pass


class PdfTooManyPagesError(PdfError):
    pass


class PdfNoTextError(PdfError):
    pass


class PdfTooLargeError(PdfError):
    pass


class PdfBusyError(PdfError):
    pass


class PdfUnavailableError(PdfError):
    pass


class PdfTimeoutError(PdfError):
    pass


class PdfConversionError(PdfError):
    pass


@dataclass(frozen=True)
class PdfConversionResult:
    docx_bytes: bytes
    filename: str
    pages: int
    processing_ms: int


def build_docx_filename(original_filename: str | None) -> str:
    raw_name = re.split(r"[\\/]", original_filename or "")[-1]
    stem = re.sub(r"\.pdf$", "", raw_name, flags=re.IGNORECASE)
    stem = _UNSAFE_FILENAME_CHARS.sub("_", stem)
    stem = _WHITESPACE.sub(" ", stem).strip(" .")
    if not stem:
        stem = "converted"
    stem = stem[:80].rstrip(" .") or "converted"
    return f"{stem}.docx"


def build_content_disposition(filename: str) -> str:
    stem = filename[:-5] if filename.lower().endswith(".docx") else filename
    ascii_stem = re.sub(r"[^A-Za-z0-9._ -]+", "", stem)
    ascii_stem = re.sub(r"\s+", " ", ascii_stem).strip(" ._-")[:80].rstrip(" .")
    ascii_name = f"{ascii_stem or 'converted'}.docx"
    utf8_name = quote(filename, safe="")
    return f'attachment; filename="{ascii_name}"; filename*=UTF-8\'\'{utf8_name}'


def _worker_environment() -> dict[str, str]:
    env = {
        key: os.environ[key]
        for key in _WORKER_ENV_ALLOWLIST
        if key in os.environ
    }
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def _read_log_tail(log_path: Path, max_bytes: int = WORKER_LOG_TAIL_BYTES) -> str:
    try:
        with log_path.open("rb") as log_file:
            log_file.seek(0, os.SEEK_END)
            size = log_file.tell()
            log_file.seek(max(0, size - max_bytes))
            return log_file.read().decode("utf-8", errors="replace")
    except OSError:
        return ""


def _error_for_exit_code(exit_code: int) -> PdfError:
    if exit_code == WORKER_EXIT_UNAVAILABLE:
        return PdfUnavailableError("PDF converter is unavailable right now")
    if exit_code == WORKER_EXIT_INVALID_PDF:
        return PdfInvalidError("The uploaded file is not a valid PDF")
    if exit_code == WORKER_EXIT_ENCRYPTED:
        return PdfEncryptedError("Password-protected PDFs are not supported")
    if exit_code == WORKER_EXIT_TOO_MANY_PAGES:
        return PdfTooManyPagesError(f"PDF must be {PDF_MAX_PAGES} pages or fewer")
    if exit_code == WORKER_EXIT_NO_TEXT:
        return PdfNoTextError(
            "This PDF has no selectable text. Scanned or image-only PDFs are not supported yet."
        )
    return PdfConversionError("Could not convert this PDF to Word")


def _run_worker(
    pdf_path: Path,
    docx_path: Path,
    result_path: Path,
    log_path: Path,
) -> int:
    backend_dir = Path(__file__).resolve().parents[2]
    try:
        with log_path.open("wb") as log_file:
            completed = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "app.services.pdf_to_word_worker",
                    str(pdf_path),
                    str(docx_path),
                    str(result_path),
                ],
                cwd=str(backend_dir),
                stdout=subprocess.DEVNULL,
                stderr=log_file,
                timeout=PDF_CONVERSION_TIMEOUT_SECONDS,
                check=False,
                env=_worker_environment(),
            )
    except subprocess.TimeoutExpired as exc:
        raise PdfTimeoutError(
            "PDF conversion timed out. Try a smaller or simpler PDF."
        ) from exc
    except OSError as exc:
        raise PdfUnavailableError("PDF converter is unavailable right now") from exc

    if completed.returncode == 0:
        try:
            payload = json.loads(result_path.read_text(encoding="utf-8"))
            pages = int(payload["pages"])
            if pages < 1:
                raise ValueError("invalid page count")
            return pages
        except Exception as exc:
            logger.warning("PDF worker returned invalid result metadata: %s", exc)
            raise PdfConversionError("Could not convert this PDF to Word") from exc

    logger.warning(
        "PDF worker failed with exit code %s: %s",
        completed.returncode,
        _read_log_tail(log_path),
    )
    raise _error_for_exit_code(completed.returncode)


def _convert_with_worker(pdf_bytes: bytes) -> tuple[bytes, int]:
    with tempfile.TemporaryDirectory(prefix="toolbox-pdf-") as temp_dir:
        temp_path = Path(temp_dir)
        input_path = temp_path / "input.pdf"
        output_path = temp_path / "output.docx"
        result_path = temp_path / "result.json"
        log_path = temp_path / "worker.log"
        input_path.write_bytes(pdf_bytes)

        pages = _run_worker(input_path, output_path, result_path, log_path)

        if not output_path.is_file():
            raise PdfConversionError("Could not convert this PDF to Word")
        docx_bytes = output_path.read_bytes()

    if len(docx_bytes) < 4 or not docx_bytes.startswith(b"PK"):
        raise PdfConversionError("Could not convert this PDF to Word")
    return docx_bytes, pages


def convert_pdf_to_docx(
    pdf_bytes: bytes,
    original_filename: str | None = None,
    settings: Settings | None = None,
) -> PdfConversionResult:
    del settings  # Reserved for future converter configuration.
    started = time.perf_counter()

    if not pdf_bytes:
        raise PdfInvalidError("The uploaded file is empty")
    if len(pdf_bytes) > PDF_MAX_BYTES:
        raise PdfTooLargeError("PDF must be 20 MB or smaller")

    # Acquire before any PDF parsing: validation now happens inside the
    # isolated, timeout-bounded worker process.
    if not _PDF_SLOTS.acquire(blocking=False):
        raise PdfBusyError(
            "PDF converter is busy right now. Please try again in a moment."
        )
    try:
        if find_spec("pdf2docx") is None:
            raise PdfUnavailableError("PDF converter is unavailable right now")
        docx_bytes, pages = _convert_with_worker(pdf_bytes)
    finally:
        _PDF_SLOTS.release()

    elapsed_ms = max(0, round((time.perf_counter() - started) * 1000))
    return PdfConversionResult(
        docx_bytes=docx_bytes,
        filename=build_docx_filename(original_filename),
        pages=pages,
        processing_ms=elapsed_ms,
    )
