# ToolBox — Google Sign-In + Image to Text + PDF to Word

A full-stack starter for ToolBox with three working features:

- **Continue with Google:** FastAPI, SQLAlchemy, MySQL (PyMySQL), `google-auth`, `python-jose`, Vue 3, Vite, Google Identity Services.
- **Image to Text (OCR):** local Tesseract 5 with 17 language packs, Pillow, `pytesseract`, a public FastAPI endpoint, and a Vue drag-and-drop workspace.
- **PDF to Word:** local layout-aware conversion with `pdf2docx`, PyMuPDF, and python-docx in an isolated worker process, plus a public download endpoint and Vue workspace.

ToolBox opens on a tools-first home page with a header and feature cards for **Image to Text** and **PDF to Word**. **No login is required to use either tool.** The header currently shows only the ToolBox logo; the **Login** and **Sign up** buttons are hidden. The Google sign-in backend API remains available: it verifies the Google ID token, creates or links the user, and returns a short-lived JWT access token, and a protected `/api/auth/me` route restores a saved session and loads the signed-in profile. Images and PDFs are processed locally with no cloud OCR, no cloud document conversion, and no API keys.

**Personal step-by-step guide:** [How to login with Google for me](<./How to login with Google for me.md>) — normal sign-in steps, the one-time Google Cloud setup, and fixes for the errors we encountered.

## Project structure

```text
googleSignin/
├── backend/
│   ├── app/
│   │   ├── config.py                 # Environment-backed settings
│   │   ├── main.py                   # FastAPI app, CORS, body guards, lifespan
│   │   ├── core/body_limit.py        # Early request-body size middleware
│   │   ├── db/                       # SQLAlchemy engine, session, table init
│   │   ├── models/user.py            # users table
│   │   ├── schemas/auth.py           # Auth request/response models
│   │   ├── schemas/ocr.py            # OCR request/response models
│   │   ├── services/google_auth.py   # google-auth ID token verification
│   │   ├── services/security.py      # JWT create/decode
│   │   ├── services/users.py         # Register, login, and email linking
│   │   ├── services/ocr.py           # Tesseract fallback, auto-detect, routing
│   │   ├── services/khmer_ocr.py     # Chakkhu Khmer + English ONNX pipeline
│   │   ├── services/pdf_to_word.py   # PDF prechecks, worker runner, DOCX result
│   │   ├── services/pdf_to_word_worker.py # Isolated PDF validation + pdf2docx worker
│   │   ├── dependencies/auth.py      # Bearer-token dependency
│   │   ├── routers/auth.py           # /api/auth routes
│   │   └── routers/tools.py          # /api/tools OCR + PDF routes
│   ├── models/chakkhu/               # Chakkhu int8 ONNX model, line finder, license (~39 MB)
│   ├── tessdata/                     # 17 tessdata_fast packs + osd (~42 MB)
│   ├── tests/                        # pytest suites; assets/khmer_sample.png regression image
│   ├── requirements.txt
│   ├── requirements-dev.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── api/auth.js               # Fetch client for auth endpoints
│   │   ├── api/tools.js              # OCR + PDF API clients and file validation
│   │   ├── composables/useAuth.js    # Session state, restore, login, logout
│   │   ├── services/googleIdentity.js# Google Identity Services loader
│   │   ├── components/               # Header, home cards, login dialog, OCR + PDF workspaces
│   │   └── App.vue
│   ├── .env.example
│   └── package.json
└── docs/superpowers/                 # Design/implementation notes
```

## Prerequisites

- Python 3.11+ (tested on 3.13)
- Node.js 22+ and npm
- MySQL 8 running on `localhost:3306`
- Tesseract OCR 5 (installed locally for Image to Text)

On Windows, install Tesseract with:

```powershell
winget install --id UB-Mannheim.TesseractOCR --exact
```

The required language packs already live in `backend/tessdata/`. Tesseract is auto-discovered from `PATH`, `TESSERACT_CMD`, or `C:\Program Files\Tesseract-OCR\tesseract.exe`.

## 1. Create the MySQL database

