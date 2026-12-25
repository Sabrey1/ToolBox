# ToolBox Frontend

Vue 3 + Vite client for ToolBox Google sign-in.

## Run

```powershell
npm install
# Configure VITE_GOOGLE_CLIENT_ID and VITE_API_BASE_URL in .env (see .env.example)
npm run dev
```

Vite serves the app at `http://localhost:5173`.

## Environment variables

| Variable | Purpose |
| --- | --- |
| `VITE_GOOGLE_CLIENT_ID` | Public Google OAuth Web client ID. |
| `VITE_API_BASE_URL` | Full backend URL, for example `https://toolbox-f4fa.onrender.com` (no trailing `/api`). Leave it empty in local development to let Vite proxy `/api` requests to `http://127.0.0.1:8000`. |

`frontend/.env.production` sets `VITE_API_BASE_URL=https://toolbox-f4fa.onrender.com` for production builds. Local `.env` does not set it, so `npm run dev` keeps using the Vite proxy and tests keep using relative `/api` URLs.

`VITE_API_BASE_URL` is read by all frontend API calls — OCR, PDF to Word, and auth. Because Vite injects it at build time, **rebuild/redeploy the frontend** after changing it. If your hosting dashboard defines `VITE_API_BASE_URL`, that value overrides the file. The backend must also allow the frontend origin in `CORS_ORIGINS`.

## Test and build

```powershell
npm test
npm run build
```

See the root [README](../README.md) for full setup, Google Cloud configuration, and API details.
