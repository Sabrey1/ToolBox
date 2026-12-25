# How to Login with Google for Me

A personal guide for signing in to **ToolBox** with Google, running the app locally, and fixing the errors that can block sign-in.

---

## 1. The quick version

If both servers are already running:

1. Open **http://localhost:5173** in Chrome or Edge.
2. On the card, choose **Sign in** or **Create account**. Both use the same Google flow.
3. Click **Continue with Google**.
4. Pick your Google account in the popup and allow access.
5. You will land on your **ToolBox dashboard** showing your name, email, and sign-in method.
6. To leave, click **Sign out** or **Sign out of this device**. The saved access token is removed from the browser.

That is all that is needed for normal use.

> **Important:** If you see `403` or `The given origin is not allowed for the given client ID`, complete [Section 4](#4-one-time-google-cloud-console-setup) first. That permission lives in Google Cloud Console, not in the app code.

---

## 2. Current setup snapshot

| Item | Value |
| --- | --- |
| Frontend URL | `http://localhost:5173` |
| Backend URL | `http://127.0.0.1:8000` |
| API docs | `http://127.0.0.1:8000/docs` |
| Database | MySQL `toolbox_db` on `localhost:3306` |
| Users table | `toolbox_db.users` |
| Google Web client ID | `27655350249-4lajdssa0flptrl5d5qd6r9dchgvt2i7.apps.googleusercontent.com` |
| Required Google origin | `http://localhost:5173` |
| Access token lifetime | 30 minutes |
| Google token clock allowance | 120 seconds |
| Backend secrets file | `F:\googleSignin\backend\.env` |
| Frontend public config | `F:\googleSignin\frontend\.env` |

Never share the contents of `backend/.env` or a Google credential/JWT with anyone. The Google client ID above is public browser configuration, so it is safe to show.

---

## 3. Starting the app

You need two terminals: one for the backend and one for the frontend.

### Terminal 1 — Backend

```powershell
cd F:\googleSignin\backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

You should see:

```text
Uvicorn running on http://127.0.0.1:8000
Application startup complete.
```

Check it in another terminal:

```powershell
curl.exe http://127.0.0.1:8000/api/health
```

Expected: `{"status":"healthy"}`

The backend automatically creates the `users` table in `toolbox_db` when it starts.

### Terminal 2 — Frontend

```powershell
cd F:\googleSignin\frontend
npm run dev
```

Open **http://localhost:5173** in your browser.

The Vite dev server forwards `/api` requests to the backend at `http://127.0.0.1:8000`. Check the proxy with:

```powershell
curl.exe http://localhost:5173/api/health
```

Expected: `{"status":"healthy"}`

If the backend has to run on a different port, start Vite with a matching proxy target:

```powershell
$env:API_PROXY_TARGET = "http://127.0.0.1:8001"
npm run dev
```

### If something is already using a port

Check the ports:

```powershell
Get-NetTCPConnection -State Listen | Where-Object { $_.LocalPort -in 5173, 8000 }
```

Close the old terminal or stop only your own old process. Do not stop unrelated services.

---

## 4. One-time Google Cloud Console setup

The Google button will not work unless `http://localhost:5173` is authorized for the Web client ID. If the button area is blank and the browser console shows:

```text
Failed to load resource: the server responded with a status of 403 ()
[GSI_LOGGER]: The given origin is not allowed for the given client ID.
```

do this once:

1. Open [Google Cloud Console](https://console.cloud.google.com/).
2. Select the project for client ID prefix **`27655350249`**. Check the project picker at the top of the page.
3. Go to **APIs & Services → Credentials**.
4. Under **OAuth 2.0 Client IDs**, click the **Web application** client whose client ID is:

   ```text
   27655350249-4lajdssa0flptrl5d5qd6r9dchgvt2i7.apps.googleusercontent.com
   ```

5. Find **Authorized JavaScript origins**.
   - This is **not** “Authorized redirect URIs”.
   - If you do not see the Web client, you may be in the wrong Google Cloud project or looking at a different OAuth client.
6. Click **Add URI** and enter exactly:

   ```text
   http://localhost:5173
   ```

   Rules:
   - Use `http`, not `https`.
   - Use `localhost`, not `127.0.0.1`, unless you also open the app through `http://127.0.0.1:5173`.
   - Do not add a trailing slash.
   - Do not add `/login` or any other path.

7. Click **Save** and wait 1–5 minutes for Google’s change to take effect.
8. Return to **http://localhost:5173** and hard-refresh with `Ctrl+Shift+R`.
9. Click **Continue with Google**. The official Google button should now appear and open the account chooser.

### OAuth consent screen (first-time use only)

If Google shows “Access blocked” or says the app is not verified:

1. Go to **APIs & Services → OAuth consent screen**.
2. While the app is in **Testing**, add your own Gmail address under **Test users**.
3. Use that same Google account when signing in.

No Google client secret needs to be put in the frontend. The browser receives a Google ID token and our backend verifies it.

---

## 5. What happens after you click Continue with Google

```text
You click Continue with Google
        │
        ▼
Google Identity Services shows the account chooser
        │
        ▼
Google returns an ID token (a signed JWT)
        │
        ▼
Frontend calls POST /api/auth/google with { credential }
        │
        ▼
Backend verifies signature, expiry, issuer, client ID, and email_verified
        │
        ▼
Backend finds the user by Google ID, links an existing email, or creates a new row
        │
        ▼
Backend returns a ToolBox access token (30-minute JWT)
        │
        ▼
Frontend stores the access token and opens the protected dashboard
        │
        ▼
On reload, frontend calls GET /api/auth/me with Authorization: Bearer <token>
```

What is saved in MySQL `users`:

- `id` — internal ToolBox account ID
- `google_id` — Google’s stable account ID
- `name` — Google profile name
- `email` — verified Google email
- `avatar_url` — Google profile picture URL, if present
- `provider` — `google`
- `role` — `user` by default
- `created_at` — account creation time

No Google password is ever stored or seen by ToolBox.

### Using Image to Text after login

1. On the dashboard, click **Open Image to Text**.
2. Drop an image into the box, or click the box to browse for a PNG, JPG, WebP, BMP, or TIFF file (maximum 10 MB).
3. Leave **Text language** on **Auto-detect**, or choose the exact language if you know it.
4. Click **Extract text** and wait for the result.
5. Use **Copy**, **Download .txt**, or **New image**. Use **Back to dashboard** to return.

Image to Text reads 17 languages locally and does not save your images or OCR text. For the cleanest results, use a sharp, straight image and choose the specific language manually.

**Khmer upgrade:** for printed Khmer, choose **Khmer** or **Khmer + English** (or use Auto-detect on a Khmer-heavy image). These now use a dedicated Chakkhu Khmer + English OCR model, which is much more accurate than Tesseract for printed Khmer documents, screenshots, receipts, and signs. If the model is unavailable, the backend automatically falls back to Tesseract. Curved or decorative logo lettering (like the earlier logo image) is still not reliably readable by local OCR.

### Using PDF to Word after login

1. On the dashboard, click **Open PDF to Word**.
2. Drop a text-based PDF into the box, or click the box to browse (maximum 20 MB and 50 pages).
3. Click **Convert to Word**.
4. When **Your Word file is ready** appears, click **Download Word file** to save the `.docx`.
5. Use **New PDF** or **Remove PDF** to start again, or **Back to dashboard** to return.

PDF to Word keeps paragraphs, images, simple tables, and approximate layout. It works on text-based PDFs only. Scanned/image-only PDFs, password-protected PDFs, and PDFs over 50 pages are rejected with a clear message. Files are converted in temporary storage and are not saved.

---

## 6. Fixing common errors

### A. `403` and `The given origin is not allowed for the given client ID`

**Cause:** Google Cloud Console does not have `http://localhost:5173` listed under **Authorized JavaScript origins** for this exact client ID (or the change has not been saved or has not propagated yet).

**Fix:** Repeat [Section 4](#4-one-time-google-cloud-console-setup). Check:

- You edited the Web client with ID ending in `...chgvt2i7.apps.googleusercontent.com`.
- The origin was added under **Authorized JavaScript origins**, not **Authorized redirect URIs**.
- The value is exactly `http://localhost:5173` with no trailing `/`.
- You clicked **Save** and waited a few minutes, then hard-refreshed.

### B. `401` with `Invalid or expired Google credential`

This means Google returned a token, but the backend rejected it.

Check in this order:

1. **System clock drift:** The backend allows a 120-second difference between your PC clock and Google’s clock. If your clock is further behind, sync it:
   - Windows: **Settings → Time & language → Date & time → Sync now**
   - Then restart the backend.
2. **Client IDs must match exactly:**
   - `backend/.env` → `GOOGLE_CLIENT_ID`
   - `frontend/.env` → `VITE_GOOGLE_CLIENT_ID`
   - Both should be `27655350249-4lajdssa0flptrl5d5qd6r9dchgvt2i7.apps.googleusercontent.com`.
   - If you change the frontend `.env`, restart `npm run dev`.
3. **Token expired before reaching the backend:** Close old tabs, refresh, and try again.
4. **Account conflict (`409`):** That email is already linked to a different Google account; this is intentional protection.

A 120-second skew allowance was added after a real login failed because this PC’s clock was about 39 seconds behind Google’s clock. The same real token was accepted after the fix.

### C. The sign-in button never loads

- Check your internet connection and allow `https://accounts.google.com/gsi/client`.
- Disable ad blockers or privacy extensions for `localhost` temporarily.
- Click **Try again** on the card if it appears.
- Check the browser console for the exact error.
- If you see `Google sign-in isn’t configured yet`, make sure `frontend/.env` contains `VITE_GOOGLE_CLIENT_ID` and restart `npm run dev`.

### D. Backend MySQL errors

**`Access denied for user 'sabrey'@'localhost' to database 'toolbox_db'`**

The MySQL user exists but lacks permission on `toolbox_db`. As MySQL root, run:

```sql
CREATE DATABASE IF NOT EXISTS toolbox_db
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;
GRANT ALL PRIVILEGES ON toolbox_db.* TO 'sabrey'@'localhost';
FLUSH PRIVILEGES;
```

Then restart the backend.

**`Access denied for user ... (using password: YES)` (error 1045)**

The password in `backend/.env` is wrong. URL-encode special characters in `DATABASE_URL` (`@` → `%40`, `#` → `%23`, etc.).

Test the database connection directly:

```powershell
cd F:\googleSignin\backend
.\.venv\Scripts\python.exe -c "from app.db.database import engine; from sqlalchemy import text; print(engine.connect().execute(text('SELECT 1')).scalar())"
```

Expected: `1`

### E. `Cross-Origin-Opener-Policy policy would block the window.postMessage call`

This is a warning from Google’s popup/browser combination, not a header set by our backend. It did not prevent the Google credential from being delivered. Ignore it if the login completes. If the login does not complete, fix the 403 origin error first.

### F. Image to Text errors

- **`503 OCR engine is unavailable right now`** — Tesseract or its language data is missing. Install Tesseract with `winget install --id UB-Mannheim.TesseractOCR --exact`, confirm `backend/tessdata` exists, then restart the backend.
- **`429 OCR is busy right now`** — two OCR jobs are already running. Wait a moment and click **Extract text** again.
- **`504` timed out** — use a smaller or cropped image.
- **Wrong or empty text** — use a sharper, upright image and choose the exact language instead of Auto-detect. For printed Khmer, choose **Khmer** or **Khmer + English**; these use the dedicated Chakkhu model. Curved logos and decorative fonts remain hard. If Khmer quality looks like the old Tesseract output, check that `F:\googleSignin\backend\models\chakkhu` exists.
- **The Extract text button is disabled** — choose a valid image first (PNG, JPG, WebP, BMP, or TIFF, up to 10 MB).
- **`400` invalid or unsupported image** — the file is corrupt, animated/multi-page, oversized, or not really an image.

### G. PDF to Word errors

- **`400 This PDF has no selectable text`** — scanned or image-only PDFs are not supported yet. Use a text-based PDF exported from Word, Google Docs, or a website.
- **`400 Password-protected PDFs are not supported`** — remove the password from the PDF first.
- **`400 PDF must be 50 pages or fewer`** — split the PDF into smaller files.
- **`413 PDF must be 20 MB or smaller`** — compress or split the PDF.
- **`429 PDF converter is busy right now`** — another PDF is converting. Wait a moment and retry.
- **`504 PDF conversion timed out`** — split a large/complex PDF into smaller files.
- **`503 PDF converter is unavailable right now`** — run `.\.venv\Scripts\python.exe -m pip install -r requirements.txt` in `backend`, then restart the backend.
- **The PDF to Word button is missing** — restart `npm run dev` or hard-refresh with `Ctrl+Shift+R`.

---

## 7. Verifying everything is healthy

Run these checks from PowerShell.

**Backend health**

```powershell
curl.exe http://127.0.0.1:8000/api/health
```

**Frontend proxy to backend**

```powershell
curl.exe http://localhost:5173/api/health
```

**Protected route without a token (must be 401)**

```powershell
curl.exe -i http://127.0.0.1:8000/api/auth/me
```

Expected status: `401 Unauthorized`, body `{"detail":"Not authenticated"}`.

**Backend test suite**

```powershell
cd F:\googleSignin\backend
.\.venv\Scripts\python.exe -m pytest -q
```

Last verified: **216 passed**.

**Frontend tests and build**

```powershell
cd F:\googleSignin\frontend
npm test
npm run build
```

Last verified: **84 tests passed** and build succeeded.

**Live login check**

- Sign in at **http://localhost:5173**.
- The dashboard shows **Welcome back, `<your first name>`**.
- Reload the page; the dashboard stays signed in (session restored from `/api/auth/me`).
- Click **Sign out**; you return to the login card.

---

## 8. If you want to change the Google client later

Update all three places together:

1. Google Cloud Console Web client ID.
2. `backend/.env` → `GOOGLE_CLIENT_ID`
3. `frontend/.env` → `VITE_GOOGLE_CLIENT_ID`

Then:

1. Restart the backend.
2. Restart `npm run dev`.
3. Add the frontend origin (for example `https://yourdomain.com`) to **Authorized JavaScript origins** in Google Cloud Console.
4. Set `CORS_ORIGINS` in `backend/.env` if the frontend is served from a different origin in production.

For production, serve over HTTPS, use a strong `JWT_SECRET_KEY`, and consider HttpOnly cookie sessions instead of `localStorage`.

---

## 9. Security reminders for me

- Never post the Google `credential` or ToolBox `access_token` in chat, screenshots, or commits.
- Never commit `backend/.env` or `frontend/.env`.
- If `.env` files were shared accidentally, rotate `JWT_SECRET_KEY` and review Google Cloud OAuth client settings.
- Use **Sign out** on shared computers. The session token also expires automatically after 30 minutes.
- Keep the Windows clock synced: **Settings → Time & language → Date & time → Sync now**.

---

## 10. Files used by this flow

| File | Purpose |
| --- | --- |
| `F:\googleSignin\README.md` | Full project setup and API reference |
| `F:\googleSignin\How to login with Google for me.md` | This personal guide |
| `F:\googleSignin\backend\.env` | MySQL URL, Google client ID, JWT secret, token lifetime |
| `F:\googleSignin\frontend\.env` | Public Google client ID and optional API base URL |
| `backend/app/services/google_auth.py` | google-auth verification + 120-second clock-skew allowance |
| `backend/app/routers/auth.py` | `POST /api/auth/google` and `GET /api/auth/me` |
| `frontend/src/components/GoogleSignInButton.vue` | Official Google button and error/retry states |
| `frontend/src/composables/useAuth.js` | Sign-in, session restore, and sign-out state |
