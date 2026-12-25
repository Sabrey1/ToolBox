# PDF to Word Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:test-driven-development for every production change. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** Let signed-in ToolBox users upload a text-based PDF and download an editable Word `.docx` that preserves layout, images, and simple tables as closely as possible.

**Architecture:** PyMuPDF validates the PDF in the API process (encryption, page count, selectable text). A layout-aware `pdf2docx` conversion runs in an isolated Python worker subprocess with a hard timeout, using server-created temporary files that are deleted afterward. FastAPI returns the `.docx` as a binary download behind the existing JWT dependency. Vue adds a second tool workspace opened from the dashboard.

**Tech Stack:** FastAPI, PyMuPDF, pdf2docx, python-docx, Vue 3, Vitest.

**Spec:** User-approved PDF to Word description in chat (2026-12-25): text-based PDFs, layout/images/tables, 20 MB / 50 pages / 120 seconds, one conversion at a time, no history, protected, download `.docx`.

## Global Constraints

- Feature route stays behind existing `get_current_user` JWT dependency.
- Max PDF file 20 MB; early request-body cap 21 MiB; max 50 pages; hard worker timeout 120 seconds.
- One conversion at a time; extra requests return 429.
- No cloud conversion, no persisted PDFs/Word files, no user-controlled file paths or shell arguments.
- Text-based PDFs only: image-only/scanned, encrypted, corrupt, or empty-text PDFs get clear 400 errors.

## Review Focus

- Malicious/large PDFs must not bypass size or page limits, hang the API, crash it, block the event loop, or leave temp files behind.
- Password-protected and scanned/image-only PDFs must be rejected with useful messages.
- Worker subprocess must use argv lists, server-created temp paths, captured stderr, and a hard timeout.
- Downloaded `.docx` must be a valid Office ZIP containing the PDF's text, images, and table structure.
- Frontend must revoke download object URLs, handle 401 expiry, reject wrong files client-side, and stay responsive.

---

### Task 1: Dependencies and backend conversion service

**Files:**
- Create: `backend/app/services/pdf_to_word.py`, `backend/app/services/pdf_to_word_worker.py`
- Modify: `backend/requirements.txt`
- Test: `backend/tests/test_pdf_to_word_service.py`

**Interfaces:**
- Produces: `convert_pdf_to_docx(pdf_bytes: bytes, original_filename: str | None = None, settings: Settings | None = None) -> PdfConversionResult`.
- Produces error classes `PdfInvalidError`, `PdfEncryptedError`, `PdfTooManyPagesError`, `PdfNoTextError`, `PdfTooLargeError`, `PdfBusyError`, `PdfUnavailableError`, `PdfTimeoutError`, `PdfConversionError`.
- Produces `build_docx_filename()`, `build_content_disposition()`.

- [x] Write failing tests for filename sanitization, corrupt/encrypted/scanned/page-limit/size limits, timeout/worker/busy errors, and real PDF→DOCX conversion including text, image, and table.
- [x] Implement service + isolated worker; install/verify pdf2docx dependencies.
- [x] Run service tests green.

### Task 2: Protected API route and body guard

**Files:**
- Modify: `backend/app/routers/tools.py`, `backend/app/main.py`, `backend/app/core/body_limit.py`, `backend/app/config.py`
- Test: `backend/tests/test_pdf_to_word_api.py`, `backend/tests/test_body_limit.py`

**Interfaces:**
- Produces: `POST /api/tools/pdf-to-word` (multipart `file`) → binary `.docx` with `Content-Disposition`, `Cache-Control: no-store`, `X-PDF-Pages`, `X-Conversion-Time-Ms`.

- [x] Write failing API tests: auth, success headers/bytes, filename encoding, validation errors mapped to 400/413/429/500/503/504, oversize body rejected before auth, CORS exposed headers.
- [x] Implement route, 21 MiB body guard for the new path, CORS expose headers, error mapping.
- [x] Run full backend suite green.

### Task 3: Frontend PDF client and workspace

**Files:**
- Create: `frontend/src/components/PdfToWordView.vue`
- Modify: `frontend/src/api/auth.js` (blob response support), `frontend/src/api/tools.js`, `frontend/src/App.vue`, `frontend/src/components/DashboardView.vue`, `frontend/src/composables/useAuth.js`
- Test: `frontend/src/api/tools.test.js`, `frontend/src/components/PdfToWordView.test.js`, `frontend/src/App.test.js`

- [x] Write failing tests for blob API parsing, PDF file validation, upload/convert/loading/error/success/download/reset/401, and dashboard↔tool navigation.
- [x] Implement API client, view, dashboard card, App view switching.
- [x] Run frontend tests + build green.

### Task 4: Live verification, docs, review

- [x] Run live MySQL/JWT API conversion and download.
- [x] Browser smoke: open tool, upload PDF with text/image/table, convert, download, inspect `.docx`, mobile overflow, console errors; clean smoke user.
- [x] Update README, personal guide, plan; fresh review; fix Critical/Important findings with regression tests.