```sql
CREATE DATABASE IF NOT EXISTS toolbox_db
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

-- If the backend connects as a non-root MySQL user:
GRANT ALL PRIVILEGES ON toolbox_db.* TO 'toolbox_user'@'localhost';
FLUSH PRIVILEGES;
```

The backend does not connect to MySQL on startup, so the public tools run without a database. If you plan to use the login API, create the `users` table manually after configuring a reachable database:

```powershell
.\.venv\Scripts\python.exe -c "from app.db.init_db import init_db; init_db()"
```

## 2. Configure and run the backend

```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
Copy-Item .env.example .env
```

Edit `backend/.env`:

| Variable | Purpose |
| --- | --- |
| `DATABASE_URL` | `mysql+pymysql://USER:PASSWORD@localhost:3306/toolbox_db` — URL-encode special characters in the password (`@` → `%40`, `#` → `%23`, etc.) |
| `GOOGLE_CLIENT_ID` | OAuth 2.0 **Web** client ID from Google Cloud Console |
| `JWT_SECRET_KEY` | Random signing secret, at least 32 characters. Generate one with `python -c "import secrets; print(secrets.token_hex(32))"`. Startup rejects empty, short, or placeholder values |
| `JWT_ALGORITHM` | `HS256` (also supports `HS384`, `HS512`) |
| `JWT_ACCESS_TOKEN_EXPIRE_MINUTES` | Access token lifetime; default `30` |
| `CORS_ORIGINS` | Optional comma-separated allowed frontend origins |
| `TESSERACT_CMD` | Optional full path to `tesseract.exe` if auto-discovery does not find it |
| `TESSDATA_DIR` | Optional language-pack folder; defaults to `backend/tessdata` |

Start the API:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

- API: `http://localhost:8000`
- Health: `http://localhost:8000/api/health`
- Swagger docs: `http://localhost:8000/docs`

## 3. Configure and run the frontend

```powershell
cd frontend
npm install
Copy-Item .env.example .env
```

Set the Web client ID in `frontend/.env`:

```dotenv
VITE_GOOGLE_CLIENT_ID=your-client-id.apps.googleusercontent.com
```

For a hosted backend, set the backend URL in `frontend/.env.production` (already configured for the ToolBox Render backend):

```dotenv
# No /api at the end.
VITE_API_BASE_URL=https://toolbox-f4fa.onrender.com
```

Then start Vite:

```powershell
npm run dev
```

