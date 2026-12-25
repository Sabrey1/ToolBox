"""Isolated PDF validation and PDF-to-DOCX worker process.

Run as:
    python -m app.services.pdf_to_word_worker INPUT.pdf OUTPUT.docx RESULT.json

Exit codes: 0 success, 1 conversion error, 2 bad args, 3 import/unavailable,
4 invalid PDF, 5 encrypted, 6 too many pages, 7 no selectable text.
"""

import json
import sys
from pathlib import Path

from app.services.pdf_to_word import (
    PDF_MAX_PAGES,
    WORKER_EXIT_CONVERSION_ERROR,
    WORKER_EXIT_ENCRYPTED,
    WORKER_EXIT_INVALID_PDF,
    WORKER_EXIT_NO_TEXT,
    WORKER_EXIT_TOO_MANY_PAGES,
    WORKER_EXIT_UNAVAILABLE,
)

try:
    import pymupdf
except Exception as exc:  # pragma: no cover - exercised by subprocess error tests
    _PYMUPDF_IMPORT_ERROR: Exception | None = exc
    pymupdf = None
else:
    _PYMUPDF_IMPORT_ERROR = None


class WorkerValidationError(Exception):
    def __init__(self, exit_code: int, message: str) -> None:
        super().__init__(message)
        self.exit_code = exit_code


def validate_pdf_document(document) -> int:
    """Validate an open PyMuPDF document and return its page count."""
    try:
        metadata = document.metadata or {}
        if getattr(document, "needs_pass", 0) or metadata.get("encryption"):
            raise WorkerValidationError(
                WORKER_EXIT_ENCRYPTED,
                "Password-protected PDFs are not supported",
            )

        page_count = document.page_count
        if page_count < 1:
            raise WorkerValidationError(
                WORKER_EXIT_INVALID_PDF, "The PDF has no pages"
            )
        if page_count > PDF_MAX_PAGES:
            raise WorkerValidationError(
                WORKER_EXIT_TOO_MANY_PAGES,
                f"PDF must be {PDF_MAX_PAGES} pages or fewer",
            )

        has_selectable_text = False
        for page in document:
            if "".join(page.get_text("text").split()):
                has_selectable_text = True
                break
        if not has_selectable_text:
            raise WorkerValidationError(
                WORKER_EXIT_NO_TEXT,
                "This PDF has no selectable text. Scanned or image-only PDFs are not supported yet.",
            )
        return page_count
    except WorkerValidationError:
        raise
    except Exception as exc:
        raise WorkerValidationError(
            WORKER_EXIT_INVALID_PDF, "The uploaded file is not a valid PDF"
        ) from exc


def validate_pdf_file(pdf_path: str) -> int:
    try:
        document = pymupdf.open(pdf_path, filetype="pdf")
    except Exception as exc:
        raise WorkerValidationError(
            WORKER_EXIT_INVALID_PDF, "The uploaded file is not a valid PDF"
        ) from exc
    try:
        return validate_pdf_document(document)
    finally:
        try:
            document.close()
        except Exception:
            pass


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 3:
        print(
            "usage: python -m app.services.pdf_to_word_worker INPUT.pdf OUTPUT.docx RESULT.json",
            file=sys.stderr,
        )
        return 2

    pdf_path, docx_path, result_path = args
    if _PYMUPDF_IMPORT_ERROR is not None:
        print(
            f"PDF_WORKER_IMPORT_ERROR: {type(_PYMUPDF_IMPORT_ERROR).__name__}: {_PYMUPDF_IMPORT_ERROR}",
            file=sys.stderr,
        )
        return WORKER_EXIT_UNAVAILABLE

    try:
        from pdf2docx import Converter
    except Exception as exc:  # pragma: no cover - exercised by subprocess error tests
        print(
            f"PDF_WORKER_IMPORT_ERROR: {type(exc).__name__}: {exc}",
            file=sys.stderr,
        )
        return WORKER_EXIT_UNAVAILABLE

    try:
        pages = validate_pdf_file(pdf_path)
    except WorkerValidationError as exc:
        print(
            f"PDF_WORKER_VALIDATION_ERROR[{exc.exit_code}]: {exc}",
            file=sys.stderr,
        )
        return exc.exit_code
    except Exception as exc:
        print(
            f"PDF_WORKER_VALIDATION_ERROR: {type(exc).__name__}: {exc}",
            file=sys.stderr,
        )
        return WORKER_EXIT_INVALID_PDF

    converter = None
    try:
        converter = Converter(pdf_path)
        converter.convert(docx_path, multi_processing=False)
    except Exception as exc:
        print(
            f"PDF_WORKER_CONVERSION_ERROR: {type(exc).__name__}: {exc}",
            file=sys.stderr,
        )
        return WORKER_EXIT_CONVERSION_ERROR
    finally:
        if converter is not None:
            try:
                converter.close()
            except Exception:
                pass

    try:
        Path(result_path).write_text(
            json.dumps({"pages": pages}), encoding="utf-8"
        )
    except Exception as exc:
        print(
            f"PDF_WORKER_RESULT_ERROR: {type(exc).__name__}: {exc}",
            file=sys.stderr,
        )
        return WORKER_EXIT_CONVERSION_ERROR
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
