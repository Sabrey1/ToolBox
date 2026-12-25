# Image to Text Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:test-driven-development for every production change. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** Let signed-in ToolBox users upload an image and extract its text in many languages using free local OCR.

**Architecture:** Tesseract OCR runs locally through `pytesseract`; curated `tessdata_fast` language packs live in `backend/tessdata`. FastAPI validates and processes uploads in memory behind the existing Google JWT dependency. Vue 3 adds a protected Image to Text workspace opened from the dashboard.

**Tech Stack:** FastAPI, Pillow, pytesseract, Tesseract 5, tessdata_fast language packs, Vue 3, Vitest.

**Spec:** User-approved Image to Text description in chat (2026-12-25): local Tesseract, many languages with auto-detect + manual override, 10 MB images, PNG/JPEG/WebP/BMP/TIFF, no stored history, copy/download results, signed-in users only.

## Global Constraints

- Feature routes stay behind the existing `get_current_user` JWT dependency.
- Max upload size: 10 MB; accepted formats: PNG, JPEG, WebP, BMP, TIFF.
- Images and extracted text are processed in memory and not persisted.
- OCR engine and language packs are free/local; no API keys.
- Auto-detect handles script/orientation via Tesseract OSD, with manual language override.

## Review Focus

- Unauthenticated, oversized, empty, disguised, corrupt, and animated/polyglot uploads must fail safely.
- OCR subprocess must have a timeout and must not pass user input into shell commands.
- Auto-detect must handle low-confidence OSD, rotation, and unsupported scripts without crashing.
- Empty OCR output must show a useful empty state rather than an error.
- Frontend object URLs must be revoked; a 401 during OCR must return the user to sign-in cleanly.

---

### Task 1: OCR runtime and language data

**Files:**
- Create: `backend/tessdata/*.traineddata` (eng, khm, chi_sim, chi_tra, jpn, kor, vie, tha, fra, deu, spa, por, ita, ind, rus, ara, hin, osd)
- Modify: `backend/app/config.py`, `backend/.env.example`, `backend/requirements.txt`/`requirements-dev.txt`

- [x] Install Tesseract 5 and verify `tesseract --version` + language listing.
- [x] Download curated `tessdata_fast` packs; add `TESSERACT_CMD` / `TESSDATA_DIR` config with auto-discovery.
- [x] Add Pillow + pytesseract with tests for config resolution.

### Task 2: Backend OCR service and protected API

**Files:**
- Create: `backend/app/services/ocr.py`, `backend/app/routers/tools.py`, `backend/app/schemas/ocr.py`
- Modify: `backend/app/main.py`
- Test: `backend/tests/test_ocr_service.py`, `backend/tests/test_ocr_api.py`

**Interfaces:**
- Produces: `POST /api/tools/image-to-text` (multipart `file`, optional `language` default `auto`) → `{text, language, language_label, auto_detected, processing_ms, image: {width, height}}`.
- Produces: `GET /api/tools/image-to-text/languages` → `{auto: "Auto-detect", languages: [{code,label}]}`.
- Produces: OCR errors mapped to 400/401/413/415/503/504.

- [x] Write failing tests for validation, auth, success, auto-detect, language override, empty result, engine unavailable, timeout, oversized/invalid uploads.
- [x] Implement service, schemas, router, config, app wiring.
- [x] Run full backend suite green.

### Task 3: Frontend OCR client and tool view

**Files:**
- Create: `frontend/src/api/tools.js`, `frontend/src/components/ImageToTextView.vue`
- Modify: `frontend/src/App.vue`, `frontend/src/components/DashboardView.vue`, `frontend/src/composables/useAuth.js`
- Test: `frontend/src/api/tools.test.js`, `frontend/src/components/ImageToTextView.test.js`, `frontend/src/App.test.js`

- [x] Write failing tests for multipart upload, error mapping, file validation, upload/extract/copy/download/clear, auth expiry, navigation, and dashboard entry.
- [x] Implement API client, tool workspace, dashboard action, App view switch.
- [x] Run frontend tests + production build green.

### Task 4: Live verification and documentation

**Files:**
- Modify: `README.md`, `How to login with Google for me.md`, `backend/.env` if Tesseract paths need config

- [x] Run live OCR on generated sample images (English + Khmer/multi-language) through the real backend with MySQL/JWT.
- [x] Browser smoke via Vite proxy + real endpoint: upload, preview, extract, copy/download, back navigation, mobile.
- [x] Update docs with OCR setup, limits, endpoint, troubleshooting.
- [x] Run full tests/build and fresh review.
