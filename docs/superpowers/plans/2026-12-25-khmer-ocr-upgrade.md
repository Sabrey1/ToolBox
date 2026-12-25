# Khmer OCR Upgrade Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:test-driven-development for every production change. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** Greatly improve printed Khmer OCR while keeping the existing Image to Text API/UI and Tesseract fallback intact.

**Architecture:** Bundle the Chakkhu Khmer+English ONNX int8 line recognizer (~39 MB, Apache-2.0) and its OpenCV line finder under `backend/models/chakkhu/`. A new `app/services/khmer_ocr.py` lazily loads the model once, finds text lines, reads each with beam search + confidence, and returns normalized text. `ocr.py` routes manual `khm` and auto-detected Khmer through this engine, falling back to Tesseract on errors/empty output/missing models.

**Tech Stack:** ONNX Runtime, NumPy, Pillow, OpenCV (all already installed), existing FastAPI OCR endpoint and Vue UI.

**Spec:** User-approved Khmer OCR upgrade in chat (2026-12-25): add Chakkhu as primary Khmer engine, Tesseract fallback, UI note, docs, no new Python packages.

## Global Constraints

- No new Python dependencies; reuse onnxruntime, numpy, Pillow, opencv-python-headless.
- Keep all existing OCR behavior for non-Khmer languages unchanged.
- Khmer model load is lazy, cached, and thread-safe; OCR concurrency semaphore still applies.
- Chakkhu code/model files retain Apache-2.0 attribution and license.
- Curved/decorative logos may still fail; printed Khmer is the target.

## Review Focus

- Auto routing must not mistakenly send CJK/Latin images to Chakkhu; manual Khmer always tries Chakkhu first.
- Missing/corrupt model files or engine exceptions must fall back to Tesseract, never 500.
- Line finder must handle empty/noisy images, dark backgrounds, and blank crops safely.
- Output text must be normalized and cleaned; no raw control chars.
- Model singleton load must be thread-safe; ONNX sessions must not be rebuilt per request.

---

### Task 1: Bundle Khmer model and engine

- [x] Download Chakkhu int8 ONNX files, tokenizer/config, code, line finder, Apache license; add NOTICE.
- [x] Create `app/services/khmer_ocr.py` with lazy singleton, line detection, cropping, recognition, confidence, error types.
- [x] Test real printed Khmer sample + logo; record results.

### Task 2: Route Khmer in OCR service

- [x] Add failing tests for manual Khmer using Chakkhu, auto-detect Khmer routing, fallback on unavailable/error/empty, normalization, non-Khmer unaffected.
- [x] Implement routing in `app/services/ocr.py`.
- [x] Run full backend tests; add real Khmer regression test with committed sample asset.

### Task 3: UI note, docs, live check, review

- [x] Add Khmer high-accuracy note in ImageToTextView; update tests if needed.
- [x] Update README/personal guide with engine attribution, models, limits, fallback, logo caveat.
- [x] Live MySQL/JWT Khmer OCR + browser check; clean smoke user.
- [x] Fresh review; fix Critical/Important findings; final suites/build.