Open `http://localhost:5173`. All frontend API calls (OCR, PDF to Word, auth) use `VITE_API_BASE_URL`. Local `.env` leaves it empty, so development proxies `/api` to `http://127.0.0.1:8000`; production builds use `.env.production` (or the hosting dashboard's `VITE_API_BASE_URL`). Vite bakes this value in at build time, so rebuild/redeploy the frontend after changing it. If the backend runs on another local port, set `API_PROXY_TARGET` before starting Vite (for example `$env:API_PROXY_TARGET = "http://127.0.0.1:8001"`).

`VITE_GOOGLE_CLIENT_ID` and `VITE_API_BASE_URL` are public browser configuration. **Never** put `JWT_SECRET_KEY` or a Google client secret in frontend env files.

## 4. Google Cloud Console setup

1. Open [Google Cloud Console](https://console.cloud.google.com/) and select or create a project.
2. Configure the **OAuth consent screen** (External is fine for testing). Add your own Google account as a test user while the app is in testing mode.
3. Go to **APIs & Services → Credentials → Create credentials → OAuth client ID**.
4. Choose **Web application**.
5. Under **Authorized JavaScript origins**, add:
   - `http://localhost:5173`
   - `http://127.0.0.1:5173` if you open the app through that host
6. Create the client and copy its **Client ID** into both `backend/.env` (`GOOGLE_CLIENT_ID`) and `frontend/.env` (`VITE_GOOGLE_CLIENT_ID`).
7. Restart the backend and frontend dev servers.

No client secret or redirect URI is needed: the browser receives a Google ID token (JWT) from Google Identity Services, and the backend verifies it with Google’s public signing keys.

## Image to Text (local OCR)

Click the **Image to Text** card on the home page — no login needed. Use the ToolBox logo to return to the home page at any time.

1. Drop an image onto the upload area or click to browse.
2. Leave **Text language** on **Auto-detect**, choose **Khmer** or **Khmer + English** for printed Khmer (both use the dedicated high-accuracy Chakkhu model), or choose one of the other languages.
3. Click **Extract text**.
4. Review the text, click **Copy**, or click **Download .txt** to save it as `<image-name>-text.txt`.

**Limits and formats**

- Maximum file size: **10 MB**
- Accepted formats: **PNG, JPEG, WebP, BMP, TIFF**
- Animated and multi-page images are rejected
- Maximum image size: 25 megapixels
- Request bodies over **11 MB** are rejected before authentication or multipart parsing; the 11 MB allowance leaves room for multipart overhead around the 10 MB file limit
- Timeouts: 10 seconds for Tesseract orientation detection, 45 seconds per Tesseract OCR call, and a **45-second wall-clock deadline** for Chakkhu with a maximum of **80 detected lines**. Auto-detect can make several Tesseract calls (when OSD proposes a rotation, both candidate orientations are checked) plus one Chakkhu run, so a slow auto request can take longer than 45 seconds in total
- At most **2 OCR jobs** run at once; extra concurrent requests receive `429`
- Images and extracted text are processed in memory and **not saved** to MySQL or disk
- Successful results send `Cache-Control: no-store`; oversized-body rejections do too

**Supported languages**

English, Khmer, Chinese (Simplified), Chinese (Traditional), Japanese, Korean, Vietnamese, Thai, French, German, Spanish, Portuguese, Italian, Indonesian, Russian, Arabic, and Hindi.

### Khmer OCR upgrade (Chakkhu)

Printed Khmer is now handled primarily by the dedicated **Chakkhu** Khmer + English OCR model instead of Tesseract:

- **Engine:** Chakkhu ONNX int8 (`encoder.int8.onnx`, `decoder.int8.onnx`) with the bundled Khmer line finder and `khnormal` text normalizer. Runs on the existing ONNX Runtime, OpenCV, NumPy, and Pillow packages — no new Python dependencies and no PyTorch.
- **When it runs:** manual **Khmer** and **Khmer + English** selections always try Chakkhu first; **Auto-detect** routes Khmer-heavy images to Chakkhu automatically.
- **Tesseract fallback:** if the Chakkhu model files are missing, fail, or return no text, ToolBox falls back to Tesseract (`khm` for Khmer, or the enhanced `khm+eng` pass for Khmer + English). The enhanced Tesseract pass still applies 2× upscale, contrast, denoise, and thresholding for small single-line Khmer/English strips.
- **Published accuracy:** upstream reports about **3.9% character error rate** for the ONNX int8 reader on printed Khmer (KHOB benchmark; 4.18–4.40% on a harder 300-line set), versus about **20.55%** for Tesseract 5 (`khm+eng`). The 3.60% figure includes a separate PyTorch word checker that is not bundled. On the included `backend/tests/assets/khmer_sample.png`, all five printed Khmer/English lines are recognized exactly.
- **Speed and limits:** the model loads once lazily (about 0.4 s cold including imports), caches in memory, and uses up to 4 ONNX threads. Short images (up to 8 lines) use beam search; measured on this CPU, a 5-line sample takes about 2–3 s and a 20-line short-line page about 2.7 s. Larger pages switch to the fast CTC-only head (about 0.6 s for 20 short lines; 4.40% CER vs 4.18% on the upstream hard set). Lines are read in batches of 4, images with more than **80 lines** fall back to Tesseract, and if the **45-second deadline** is reached the request raises a Khmer timeout internally and falls back to Tesseract. No network access or model download happens at request time.
- **Good for:** printed Khmer documents, screenshots, receipts, signs, and mixed Khmer + English text.
- **Still hard:** curved/vertical/decorative logo lettering, heavy stylization, and handwriting. The earlier `logo.jpg` remains unreadable with local OCR.

**Attribution and model files**

The Chakkhu model and code are **Apache-2.0** by **Ing Muyleang**:

- Model: `https://huggingface.co/muyleanging/Chakkhu-OCR-Khmer-ONNX`
- Line finder: `https://huggingface.co/spaces/muyleanging/Chakkhu-OCR-Demo`
- Bundled under `backend/models/chakkhu/` (~39 MB int8 weights plus tokenizer/config/line finder) with `NOTICE.txt`, `LICENSE-APACHE-2.0.txt`, and the original model README.

**How auto-detect works**

- Tesseract OSD checks orientation first. For **Auto-detect**, when OSD proposes a rotation, ToolBox runs the first pass on both the rotated and upright images. **OSD remains the default:** the upright candidate replaces it only when it shows credible Latin/Khmer text (Latin confidence ≥ 75, or at least 5 Khmer letters with confidence ≥ 30) and clearly beats the rotated candidate. When both candidates look like weak transliteration (for example rotated Chinese/Japanese/Korean), the OSD rotation is kept so the all-language fallback reads the correct orientation. Sparse rotated English still rotates correctly, and upright Khmer is not wrongly turned upside down. Manual non-Khmer languages use the OSD rotation; manual Khmer stays upright.
- Auto mode runs a fast first pass with English, Khmer, and the Latin-script packs. High-confidence Latin text is returned immediately; Khmer-heavy text with reasonable confidence is sent to the Chakkhu engine.
- If the first pass looks weak (for example Chinese, Japanese, Korean, or unknown scripts), it automatically falls back to all 17 Tesseract language packs.
- For the cleanest result, choose the language manually. CJK OCR is usually more accurate and spacing is cleaner with a manual choice.

**Language data**

- `backend/tessdata/` contains the 17 `tessdata_fast` packs plus `osd.traineddata` for orientation detection. If the folder is missing after cloning, download those files from `https://github.com/tesseract-ocr/tessdata_fast`. To install another Tesseract language, add its `<code>.traineddata` file there and register the code and label in `backend/app/services/ocr.py`; the frontend dropdown loads the list from `/api/tools/image-to-text/languages`.
- `backend/models/chakkhu/` contains the bundled Chakkhu model, tokenizer, normalizer, line finder, and license/attribution files. Keep this folder with the project so Khmer OCR works offline; if it is removed, Khmer automatically falls back to Tesseract.

## PDF to Word

Click the **PDF to Word** card on the home page — no login needed. Use the ToolBox logo to return to the home page at any time.

1. Drop a text-based PDF onto the upload area or click to browse.
2. Click **Convert to Word**.
3. When the result card appears, click **Download Word file** to save `<pdf-name>.docx`.
4. Use **New PDF** or **Remove PDF** to start over.

**What is preserved**

- Layout-aware conversion with `pdf2docx` keeps paragraphs, fonts, headings, columns, images, and simple tables close to the original PDF.
- Complex layouts, unusual fonts, vector graphics, form fields, or heavily designed pages may still need small edits in Word.
- The output is a real Office Open XML `.docx`, usable in Microsoft Word, Google Docs, LibreOffice, or WPS Office.

**Supported inputs and limits**

- Text-based PDFs only (selectable text). PDFs exported from Word, Google Docs, websites, or similar tools work best.
- Maximum file size: **20 MB**; request bodies over **21 MiB** are rejected before auth/multipart parsing.
- Maximum **50 pages**.
- Hard timeout: **120 seconds** covering both PDF validation and conversion inside an isolated worker subprocess.
- One conversion at a time; the busy slot is acquired before the worker starts, so extra concurrent requests receive `429` without parsing or validating the PDF in the API process.
- Scanned or image-only PDFs, password-protected PDFs (including owner-password-only encryption), corrupt/malformed PDFs, and files over 50 pages are rejected with clear `400` messages.
- PDFs and generated Word files are processed in temporary files and deleted after conversion; nothing is saved to MySQL or kept on disk.
- No cloud conversion service is used.

**Dependency note**

PDF conversion adds `pdf2docx`, PyMuPDF, python-docx, OpenCV, ONNX Runtime, and related packages (about 130 MB installed). PyMuPDF is AGPL-licensed; that is fine for personal/local use, but review the license before distributing a commercial product. No extra system binary or API key is needed.

**Deployment note**

The one-conversion-at-a-time semaphore is per backend process. Run a single Uvicorn worker process (as in the commands above), or add a cross-process queue/lock before running multiple workers. For any deployment beyond localhost, run the backend inside a container or OS job with a memory limit; that also caps the OCR and PDF worker subprocesses. Malformed PDFs are rejected safely, but a hard per-process memory limit is an OS/container responsibility rather than something Python enforces.

## Deploying on Render

Use these service settings for the backend:

- **Root directory:** `backend`
- **Runtime:** **Docker** (Render detects `backend/Dockerfile`). The image installs Tesseract plus the libraries the OCR/PDF stack needs. On Render's native Python runtime, system Tesseract is not installed, so Image to Text returns `503 OCR engine is unavailable right now` for every language (including Khmer, because `_resolve_runtime` checks Tesseract first).
- **Start command:** handled by the `Dockerfile` (`uvicorn app.main:app --host 0.0.0.0 --port $PORT`)
- **Environment variables:** `JWT_SECRET_KEY`, `GOOGLE_CLIENT_ID`, `DATABASE_URL`, and the frontend origin in `CORS_ORIGINS` (for example `https://your-frontend.onrender.com`). `DATABASE_URL` is still required by the settings loader, but it is not used during startup.

If you stay on the native Python runtime instead, the build command is `pip install -r requirements.txt` and the start command is `uvicorn app.main:app --host 0.0.0.0 --port $PORT`; note that Image to Text will return `503` there because Tesseract cannot be installed without root/apt.

The backend **does not connect to MySQL at startup**, so the public **Image to Text** and **PDF to Word** tools start and run without a database. A `localhost` / `127.0.0.1` MySQL URL is never contacted unless an account endpoint is called. If you later enable login, change `DATABASE_URL` to a reachable managed MySQL URL (or `sqlite:///./toolbox.db` for a simple ephemeral database) and run `init_db()` manually to create the `users` table. Account endpoints such as `/api/auth/me` still need that working database.

For the frontend on Render (Static Site), set root directory to `frontend`, build command `npm install && npm run build`, publish directory `dist`, and add these environment variables:

- `VITE_API_BASE_URL=https://toolbox-f4fa.onrender.com` (your backend URL, without `/api`; `frontend/.env.production` already sets this for local production builds)
- `VITE_GOOGLE_CLIENT_ID` (if the optional login UI is re-enabled)
- Add the frontend URL to the backend's `CORS_ORIGINS`, for example `https://your-frontend.onrender.com`.

Vite reads `VITE_API_BASE_URL` during the build, so redeploy/rebuild the frontend after changing it. A value set in the Render dashboard overrides `.env.production`.

To confirm the OCR fix after the backend Docker deploy, the health check and a sample OCR request should no longer return `503`:

```bash
curl -s -o /dev/null -w "%{http_code}\n" https://toolbox-f4fa.onrender.com/api/health
curl -s -F "file=@tests/assets/khmer_sample.png" -F "language=auto" https://toolbox-f4fa.onrender.com/api/tools/image-to-text
```

## How the flow works

1. **Optional MySQL connection:** Startup does not connect to the database, so the public tools work without MySQL. `DATABASE_URL` is only used by the account endpoints; if login is needed, run `init_db()` manually to create the `users` table.
2. **Google token verification:** `verify_google_token()` calls `google.oauth2.id_token.verify_oauth2_token()` with the configured client ID and a 120-second clock-skew allowance, then requires a Google issuer, `email_verified: true`, `sub`, and `email`.
3. **Register/login API:** `POST /api/auth/google` finds the user by `google_id`, or links an existing unlinked email, or inserts a new row. Conflicting Google accounts on the same email return `409`.
4. **Optional JWT login:** The API returns an HS256 access token. `/api/auth/me` requires `Authorization: Bearer <token>` and re-checks that the user still exists in the database. The Image to Text and PDF to Word endpoints are public and work with or without a token.
5. **Vue UI:** The app opens on a home page with a sticky header, two feature cards, and benefit cards. The guest header shows only the ToolBox logo (no Login or Sign up buttons); clicking the logo returns home. Guests can use every tool immediately. A saved session is still restored via `/api/auth/me` on reload, in which case the header shows the account and a **Sign out** button; signing out clears the stored token and returns the header to the logo-only guest state without leaving the current view.

## API reference

### `POST /api/auth/google`

Registers or signs in a user from a Google ID token credential.

```http
POST /api/auth/google
Content-Type: application/json

{
  "credential": "<Google ID token credential>"
}
```

`200 OK` (also sets `Cache-Control: no-store`):

```json
{
  "access_token": "<jwt>",
  "token_type": "bearer",
  "expires_in": 1800,
  "is_new_user": true,
  "user": {
    "id": 1,
    "name": "Ada Lovelace",
    "email": "ada@example.com",
    "avatar_url": "https://lh3.googleusercontent.com/...",
    "provider": "google",
    "role": "user",
    "created_at": "2026-12-25T10:00:00"
  }
}
```

| Status | Meaning |
| --- | --- |
| `401` | Google credential is invalid, expired, wrong audience/issuer, or email is unverified |
| `409` | Email is already linked to a different Google account |
| `422` | Missing or blank `credential` |
| `503` | Google signing keys could not be reached or the server client ID is missing |

### `GET /api/auth/me` (protected)

```http
GET /api/auth/me
Authorization: Bearer <jwt>
```

Returns the `user` object above. Missing, expired, tampered, non-access, or deleted-user tokens return `401` with `WWW-Authenticate: Bearer`.

### `GET /api/tools/image-to-text/languages` (public)

Returns the auto-detect label and the manual language list (the combined Khmer + English option first, followed by the 17 individual languages):

```json
{
  "auto": "Auto-detect (all 17 languages)",
  "languages": [
    { "code": "khm+eng", "label": "Khmer + English" },
    { "code": "eng", "label": "English" },
    { "code": "khm", "label": "Khmer" }
  ]
}
```

### `POST /api/tools/image-to-text` (public)

Multipart upload with `file` and optional `language` (`auto` by default, or one of the codes above, including `khm+eng` for Khmer + English). No `Authorization` header is required.

```http
POST /api/tools/image-to-text
Content-Type: multipart/form-data

file=<image>
language=auto
```

`200 OK` (sets `Cache-Control: no-store`):

```json
{
  "text": "ToolBox Image to Text\nReceipt #2026-125\nTotal: $42.50",
  "language": "auto",
  "language_label": "Auto-detected: Latin script",
  "auto_detected": true,
  "processing_ms": 834,
  "image": { "width": 1100, "height": 520 }
}
```

| Status | Meaning |
| --- | --- |
| `400` | Invalid image bytes, unsupported format, animated/multi-page image, oversized dimensions, or unsupported language |
| `401` | Missing, expired, or invalid JWT |
| `413` | Request body is larger than 11 MB (rejected before auth), or the uploaded file is larger than 10 MB |
| `422` | Missing `file` field |
| `429` | Both OCR job slots are busy; retry after the current image finishes |
| `500` | Tesseract could not process this image |
| `503` | Tesseract is not installed or a language pack is missing |
| `504` | An OCR pass exceeded the 45-second timeout |

`image.width` and `image.height` are the processed dimensions after EXIF and orientation correction.

### `POST /api/tools/pdf-to-word` (public)

Multipart upload with one `file` field containing a text-based PDF. No `Authorization` header is required.

```http
POST /api/tools/pdf-to-word
Content-Type: multipart/form-data

file=<document.pdf>
```

`200 OK` returns the `.docx` binary with:

| Header | Meaning |
| --- | --- |
| `Content-Type` | `application/vnd.openxmlformats-officedocument.wordprocessingml.document` |
| `Content-Disposition` | `attachment; filename="<ascii>.docx"; filename*=UTF-8''<encoded>` |
| `X-PDF-Pages` | Number of pages validated in the uploaded PDF |
| `X-Conversion-Time-Ms` | Server-side conversion time in milliseconds |
| `Cache-Control` | `no-store` |
| `Pragma` | `no-cache` |

The frontend reads the filename and metadata from those headers, so the CORS config exposes them.

| Status | Meaning |
| --- | --- |
| `400` | Invalid/empty PDF, password-protected PDF, scanned/image-only PDF with no selectable text, or more than 50 pages |
| `401` | Missing, expired, or invalid JWT |
| `413` | Request body over 21 MiB (rejected before auth), or uploaded PDF over 20 MB |
| `422` | Missing `file` field |
| `429` | The single PDF conversion worker slot is busy |
| `500` | The converter failed on this PDF |
| `503` | `pdf2docx` or its dependencies are unavailable |
| `504` | Conversion exceeded the 120-second timeout |

The worker performs all PyMuPDF parsing/validation and `pdf2docx` conversion. Temporary input/output/metadata/log paths are created by the server under the system temp folder, passed to the worker as an argv list without a shell, and automatically deleted after the request. Worker exit codes distinguish invalid PDF, encrypted PDF, too many pages, no selectable text, unavailable dependencies, and conversion failure.

### Other routes

- `GET /api/health` → `{"status": "healthy"}`
- `GET /` → welcome message

## Tests

Backend (self-contained: SQLite in-memory, no MySQL or populated `.env` required; Google verification tests use real RSA-signed tokens and `google-auth` with a local test certificate instead of network calls; OCR unit tests stub the engines, while real Tesseract and real Chakkhu Khmer tests run when their model files are present and skip otherwise; PDF tests generate real PDFs and run genuine `pdf2docx` conversions, including images and tables):

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -q
```

Frontend (Vitest + jsdom):

```powershell
cd frontend
npm test
npm run build
```

## Troubleshooting

**`Access denied for user 'root'@'localhost' (using password: YES)` / MySQL error 1045**

- Replace the placeholder password in `backend/.env` with your real MySQL password.
- URL-encode special characters in the password when it is inside `DATABASE_URL` (for example `p@ss#1` → `p%40ss%231`).
- Check the connection directly:

  ```powershell
  .\.venv\Scripts\python.exe -c "from app.db.database import engine; from sqlalchemy import text; print(engine.connect().execute(text('SELECT 1')).scalar())"
  ```

**`Access denied for user '...'@'localhost' to database 'toolbox_db'`** — the login works, but that MySQL user has no privileges on `toolbox_db`. As root, run the `CREATE DATABASE` and `GRANT` statements in step 1, then restart the backend.

**`Unknown database 'toolbox_db'`** — run the `CREATE DATABASE` statement in step 1.

**The card says Google sign-in isn’t configured** — set `VITE_GOOGLE_CLIENT_ID` in `frontend/.env` and restart `npm run dev`.

**Google popup closes with `origin_mismatch` / `invalid_client`** — add `http://localhost:5173` to Authorized JavaScript origins, and make sure the backend `GOOGLE_CLIENT_ID` and frontend `VITE_GOOGLE_CLIENT_ID` are the exact same Web client ID.

**`401 Invalid or expired Google credential` right after signing in** — the frontend and backend client IDs do not match, the Google token expired before reaching the backend, or the backend clock is more than 120 seconds behind Google’s clock. Check both `.env` values, then sync the system clock (Windows: Settings → Time & language → Sync now) and restart the backend.

**The login button never loads** — allow `https://accounts.google.com/gsi/client` through your network/ad blocker, then use **Try again** on the card.

**Browser CORS error in development** — open the app at `http://localhost:5173` (default) or add your origin to `CORS_ORIGINS` in `backend/.env`.

**`503 OCR engine is unavailable right now`** — Tesseract is not installed or the language data is missing. Install it with `winget install --id UB-Mannheim.TesseractOCR --exact` (or set `TESSERACT_CMD` in `backend/.env`), confirm `backend/tessdata/*.traineddata` exists, then restart the backend. Check from the backend folder:

```powershell
.\.venv\Scripts\python.exe -c "from app.services.ocr import _resolve_runtime; from app.config import get_settings; print(_resolve_runtime(get_settings(), 'auto')[:2])"
```

**`429 OCR is busy right now`** — two OCR jobs are already running. Wait for the current extraction to finish, then try again.

**`504` OCR timed out** — crop to the text area, reduce the image size, or use a simpler/sharper scan, then try again.

**OCR text is wrong or empty** — use a sharper, well-lit, straight image; pick **Khmer** or **Khmer + English** for printed Khmer, **Khmer + English** for mixed Khmer/English images, or the exact single language from **Text language** instead of Auto-detect. Khmer is handled by the dedicated Chakkhu model; other languages use Tesseract. Both handle printed text much better than handwriting or decorative fonts. Complex scripts may still contain character errors; manual language selection and higher-resolution images improve results.

**Khmer text is still wrong** — choose **Khmer** or **Khmer + English** manually and use clean, upright, printed Khmer. Confirm `backend/models/chakkhu/` is present (model + tokenizer + line finder + license). If that folder is missing, ToolBox silently falls back to the older Tesseract Khmer model, which is much less accurate. Curved/decorative logos, seals, and stylized lettering remain outside local OCR capability.

**`400 The uploaded file is not a valid image` / `Unsupported image format`** — upload a real PNG, JPEG, WebP, BMP, or TIFF file up to 10 MB. Renaming another file type to `.png` will still be rejected by Pillow.

**OCR UI does not show the new tool** — restart or hard-refresh Vite after pulling new files. The backend must also be reloaded so `/api/tools/image-to-text` is registered.

**`400 This PDF has no selectable text`** — the PDF is scanned or image-only. PDF to Word currently supports text-based PDFs only; OCR for scanned PDFs is not implemented.

**`400 Password-protected PDFs are not supported`** — remove the PDF password with a PDF editor, then upload the unlocked copy.

**`400 PDF must be 50 pages or fewer`** — split the PDF into smaller files.

**`429 PDF converter is busy right now`** — another conversion is running. Wait for it to finish and retry.

**`504 PDF conversion timed out`** — the PDF is too complex or large for the 120-second limit. Split it into smaller PDFs or simplify it first.

**`503 PDF converter is unavailable right now`** — the PDF dependencies are missing or broken. Reinstall them in the backend virtual environment:

```powershell
cd F:\googleSignin\backend
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -c "import pymupdf, pdf2docx, docx; print('pdf stack ok')"
```

**PDF to Word button missing or page errors about `convertPdfToWord`** — Vite served a stale module after files changed. Restart `npm run dev` or hard-refresh with `Ctrl+Shift+R`.

## Security notes

- Google ID tokens are verified with Google’s library for signature, expiry, issuer, and audience; ToolBox additionally requires a verified email.
- Access tokens are short-lived and signed server-side. They are never placed in URLs or logged by this code.
- The starter stores the access token in `localStorage` for simplicity. For a high-security production deployment, consider an HttpOnly/Secure/SameSite cookie session with CSRF protection, HTTPS, rate limiting, and a token revocation strategy.
- OCR endpoints are public so guests can use them without login. A pure-ASGI body-size guard rejects upload bodies over 11 MB before multipart parsing, including streamed/chunked bodies. The handler re-checks the 10 MB file limit, validates actual image bytes/dimensions before decoding, processes images in memory, never persists them, and never passes input to a shell. At most two OCR jobs run concurrently. Tesseract is limited to one OpenMP thread per job and every Tesseract call has a timeout. Chakkhu uses up to 4 ONNX threads, batched inference, a maximum of 80 lines, and a 45-second wall-clock deadline, falling back to Tesseract on timeout/error. OCR text is sanitized of Unicode control, format, surrogate, private-use, and unassigned characters before being returned or downloaded. Successful response bodies send `Cache-Control: no-store`. Add rate limiting or abuse protection before exposing the public endpoints on the internet.
- The Image to Text feature is fully local: images are not sent to Google or any third-party OCR service. Khmer images are read by the bundled Chakkhu ONNX model through ONNX Runtime on this machine; no network call or Hugging Face download happens at request time.
- PDF to Word is public, enforces the 21 MiB body guard and 20 MB file cap, acquires the single conversion slot before any PDF parsing, and performs **all** PyMuPDF validation and `pdf2docx` conversion in an isolated worker subprocess with a hard 120-second timeout. The worker receives a minimal allowlisted environment (no JWT secret, database URL, or Google config), its stdout is discarded, and only the last 2000 bytes of stderr are read for warning logs. The parent treats nonzero worker exit codes as safe user-facing errors (400/503/504/500) and never builds a shell command from user input. Temporary files are deleted automatically, and failures are logged by exit code plus a bounded stderr excerpt without document contents.
- `.env` files and the backend virtual environment are git-ignored. Use `.env.example` as the template for new environments.
