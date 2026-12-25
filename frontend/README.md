# ToolBox Frontend

Vue 3 + Vite client for ToolBox Google sign-in.

## Run

```powershell
npm install
# Configure VITE_GOOGLE_CLIENT_ID in .env (see .env.example)
npm run dev
```

Vite serves the app at `http://localhost:5173` and proxies `/api` requests to the FastAPI backend on `http://127.0.0.1:8000`.

## Test and build

```powershell
npm test
npm run build
```

See the root [README](../README.md) for full setup, Google Cloud configuration, and API details.
