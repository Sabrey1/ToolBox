# Google Sign-In Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:test-driven-development for every production change. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** Let a user register or sign in to ToolBox with Google, receive a JWT access token, and view a protected profile in a Vue 3 app.

**Architecture:** FastAPI verifies Google ID tokens with `google-auth`, upserts users in MySQL through SQLAlchemy, and issues HS256 JWTs with `python-jose`. A Vue 3 + Vite single-page app uses Google Identity Services for the official “Continue with Google” button, stores the access token, and restores the session through a protected endpoint.

**Tech Stack:** FastAPI, SQLAlchemy, PyMySQL, google-auth, python-jose, Vue 3, Vite, Vitest.

**Spec:** The five-step request from the user (MySQL connection, Google token verification, `POST /api/auth/google`, JWT authentication with protected routes, Vue 3 login/register UI with a Continue with Google button).

## Global Constraints

- Access token lifetime comes from `JWT_ACCESS_TOKEN_EXPIRE_MINUTES`.
- Google ID tokens must be verified for signature, expiry, issuer, and the configured client ID.
- Only Google accounts with a verified email are accepted.
- Never commit `.env` or expose the JWT secret in frontend code.
- Public frontend config is limited to the Google client ID and API base URL.

## Review Focus

- Expired, malformed, wrong-audience, or unverified-email Google tokens must not create users.
- An existing email must be linked to Google, not duplicated; a conflicting Google account must not take it over.
- Missing, expired, tampered, or deleted-user JWTs must get `401` on protected routes.
- Google script failure or popup cancellation must leave the login screen usable.
- MySQL unavailability must not be reported as a successful login.

---

### Task 1: Backend foundations and Google verification

**Files:**
- Create: `backend/app/config.py`, `backend/app/services/google_auth.py`, `backend/app/services/security.py`
- Modify: `backend/app/db/database.py`, `backend/app/models/user.py`
- Test: `backend/tests/test_google_auth.py`, `backend/tests/test_security.py`

**Interfaces:**
- Produces: `Settings`, `get_settings() -> Settings`.
- Produces: `verify_google_token(credential: str, settings: Settings | None = None) -> GoogleIdentity`; raises `GoogleTokenError` or `GoogleVerificationUnavailableError`.
- Produces: `create_access_token(user, settings=None) -> tuple[str, int]`; `decode_access_token(token, settings=None) -> int`.

- [x] Write failing tests for real RSA-signed Google token verification (valid, wrong audience, expired, bad signature, wrong issuer, unverified email, missing claims, transport failure).
- [x] Write failing tests for JWT creation, decoding, expiry, tampering, token type, and subject validation.
- [x] Implement config, Google verification, JWT security, and SQLite-compatible integer primary key.
- [x] Run the tests and confirm green.

### Task 2: Google register/login API and protected routes

**Files:**
- Create: `backend/app/schemas/auth.py`, `backend/app/services/users.py`, `backend/app/dependencies/auth.py`, `backend/app/routers/auth.py`
- Modify: `backend/app/main.py`, `backend/app/__init__.py`
- Test: `backend/tests/conftest.py`, `backend/tests/test_auth_api.py`

**Interfaces:**
- Consumes: Task 1 verification, JWT, and settings functions.
- Produces: `POST /api/auth/google` returning `{access_token, token_type, expires_in, is_new_user, user}`.
- Produces: `GET /api/auth/me` protected by `Authorization: Bearer <token>`, returning `UserOut`.

- [x] Write failing API tests for first login/registration, repeat login, email linking, account conflict, invalid/unavailable Google verification, blank credential, and protected-route failures.
- [x] Implement user upsert, request/response schemas, auth dependency, router, and app wiring.
- [x] Run the tests and confirm green.

### Task 3: Vue auth client and composable

**Files:**
- Create: `frontend/src/api/auth.js`, `frontend/src/composables/useAuth.js`, `frontend/src/services/googleIdentity.js`
- Test: `frontend/src/api/auth.test.js`, `frontend/src/composables/useAuth.test.js`, `frontend/src/services/googleIdentity.test.js`

**Interfaces:**
- Produces: `exchangeGoogleCredential(credential)`, `fetchCurrentUser(token)`, `ApiError`.
- Produces: `useAuth({ storage, api })` with `status`, `user`, `error`, `restoreSession()`, `loginWithGoogle(credential)`, `logout()`.
- Produces: `loadGoogleIdentityScript()` returning `window.google`.

- [x] Configure Vitest + jsdom and write failing tests for API calls/error mapping, session persistence/restoration/logout, and script loading.
- [x] Implement the client, composable, and loader.
- [x] Run the tests and confirm green.

### Task 4: Vue login/register UI and dashboard

**Files:**
- Create: `frontend/src/components/BrandMark.vue`, `frontend/src/components/GoogleSignInButton.vue`, `frontend/src/components/LoginView.vue`, `frontend/src/components/DashboardView.vue`
- Modify: `frontend/src/App.vue`, `frontend/src/style.css`, `frontend/index.html`, `frontend/vite.config.js`
- Test: `frontend/src/components/GoogleSignInButton.test.js`, `frontend/src/App.test.js`

**Interfaces:**
- Consumes: Task 3 client, composable, and loader.
- Produces: a combined sign-in/create-account experience with an official Google button, loading/error states, and a signed-in dashboard with sign-out.

- [x] Write failing component tests for Google button initialization/callback/configuration error and the login-to-dashboard-to-logout flow.
- [x] Implement components, layout, styles, page metadata, and `/api` dev proxy.
- [x] Run tests and production build; confirm green.

### Task 5: Configuration, documentation, and live verification

**Files:**
- Create: `backend/.env.example`, `backend/requirements-dev.txt`, `frontend/.env`, `frontend/.env.example`, root `README.md`
- Modify: `backend/.gitignore`, `backend/.env` (replace placeholder JWT secret only)

- [x] Document setup, Google Cloud configuration, API usage, tests, and MySQL troubleshooting.
- [x] Run the full backend and frontend suites and production build.
- [x] Attempt the live MySQL initialization and smoke test; if credentials are still a placeholder, report the exact blocker and required user action.
- [x] Perform a final fresh-eyes review.
